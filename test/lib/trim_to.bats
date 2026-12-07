#!/usr/bin/env bats
load '../helpers/common'

setup() {
  load_bats_libs
  source "${REPO_ROOT}/lib/ai-common.sh"
}

@test "_trim_to: strips surrounding whitespace and keeps inner spaces" {
  local v
  _trim_to v "  a b  "
  assert_equal "$v" "a b"
  _trim_to v "abc"
  assert_equal "$v" "abc"
  _trim_to v $'\t\n x=1 \n\t'
  assert_equal "$v" "x=1"
}

@test "_trim_to: all-whitespace input assigns empty" {
  local v=stale
  _trim_to v $' \t '
  assert_equal "$v" ""
}
