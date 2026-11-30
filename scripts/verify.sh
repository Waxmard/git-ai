#!/bin/bash
# verify.sh - sandbox for driving git-ai in a real terminal.
# Used by .agents/skills/verify-git-ai/SKILL.md.
#
# Usage: scripts/verify.sh up | down | wait TEXT [SECONDS] | shot NAME
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
state="$root/.verify"
SESSION=verify-git-ai
SANDBOX='' EVIDENCE='' GITDIR=''

die() {
  echo "$*" >&2
  exit 1
}

load_state() {
  [[ -f "$state/state.env" ]] || die 'Verify sandbox is not up: run scripts/verify.sh up'
  # shellcheck source=/dev/null
  source "$state/state.env"
}

# up
# Start a tmux session whose git-ai is this working tree and whose config is a
# throwaway copy of the user's options.conf. Backs up this repo's saved PR
# draft state so `down` can put it back.
cmd_up() {
  [[ ! -f "$state/state.env" ]] || die 'Verify sandbox already up: run scripts/verify.sh down first'
  command -v tmux >/dev/null || die 'tmux is required'
  local sandbox src gitdir evidence f
  sandbox=$(mktemp -d)
  src="${XDG_CONFIG_HOME:-$HOME/.config}/git-ai/options.conf"
  mkdir -p "$sandbox/git-ai" "$sandbox/git-state"
  [[ ! -f "$src" ]] || cp "$src" "$sandbox/git-ai/options.conf"
  gitdir=$(git -C "$root" rev-parse --absolute-git-dir)
  for f in "$gitdir"/pr-*; do
    [[ -e "$f" ]] && cp -Rp "$f" "$sandbox/git-state/"
  done
  evidence="$state/evidence/$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$evidence"
  printf 'SANDBOX=%q\nEVIDENCE=%q\nGITDIR=%q\n' "$sandbox" "$evidence" "$gitdir" >"$state/state.env"
  tmux new-session -d -s "$SESSION" -x 200 -y 50 -c "$root" \
    -e "PATH=$root/bin:$PATH" -e "XDG_CONFIG_HOME=$sandbox" -e BASH_SILENCE_DEPRECATION_WARNING=1 bash --norc --noprofile
  printf 'SESSION=%s\nSANDBOX=%s\nEVIDENCE=%s\n' "$SESSION" "$sandbox" "$evidence"
}

# down
# Kill the session, restore the saved PR draft state, delete the sandbox.
# Evidence survives.
cmd_down() {
  load_state
  tmux kill-session -t "$SESSION" 2>/dev/null || true
  rm -rf "$GITDIR"/pr-*
  local f
  for f in "$SANDBOX/git-state"/*; do
    [[ -e "$f" ]] && cp -Rp "$f" "$GITDIR/"
  done
  rm -rf "$SANDBOX" "$state/state.env"
}

# wait TEXT [SECONDS]
# Block until TEXT is on screen (default 30s). On timeout print the screen and fail.
cmd_wait() {
  local text="${1:?wait needs TEXT}" end=$((SECONDS + ${2:-30}))
  until tmux capture-pane -p -t "$SESSION" | grep -qF -- "$text"; do
    if ((SECONDS >= end)); then
      tmux capture-pane -p -t "$SESSION" >&2
      die "Timed out waiting for: $text"
    fi
    sleep 0.5
  done
}

# shot NAME
# Save the current screen as EVIDENCE/NAME.txt.
cmd_shot() {
  load_state
  tmux capture-pane -p -t "$SESSION" >"$EVIDENCE/${1:?shot needs NAME}.txt"
  echo "$EVIDENCE/$1.txt"
}

cmd="cmd_${1:-}"
declare -F "$cmd" >/dev/null || die 'Usage: scripts/verify.sh up|down|wait TEXT [SECONDS]|shot NAME'
shift
"$cmd" "$@"
