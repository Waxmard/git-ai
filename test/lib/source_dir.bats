#!/usr/bin/env bats
load '../helpers/common'

setup() {
  load_bats_libs
  TEST_DIR="$(mktemp -d)"
}

teardown() {
  rm -rf "$TEST_DIR"
}

@test "_source_dir: a symlinked ai-common.sh resolves to the real lib dir" {
  ln -s "${REPO_ROOT}/lib/ai-common.sh" "${TEST_DIR}/ai-common.sh"
  run bash -c 'unset GIT_AI_PKG_DIR; source "$1/ai-common.sh" && cd / && [[ -d "$GIT_AI_PKG_DIR" ]] && printf "%s\n" "$_AI_COMMON_DIR"' _ "$TEST_DIR"
  assert_success
  assert_output "$(cd "${REPO_ROOT}/lib" && pwd -P)"
}

@test "_source_dir: a relative source path yields an absolute package dir" {
  run bash -c 'unset GIT_AI_PKG_DIR; cd "$1/lib" && source ai-common.sh && cd / && [[ "$GIT_AI_PKG_DIR" == /* && -d "$GIT_AI_PKG_DIR" ]]' _ "$REPO_ROOT"
  assert_success
}
