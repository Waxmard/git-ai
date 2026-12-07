#!/usr/bin/env bats
load '../helpers/common'

setup() {
  load_bats_libs
  TEST_DIR="$(mktemp -d)"
  STUB_BIN="${TEST_DIR}/bin"
  mkdir -p "$STUB_BIN"
  source "${REPO_ROOT}/lib/ai-common.sh"
}

teardown() {
  rm -rf "$TEST_DIR"
}

# Write a `curl` stub that saves its argv and any `@file` payload, replies with
# the heredoc body, and exits with $1.
write_curl_stub() {
  {
    printf '#!/usr/bin/env bash\n'
    printf 'printf "%%s\\n" "$@" >"%s/curl-args"\n' "$TEST_DIR"
    printf 'for a in "$@"; do case $a in @*) cp "${a#@}" "%s/curl-body";; esac; done\n' "$TEST_DIR"
    printf 'cat <<'\''BODY_EOF'\''\n'
    cat
    printf 'BODY_EOF\nexit %s\n' "$1"
  } >"${STUB_BIN}/curl"
  chmod +x "${STUB_BIN}/curl"
}

@test "_run_anthropic_api: posts to the messages endpoint and prints the text" {
  write_curl_stub 0 <<'JSON'
{"content":[{"type":"text","text":"feat: add thing"}]}
JSON
  PATH="${STUB_BIN}:$PATH" run _run_anthropic_api "claude-test" "prompt" "input" "k"
  assert_success
  assert_output "feat: add thing"
  grep -qx 'https://api.anthropic.com/v1/messages' "${TEST_DIR}/curl-args"
  grep -qx 'anthropic-version: 2023-06-01' "${TEST_DIR}/curl-args"
  grep -q 'claude-test' "${TEST_DIR}/curl-body"
}

@test "_run_anthropic_api: a curl failure names the API" {
  write_curl_stub 22 </dev/null
  PATH="${STUB_BIN}:$PATH" run _run_anthropic_api "claude-test" "prompt" "input" "k"
  assert_failure
  assert_output --partial "Anthropic API request failed"
}

@test "_run_openai_compat_api: posts to BASE_URL/chat/completions and prints the content" {
  write_curl_stub 0 <<'JSON'
{"choices":[{"message":{"content":"feat: add thing"}}]}
JSON
  PATH="${STUB_BIN}:$PATH" run _run_openai_compat_api "https://example.test/v1" "gpt-test" "prompt" "input" "k" "Example API"
  assert_success
  assert_output "feat: add thing"
  grep -qx 'https://example.test/v1/chat/completions' "${TEST_DIR}/curl-args"
  grep -q 'gpt-test' "${TEST_DIR}/curl-body"
  ! grep -q '"thinking"' "${TEST_DIR}/curl-body"
}

@test "_run_openai_compat_api: a DeepSeek base_url turns thinking off" {
  write_curl_stub 0 <<'JSON'
{"choices":[{"message":{"content":"feat: add thing"}}]}
JSON
  PATH="${STUB_BIN}:$PATH" run _run_openai_compat_api "https://api.deepseek.com" "deepseek-flash" "prompt" "input" "k" "DeepSeek"
  assert_success
  grep -q '"thinking"' "${TEST_DIR}/curl-body"
}

@test "_run_openai_compat_api: a curl failure names the label" {
  write_curl_stub 22 </dev/null
  PATH="${STUB_BIN}:$PATH" run _run_openai_compat_api "https://example.test/v1" "gpt-test" "prompt" "input" "k" "Example API"
  assert_failure
  assert_output --partial "Example API request failed"
}
