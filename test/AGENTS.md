# AGENTS.md — `test/`

Guidance for AI coding agents working under `test/`. The repo-wide guide is the root `AGENTS.md`.

## Suites

- **BATS** — `test/bin/`, `test/lib/`, run via `make test` or `npm test` (`.github/workflows/test.yml`).
- **pytest** — `test/python/`, run via `make py-test` or `uv run pytest` (`.github/workflows/python.yml`).

Shell helpers now live across `lib/{auth,discovery,config,provider}.sh` but load through the `lib/ai-common.sh` umbrella — tests source only the umbrella. The wizard libs (`lib/setup.sh` / `lib/setup-edit.sh` / `lib/setup-auth.sh` / `lib/setup-vertex.sh` / `lib/setup-shadow.sh`) are exercised by sourcing `bin/git-ai`. Tests that touch provider APIs stub `curl` / `gcloud` / `security` / the provider CLIs on `PATH`; discovery tests run against seeded caches with the network blocked.

## Intentionally not covered

These require live external processes, so they are excluded on purpose — not accidentally missed:

- `run_provider()` dispatch against a live provider: the API runners are covered with a stubbed `curl` (`test/lib/api_runners.bats`, `gemini_api.bats`, `vertex_auth.bats`)
- `cmd_commit()` / `cmd_pr()` against a live provider — the end-to-end paths are covered with `run_provider` stubbed (see `test/bin/auto_clipboard.bats`)
- `resolve_api_key()` — platform-specific (Keychain, etc.)

No coverage threshold is enforced, precisely because that exclusion list is deliberate. When adding a helper function, add a corresponding `.bats` file in `test/lib/` or `test/bin/`, or a `test_*.py` file in `test/python/`.
