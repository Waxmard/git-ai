#!/usr/bin/env bats
load '../helpers/common'

# Exercises the live model-discovery layer with a stub PATH: `curl` and `gcloud`
# are replaced by fixtures so the JSON parsing / filtering and the on-disk cache
# can be tested deterministically offline.
setup() {
  load_bats_libs
  source "${REPO_ROOT}/lib/ai-common.sh"

  TEST_XDG="$(mktemp -d)"
  export XDG_CONFIG_HOME="$TEST_XDG"
  CACHE="${TEST_XDG}/git-ai/models-cache"
  mkdir -p "$CACHE"

  STUB="$(mktemp -d)"
  export PATH="${STUB}:${PATH}"
  unset GEMINI_API_KEY ANTHROPIC_API_KEY OPENAI_API_KEY
}

teardown() {
  rm -rf "$TEST_XDG" "$STUB"
  unset XDG_CONFIG_HOME GEMINI_API_KEY ANTHROPIC_API_KEY OPENAI_API_KEY
}

# Write a `curl` stub that prints FIXTURE (ignoring all args) and exits 0.
stub_curl_ok() {
  { printf '#!/bin/sh\ncat <<'\''FIXTURE_EOF'\''\n'; cat; printf 'FIXTURE_EOF\n'; } | write_stub "${STUB}/curl"
}

stub_curl_fail() {
  printf '#!/bin/sh\nexit 22\n' | write_stub "${STUB}/curl"
}

# --- cache behaviour ---

@test "discover_models: serves a fresh cache without fetching" {
  printf 'model-a\nmodel-b\n' >"${CACHE}/gemini-api.list"
  stub_curl_fail  # must not be consulted
  run discover_models gemini-api
  assert_success
  assert_line --index 0 "model-a"
  assert_line --index 1 "model-b"
}

@test "discover_models: --refresh bypasses the cache and refetches" {
  printf 'stale-model\n' >"${CACHE}/gemini-api.list"
  export GEMINI_API_KEY=x
  stub_curl_ok <<'JSON'
{"models":[{"name":"models/fresh-model","supportedGenerationMethods":["generateContent"]}]}
JSON
  run discover_models gemini-api --refresh
  assert_success
  assert_output "fresh-model"
}

@test "discover_models: serves a stale cache when the fetch fails" {
  printf 'cached-model\n' >"${CACHE}/gemini-api.list"
  touch -t 202001010000 "${CACHE}/gemini-api.list"  # force stale
  export GIT_AI_MODELS_TTL_MIN=1
  stub_curl_fail
  run discover_models gemini-api
  assert_success
  assert_output "cached-model"
}

@test "discover_models: caches a successful fetch to disk" {
  export GEMINI_API_KEY=x
  stub_curl_ok <<'JSON'
{"models":[{"name":"models/gemini-x","supportedGenerationMethods":["generateContent"]}]}
JSON
  run discover_models gemini-api
  assert_success
  assert_output "gemini-x"
  [ -s "${CACHE}/gemini-api.list" ]
  run cat "${CACHE}/gemini-api.list"
  assert_output "gemini-x"
}

@test "discover_models: returns non-zero when nothing can be discovered" {
  stub_curl_fail
  run discover_models gemini-api
  assert_failure
  assert_output ""
}

# --- per-provider fetch parsing / filtering ---

@test "_fetch_models_gemini_api: keeps only generateContent models, strips prefix" {
  export GEMINI_API_KEY=x
  stub_curl_ok <<'JSON'
{"models":[
  {"name":"models/gemini-3.5-pro","supportedGenerationMethods":["generateContent","countTokens"]},
  {"name":"models/embedding-001","supportedGenerationMethods":["embedContent"]},
  {"baseModelId":"gemini-3.5-flash","name":"models/gemini-3.5-flash-002","supportedGenerationMethods":["generateContent"]}
]}
JSON
  run _fetch_models_gemini_api
  assert_success
  assert_line "gemini-3.5-pro"
  assert_line "gemini-3.5-flash"
  refute_line --partial "embedding"
}

@test "_fetch_models_anthropic_api: lists data[].id in order" {
  export ANTHROPIC_API_KEY=x
  stub_curl_ok <<'JSON'
{"data":[{"id":"claude-opus-4-6","type":"model"},{"id":"claude-haiku-4-5","type":"model"}]}
JSON
  run _fetch_models_anthropic_api
  assert_success
  assert_line --index 0 "claude-opus-4-6"
  assert_line --index 1 "claude-haiku-4-5"
}

@test "_fetch_models_antigravity: takes the id column, drops progress output" {
  write_stub "${STUB}/agy" <<'EOF'
#!/bin/sh
echo "Fetching available models..." >&2
printf 'gemini-3.7-flash-medium\tGemini 3.7 Flash (Medium)\n'
printf 'claude-sonnet-4-6\tClaude Sonnet 4.6 (Thinking)\n'
EOF
  run _fetch_models_antigravity
  assert_success
  assert_line --index 0 "gemini-3.7-flash-medium"
  assert_line --index 1 "claude-sonnet-4-6"
}

@test "_fetch_models_antigravity: no CLI yields nothing" {
  PATH="$STUB" run _fetch_models_antigravity
  assert_failure
  assert_output ""
}

@test "_fetch_models_openai_api: filters out non-chat models" {
  export OPENAI_API_KEY=x
  stub_curl_ok <<'JSON'
{"data":[
  {"id":"gpt-5.4"},
  {"id":"gpt-5.4-mini"},
  {"id":"text-embedding-3-large"},
  {"id":"tts-1"},
  {"id":"dall-e-3"},
  {"id":"o3"}
]}
JSON
  run _fetch_models_openai_api
  assert_success
  assert_line "gpt-5.4"
  assert_line "gpt-5.4-mini"
  assert_line "o3"
  refute_line "text-embedding-3-large"
  refute_line "tts-1"
  refute_line "dall-e-3"
}

@test "_fetch_models: openai-api with base_url lists that host's ids unfiltered" {
  export OPENAI_API_KEY=x
  mkdir -p "${TEST_XDG}/git-ai"
  printf '[openai-api]\nbase_url = https://example.test/\n' >"${TEST_XDG}/git-ai/options.conf"
  stub_curl_ok <<'JSON'
{"data":[{"id":"alpha-flash"},{"id":"beta-pro"}]}
JSON
  run _fetch_models openai-api
  assert_success
  assert_line --index 0 "alpha-flash"
  assert_line --index 1 "beta-pro"
}

@test "discover_models: base_url gets its own cache, not the default host's" {
  printf 'gpt-5.4\n' >"${CACHE}/openai-api.list"
  export OPENAI_API_KEY=x
  printf '[openai-api]\nbase_url = https://example.test/\n' >"${TEST_XDG}/git-ai/options.conf"
  stub_curl_ok <<'JSON'
{"data":[{"id":"alpha-flash"}]}
JSON
  run discover_models openai-api
  assert_success
  assert_output "alpha-flash"
  stub_curl_fail
  run discover_models openai-api
  assert_output "alpha-flash"
}

@test "discover_models: base_url never falls back to models.dev" {
  printf '{"openai":{"models":{"gpt-5.4":{}}}}\n' >"${CACHE}/_modelsdev.json"
  printf '[openai-api]\nbase_url = https://example.test\n' >"${TEST_XDG}/git-ai/options.conf"
  export OPENAI_API_KEY=x
  stub_curl_fail
  run discover_models openai-api
  assert_failure
  assert_output ""
}

@test "openai_compat_base_url: config override wins and drops a trailing slash" {
  run openai_compat_base_url openai-api
  assert_output "https://api.openai.com/v1"
  mkdir -p "${TEST_XDG}/git-ai"
  printf '[openai-api]\nbase_url = https://example.test/\n' >"${TEST_XDG}/git-ai/options.conf"
  run openai_compat_base_url openai-api
  assert_success
  assert_output "https://example.test"
}

@test "_fetch_models_vertex: family filter + text-only, strips path and non-text variants" {
  # gcloud stub: any invocation (token mint + `config get-value project` for the
  # quota project) succeeds.
  printf '#!/bin/sh\necho fake\n' | write_stub "${STUB}/gcloud"
  stub_curl_ok <<'JSON'
{"publisherModels":[
  {"name":"publishers/google/models/gemini-3.5-pro"},
  {"name":"publishers/google/models/imagen-3.0"},
  {"name":"publishers/google/models/gemini-embedding-001"},
  {"name":"publishers/google/models/gemini-2.5-flash-tts"},
  {"name":"publishers/google/models/gemini-3.5-flash"}
]}
JSON
  run _fetch_models_vertex vertex-gemini google
  assert_success
  assert_line "gemini-3.5-pro"
  assert_line "gemini-3.5-flash"
  refute_line "imagen-3.0"            # wrong family
  refute_line "gemini-embedding-001"  # non-text variant
  refute_line "gemini-2.5-flash-tts"  # non-text variant
}

@test "_fetch_models_vertex: prefers per-project sections over active gcloud project and fails over on 403" {
  unset GOOGLE_VERTEX_PROJECT GOOGLE_CLOUD_PROJECT
  cat >"${TEST_XDG}/git-ai/options.conf" <<'CONF'
[vertex-gemini@proj-denied]
account = first@example.test

[vertex-gemini@proj-ok]
account = second@example.test
CONF
  local glog="${TEST_XDG}/gcloud.log" clog="${TEST_XDG}/curl.log"
  cat <<STUB | write_stub "${STUB}/gcloud"
#!/bin/sh
printf '%s\n' "\$*" >>"${glog}"
case "\$*" in
  *"config get-value project"*) printf 'unrelated-active\n' ;;
  *) printf 'tok\n' ;;
