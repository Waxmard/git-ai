#!/bin/bash
# verify.sh - sandbox for driving git-ai in a real terminal.
# Used by .agents/skills/verify-git-ai/SKILL.md.
#
# Usage: scripts/verify.sh up | down | type TEXT [KEY...] | key KEY... | screen | wait TEXT [SECONDS] | shot NAME
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
state="$root/.verify"
LABEL=verify-git-ai
COLS=200 ROWS=50
SANDBOX='' EVIDENCE='' GITDIR='' SESSION='' BLOCK=''
target=()

die() {
  echo "$*" >&2
  exit 1
}

load_state() {
  [[ -f "$state/state.env" ]] || die 'Verify sandbox is not up: run scripts/verify.sh up'
  # shellcheck source=/dev/null
  source "$state/state.env"
  target=(-s "$SESSION" -b "$BLOCK")
}

# screen
# Print the last ROWS lines of the verify terminal: what a ROWS-high screen shows.
screen() {
  rex capture "${target[@]}" --trim | tail -n "$ROWS"
}

# up
# Start a Rex session whose git-ai is this working tree and whose config is a
# throwaway copy of the user's options.conf. Backs up this repo's saved PR
# draft state so `down` can put it back.
cmd_up() {
  [[ ! -f "$state/state.env" ]] || die 'Verify sandbox already up: run scripts/verify.sh down first'
  command -v rex >/dev/null || die 'rex is required'
  command -v jq >/dev/null || die 'jq is required'
  local sandbox src gitdir evidence f created session block size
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
  created=$(rex new "$LABEL" --cwd "$root" --json -- env "PATH=$root/bin:$PATH" \
    "XDG_CONFIG_HOME=$sandbox" BASH_SILENCE_DEPRECATION_WARNING=1 bash --norc --noprofile) || {
    rm -rf "$sandbox"
    die 'rex could not start the verify session'
  }
  session=$(jq -er '.session_id' <<<"$created")
  block=$(jq -er '.initial_windows[0].block_ids[0]' <<<"$created")
  printf 'SANDBOX=%q\nEVIDENCE=%q\nGITDIR=%q\nSESSION=%q\nBLOCK=%q\n' \
    "$sandbox" "$evidence" "$gitdir" "$session" "$block" >"$state/state.env"
  rex block call -s "$session" -b "$block" resize "{\"columns\":$COLS,\"rows\":$ROWS}" >/dev/null
  size=$(rex block call -s "$session" -b "$block" size | jq -r '"\(.columns)x\(.rows)"')
  printf 'SESSION=%s\nBLOCK=%s\nSIZE=%s\nSANDBOX=%s\nEVIDENCE=%s\n' \
    "$session" "$block" "$size" "$sandbox" "$evidence"
}

# down
# Kill the session, restore the saved PR draft state, delete the sandbox.
# Evidence survives.
cmd_down() {
  load_state
  rex kill "$SESSION" 2>/dev/null || true
  rm -rf "$GITDIR"/pr-*
  local f
  for f in "$SANDBOX/git-state"/*; do
    [[ -e "$f" ]] && cp -Rp "$f" "$GITDIR/"
  done
  rm -rf "$SANDBOX" "$state/state.env"
}

# type TEXT [KEY...]
# Type TEXT into the verify terminal, then press each KEY (Rex key names:
# enter, tab, escape, space, up, down, ctrl+c).
cmd_type() {
  load_state
  local text="${1?type needs TEXT}"
  shift
  [[ -z "$text" ]] || printf '%s' "$text" | rex send "${target[@]}"
  (($# == 0)) || rex send-key "${target[@]}" "$@"
}

# key KEY...
# Press each KEY in the verify terminal.
cmd_key() {
  load_state
  (($# > 0)) || die 'key needs KEY'
  rex send-key "${target[@]}" "$@"
}

# screen
# Print the current screen.
cmd_screen() {
  load_state
  screen
}

# wait TEXT [SECONDS]
# Block until TEXT is on screen (default 30s). On timeout print the screen and fail.
cmd_wait() {
  load_state
  local text="${1:?wait needs TEXT}" end=$((SECONDS + ${2:-30}))
  until [[ "$(screen)" == *"$text"* ]]; do
    if ((SECONDS >= end)); then
      screen >&2 || true
      die "Timed out waiting for: $text"
    fi
    sleep 0.5
  done
}

# shot NAME
# Save the current screen as EVIDENCE/NAME.txt.
cmd_shot() {
  load_state
  screen >"$EVIDENCE/${1:?shot needs NAME}.txt"
  echo "$EVIDENCE/$1.txt"
}

cmd="cmd_${1:-}"
declare -F "$cmd" >/dev/null || die 'Usage: scripts/verify.sh up|down|type TEXT [KEY...]|key KEY...|screen|wait TEXT [SECONDS]|shot NAME'
shift
"$cmd" "$@"
