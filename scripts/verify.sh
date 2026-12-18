#!/bin/bash
# verify.sh - sandbox for driving git-ai in a real terminal.
# Used by .agents/skills/verify-git-ai/SKILL.md.
#
# Usage: scripts/verify.sh up | down | type TEXT [KEY...] | key KEY... | screen | wait TEXT [SECONDS] | shot NAME
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
state="$root/.verify"
LABEL=verify-git-ai
BOUNDS='[0.02,0.05,0.96,0.85]'
SANDBOX='' EVIDENCE='' GITDIR='' SESSION='' BLOCK='' LAYER=''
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
# Print the verify terminal's last screenful: as many lines as it has rows.
screen() {
  local rows
  rows=$(rex block call "${target[@]}" size | jq -r '.rows')
  rex capture "${target[@]}" --trim | tail -n "$rows"
}

# up
# Open a float in the caller's Rex window whose git-ai is this working tree and whose config is a
# throwaway copy of the user's options.conf. Backs up this repo's saved PR
# draft state so `down` can put it back.
cmd_up() {
  [[ ! -f "$state/state.env" ]] || die 'Verify sandbox already up: run scripts/verify.sh down first'
  command -v rex >/dev/null || die 'rex is required'
  command -v jq >/dev/null || die 'jq is required'
  [[ -n "${REX_BLOCK:-}" ]] || die 'Run inside a Rex pane: REX_BLOCK is not set'
  local sandbox src gitdir evidence f view session window request created layer block size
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
  view=$(rex api call -s "$REX_BLOCK" session.view)
  session=$(jq -er '.session_id' <<<"$view")
  window=$(jq -er --arg b "$REX_BLOCK" \
    'first(.windows[] | select(any(.layers[].blocks[]; .block_id == $b)) | .window_id)' <<<"$view")
  request=$(jq -n --arg window "$window" --arg label "$LABEL" --arg cwd "$root" \
    --arg path "$root/bin:$PATH" --arg xdg "$sandbox" --argjson bounds "$BOUNDS" '{
      window_id: $window, bounds: $bounds, focus: false,
      layout: {block: {flavor: "com.superlogical.terminal.shell", label: $label, options: {
        shell: "none", command: ["/bin/bash", "--norc", "--noprofile"], cwd: $cwd,
        env: {PATH: $path, XDG_CONFIG_HOME: $xdg, BASH_SILENCE_DEPRECATION_WARNING: "1"}}}}}')
  created=$(rex api call -s "$session" session.new_layer "$request") || {
    rm -rf "$sandbox"
    die 'rex could not open the verify float'
  }
  layer=$(jq -er '.layer_id' <<<"$created")
  block=$(jq -er '.block_ids[0]' <<<"$created")
  printf 'SANDBOX=%q\nEVIDENCE=%q\nGITDIR=%q\nSESSION=%q\nBLOCK=%q\nLAYER=%q\n' \
    "$sandbox" "$evidence" "$gitdir" "$session" "$block" "$layer" >"$state/state.env"
  rex block call -s "$session" -b "$block" resize "$(rex block call -s "$session" -b "$REX_BLOCK" size |
    jq -c --argjson b "$BOUNDS" '{columns: (.columns * $b[2] | floor), rows: (.rows * $b[3] | floor)}')" >/dev/null
  size=$(rex block call -s "$session" -b "$block" size | jq -r '"\(.columns)x\(.rows)"')
  printf 'BLOCK=%s\nSIZE=%s\nSANDBOX=%s\nEVIDENCE=%s\n' "$block" "$size" "$sandbox" "$evidence"
}

# down
# Close the float, restore the saved PR draft state, delete the sandbox.
# Evidence survives.
cmd_down() {
  load_state
  rex api call -s "$SESSION" session.close_layer "$(jq -n --arg l "$LAYER" '{layer_id: $l}')" >/dev/null 2>&1 || true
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