esac
STUB
  cat <<STUB | write_stub "${STUB}/curl"
#!/bin/sh
cfg=""
while [ \$# -gt 0 ]; do
  if [ "\$1" = "-K" ]; then cfg="\$2"; shift 2; continue; fi
  shift
done
proj=\$(sed -n 's/.*X-Goog-User-Project: \([^"]*\)".*/\1/p' "\$cfg")
printf '%s\n' "\$proj" >>"${clog}"
if [ "\$proj" = "proj-ok" ]; then
  printf '{"publisherModels":[{"name":"publishers/google/models/gemini-helium"}]}\n'
  exit 0
fi
exit 22
STUB
  run _fetch_models_vertex vertex-gemini google
  assert_success
  assert_output "gemini-helium"
  run cat "$clog"
  assert_line --index 0 "proj-denied"
  assert_line --index 1 "proj-ok"
  refute_line "unrelated-active"
  run cat "$glog"
  assert_line --partial "--account=first@example.test"
  assert_line --partial "--account=second@example.test"
}

@test "_fetch_models_vertex: qualified profile resolves project override and account" {
  cat >"${TEST_XDG}/git-ai/options.conf" <<'CONF'
[vertex-gemini@alias]
project = real-gcp-id
account = alias@example.test
CONF
  local glog="${TEST_XDG}/gcloud.log" clog="${TEST_XDG}/curl.log"
  cat <<STUB | write_stub "${STUB}/gcloud"
#!/bin/sh
printf '%s\n' "\$*" >>"${glog}"
printf 'tok\n'
STUB
  cat <<STUB | write_stub "${STUB}/curl"
#!/bin/sh
cfg=""
while [ \$# -gt 0 ]; do
  if [ "\$1" = "-K" ]; then cfg="\$2"; shift 2; continue; fi
  shift
done
sed -n 's/.*X-Goog-User-Project: \([^"]*\)".*/\1/p' "\$cfg" >>"${clog}"
printf '{"publisherModels":[{"name":"publishers/google/models/gemini-helium"}]}\n'
STUB
  run _fetch_models_vertex vertex-gemini@alias google
  assert_success
  assert_output "gemini-helium"
  run cat "$clog"
  assert_output "real-gcp-id"
  run cat "$glog"
  assert_line --partial "--account=alias@example.test"
}

@test "_fetch_models_vertex: section credentials reach the token call" {
  cat >"${TEST_XDG}/git-ai/options.conf" <<'CONF'
[vertex-gemini@p]
project = p
credentials = /x/creds.json
CONF
  local glog="${TEST_XDG}/gcloud.log"
  cat <<STUB | write_stub "${STUB}/gcloud"
#!/bin/sh
printf 'creds=%s\n' "\${GOOGLE_APPLICATION_CREDENTIALS:-}" >>"${glog}"
printf 'tok\n'
STUB
  stub_curl_ok <<'JSON'
{"publisherModels":[{"name":"publishers/google/models/gemini-helium"}]}
JSON
  run _fetch_models_vertex vertex-gemini@p google
  assert_success
  assert_output "gemini-helium"
  run cat "$glog"
  assert_line "creds=/x/creds.json"
}

# --- models.dev keyless fallback ---

@test "_fetch_models_modelsdev: extracts the mapped provider, filters non-text" {
  cat >"${CACHE}/_modelsdev.json" <<'JSON'
{"anthropic":{"models":{"claude-opus-4-8":{},"claude-haiku-4-5":{},"claude-tts-1":{}}},
 "openai":{"models":{"gpt-5.4":{},"text-embedding-3":{},"o3":{}}}}
JSON
  run _fetch_models_modelsdev claude-code
  assert_success
  assert_line "claude-opus-4-8"
  assert_line "claude-haiku-4-5"
  refute_line "claude-tts-1"
}

@test "_fetch_models_modelsdev: openai mapping keeps gpt/o ids only" {
  cat >"${CACHE}/_modelsdev.json" <<'JSON'
{"openai":{"models":{"gpt-5.4":{},"text-embedding-3":{},"o3":{},"dall-e-3":{}}}}
JSON
  run _fetch_models_modelsdev codex
  assert_success
  assert_line "gpt-5.4"
  assert_line "o3"
  refute_line "text-embedding-3"
  refute_line "dall-e-3"
}

@test "discover_models: a keyless CLI provider falls back to models.dev without writing provider cache" {
  cat >"${CACHE}/_modelsdev.json" <<'JSON'
{"anthropic":{"models":{"claude-opus-4-8":{}}}}
JSON
  run discover_models claude-code
  assert_success
  assert_line "claude-opus-4-8"
  [ ! -e "${CACHE}/claude-code.list" ]
}

@test "discover_models: stale authed cache beats models.dev on fetch failure" {
  printf 'gemini-helium\n' >"${CACHE}/vertex-gemini.list"
  touch -t 202001010000 "${CACHE}/vertex-gemini.list"
  export GIT_AI_MODELS_TTL_MIN=1
  cat >"${CACHE}/_modelsdev.json" <<'JSON'
{"google":{"models":{"gemini-2.5-flash":{}}}}
JSON
  stub_curl_fail
  run discover_models vertex-gemini
  assert_success
  assert_output "gemini-helium"
  run cat "${CACHE}/vertex-gemini.list"
  assert_output "gemini-helium"
}
