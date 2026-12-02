#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load '../helpers/common'

setup() {
  load_bats_libs
  TEST_REPO="$(mktemp -d)"
  git -C "$TEST_REPO" init -q -b main
  git -C "$TEST_REPO" config user.email "test@test.com"
  git -C "$TEST_REPO" config user.name "Test"
  git -C "$TEST_REPO" commit -q --allow-empty -m "init"
  git -C "$TEST_REPO" checkout -q -b feature/test
  cd "$TEST_REPO"

  source "${REPO_ROOT}/lib/ai-common.sh"
  source "${REPO_ROOT}/bin/git-ai"

  run_provider() {
    printf 'PROVIDER_CALLED\n%s' "$4"
  }
  export -f run_provider

  echo "one" > one.txt
  git add one.txt
  git commit -q -m "feat: add first"
  FIRST_SHA="$(git rev-parse HEAD)"

  echo "two" > two.txt
  git add two.txt
  git commit -q -m "fix: add second"
}

teardown() {
  cd /tmp
  rm -rf "$TEST_REPO"
}

@test "cmd_pr: --from-sha narrows generation to new commits" {
  run cmd_pr codex gpt-5.4-mini --base main --from-sha "$FIRST_SHA"

  assert_success
  # two-pass prompt strips type prefix; check description word in <draft>
  assert_output --partial "add second"
  refute_output --partial "add first"
}

@test "cmd_pr: from subdirectory includes repo-root changed files" {
  mkdir -p nested
  cd nested

  run cmd_pr codex gpt-5.4-mini --base main --fresh

  assert_success
  assert_output --partial "one.txt"
  assert_output --partial "two.txt"
}

@test "cmd_pr: oversize diff aborts before provider call" {
  local i
  for ((i = 0; i < 200; i++)); do
    printf 'line %03d xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\n' "$i"
  done > huge.txt
  git add huge.txt
  git commit -q -m "feat: add huge file"

  GIT_AI_MAX_DIFF_BYTES=500 run cmd_pr codex gpt-5.4-mini --base main --fresh

  assert_failure
  assert_output --partial "exceeds limit"
  assert_output --partial "Largest changed files"
  assert_output --partial "huge.txt"
  refute_output --partial "PROVIDER_CALLED"
}

@test "cmd_pr: --fresh rejects --from-sha" {
  run cmd_pr codex gpt-5.4-mini --base main --fresh --from-sha "$FIRST_SHA"

  assert_failure
  assert_output --partial "failed to prepare PR context"
}

@test "cmd_pr: reuses cached output after a content-preserving rebase" {
  run cmd_pr codex gpt-5.4-mini --base main
  assert_success

  git checkout -q main
  echo "x" > other.txt
  git add other.txt
  git commit -q -m "chore: main moves"
  git checkout -q feature/test
  git rebase -q main

  run_provider() { printf 'SECOND_CALL'; }
  run cmd_pr codex gpt-5.4-mini --base main

  assert_success
  assert_output --partial "add second"
  refute_output --partial "SECOND_CALL"
}

@test "cmd_pr: regenerates when a rebase carries new work" {
  run cmd_pr codex gpt-5.4-mini --base main
  assert_success

  git checkout -q main
  echo "x" > other.txt
  git add other.txt
  git commit -q -m "chore: main moves"
  git checkout -q feature/test
  git rebase -q main
  echo "three" > three.txt
  git add three.txt
  git commit -q -m "feat: add third"

  run cmd_pr codex gpt-5.4-mini --base main

  assert_success
  assert_output --partial "add third"
}

@test "cmd_pr: accepts provider:model single-arg form" {
  run cmd_pr "codex:gpt-5.4-mini" --base main

  assert_success
  assert_output --partial "add second"
}

@test "cmd_pr: --branch-file writes sanitized branch on fresh and cached runs" {
  run_provider() {
    printf '===TITLE===\nfeat: add branch name flag\n===BRANCH===\nfeat/branch-name-flag\n===BODY===\nAdds flag.\n===END===\n'
  }
  export -f run_provider

  local bf1="${TEST_REPO}/branch-1.txt"
  local bf2="${TEST_REPO}/branch-2.txt"

  run --separate-stderr cmd_pr codex gpt-5.4-mini --base main --branch-file "$bf1"
  assert_success
  assert_output $'feat: add branch name flag\n\nAdds flag.'
  refute_output --partial "===BRANCH==="
  run cat "$bf1"
  assert_output "feat/branch-name-flag"

  run_provider() { printf 'SHOULD_NOT_RUN'; }
  export -f run_provider

  run --separate-stderr cmd_pr codex gpt-5.4-mini --base main --branch-file "$bf2"
  assert_success
  assert_output $'feat: add branch name flag\n\nAdds flag.'
  run cat "$bf2"
  assert_output "feat/branch-name-flag"
}

@test "cmd_pr: hints the suggested branch only while unpushed, and keeps the draft across the rename" {
  run_provider() {
    printf '===TITLE===\nfeat: add branch name flag\n===BRANCH===\nfeat/branch-name-flag\n===BODY===\nAdds flag.\n===END===\n'
  }
  export -f run_provider
  local hint="git-ai: suggested branch name: feat/branch-name-flag (rename with: git branch -m feat/branch-name-flag)"

  run --separate-stderr cmd_pr codex gpt-5.4-mini --base main
  assert_success
  assert_output $'feat: add branch name flag\n\nAdds flag.'
  assert_stderr --partial "$hint"

  run --separate-stderr cmd_pr codex gpt-5.4-mini --base main --branch-file "${TEST_REPO}/b.txt"
  assert_success
  refute_stderr --partial "suggested branch name"

  git update-ref refs/remotes/origin/feature/test HEAD
  run --separate-stderr cmd_pr codex gpt-5.4-mini --base main
  assert_success
  refute_stderr --partial "suggested branch name"
  git update-ref -d refs/remotes/origin/feature/test

  run_provider() { printf 'SHOULD_NOT_RUN'; }
  export -f run_provider
  git branch -m feat/branch-name-flag
  run --separate-stderr cmd_pr codex gpt-5.4-mini --base main
  assert_success
  assert_output $'feat: add branch name flag\n\nAdds flag.'
  assert_stderr --partial "no new commits since last generation"
  refute_stderr --partial "suggested branch name"
}

@test "cmd_pr: no new rename hint after adopting the suggested branch" {
  run_provider() {
    printf '===TITLE===\nfeat: add branch name flag\n===BRANCH===\nfeat/branch-name-flag\n===BODY===\nAdds flag.\n===END===\n'
  }
  export -f run_provider
  run --separate-stderr cmd_pr codex gpt-5.4-mini --base main
  assert_success

  git branch -m feat/branch-name-flag
  run --separate-stderr cmd_pr codex gpt-5.4-mini --base main
  assert_success
  assert_stderr --partial "no new commits since last generation"
  echo "three" > three.txt
  git add three.txt
  git commit -q -m "feat: add third"
  run_provider() {
    printf '===TITLE===\nfeat: add branch name flag\n===BRANCH===\nfeat/something-else\n===BODY===\nAdds flag.\n===END===\n'
  }
  export -f run_provider
  run --separate-stderr cmd_pr codex gpt-5.4-mini --base main
  assert_success
  assert_stderr --partial "updating existing PR draft"
  refute_stderr --partial "suggested branch name"
}

@test "cmd_pr: value flags without a value fail" {
  local flag
  for flag in --base --from-sha --branch-file; do
    run cmd_pr codex gpt-5.4-mini "$flag"
    assert_failure
    assert_output --partial "${flag} requires"
  done
}
