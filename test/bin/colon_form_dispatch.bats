#!/usr/bin/env bats
load '../helpers/common'

setup() {
  load_bats_libs
  TEST_REPO="$(make_test_repo)"
  cd "$TEST_REPO"
  source "${REPO_ROOT}/lib/ai-common.sh"
  source "${REPO_ROOT}/bin/git-ai"

  # Stub run_provider so cmd_commit / cmd_pr are exercised without hitting a real LLM.
  # Mirrors the real side effect of writing to choice history on success.
  run_provider() {
    printf 'STUB provider=%s model=%s tool=%s\n' "$2" "$5" "$1"
    printf '%s\n' "$4"
    push_choice_history "$1" "$2:$5"
  }
  export -f run_provider

  # Stage a trivial change so cmd_commit's "no staged changes" guard passes.
  echo "hello" > file.txt
  git add file.txt
}

teardown() {
  cd /tmp
  rm -rf "$TEST_REPO"
}

@test "cmd_commit: accepts provider:model single-arg form and records history" {
  run cmd_commit "claude-code:claude-sonnet-4-6"
  assert_success
  assert_output --partial "provider=claude-code model=claude-sonnet-4-6"
  run get_choice_history commit
  assert_success
  assert_line --index 0 "claude-code:claude-sonnet-4-6"
}

@test "cmd_commit: two-arg form still resolves identically" {
  run cmd_commit "claude-code" "claude-sonnet-4-6"
  assert_success
  assert_output --partial "provider=claude-code model=claude-sonnet-4-6"
}

@test "cmd_commit: empty provider response never opens the editor" {
  run_provider() { :; }
  _commit_prompt_and_run() { printf 'EDITOR_OPENED\n'; }

  run cmd_commit "codex:gpt-5.4-mini"

  assert_failure
  assert_output --partial "codex returned an empty commit message"
  refute_output --partial "EDITOR_OPENED"
}

@test "cmd_commit: no staged changes fails before provider invocation" {
  git restore --staged file.txt

  run cmd_commit "codex:gpt-5.4-mini"

  assert_failure
  assert_output --partial "No staged changes to summarize"
  refute_output --partial "STUB provider="
}

@test "cmd_commit: from subdirectory includes repo-root staged changes" {
  mkdir -p nested
  cd nested

  run cmd_commit "codex:gpt-5.4-mini"

  assert_success
  assert_output --partial "file.txt"
}

@test "cmd_commit: includes a small pure lockfile change" {
  git restore --staged file.txt
  printf 'name = "urllib3"\nversion = "2.6.0"\n' > uv.lock
  git add uv.lock

  run cmd_commit "codex:gpt-5.4-mini"

  assert_success
  assert_output --partial "<changed_files>"
  assert_output --partial "uv.lock"
  assert_output --partial "urllib3"
}

@test "cmd_commit: accepts profile-qualified provider (base@profile:model) and records history" {
  run cmd_commit "vertex-anthropic@acme:claude-sonnet-4-6"
  assert_success
  assert_output --partial "provider=vertex-anthropic@acme model=claude-sonnet-4-6"
  run get_choice_history commit
  assert_success
  assert_line --index 0 "vertex-anthropic@acme:claude-sonnet-4-6"
}

@test "cmd_commit: profile-qualified two-arg form resolves identically" {
  run cmd_commit "vertex-anthropic@sandbox" "claude-sonnet-4-6"
  assert_success
  assert_output --partial "provider=vertex-anthropic@sandbox model=claude-sonnet-4-6"
}

@test "cmd_commit last: pushes last into history" {
  save_last_message commit "saved message"
  run cmd_commit "last"
  assert_success
  run get_choice_history commit
  assert_success
  assert_line --index 0 "last"
}

@test "cmd_pr: rejects 'last' as a provider token" {
  run cmd_pr "last"
  assert_failure
  assert_output --partial "unknown argument: last"
}

@test "antigravity: commit, pr and models refuse it with the reason; providers omits it" {
  local cmd
  for cmd in cmd_commit cmd_pr cmd_models; do
    run "$cmd" antigravity
    assert_failure
    assert_output --partial "antigravity is disabled"
    refute_output --partial "STUB provider"
  done
  save_last_provider commit antigravity
  run cmd_providers commit
  assert_success
  refute_output --partial antigravity
}
