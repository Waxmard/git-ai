---
name: verify-git-ai
description: 'Use once after the last edit of a task that changed a file in this skill''s Source map (the setup wizard, provider calls, model discovery, or `git-ai pr`), or for "verify", "smoke test", "drive it", or "audit the verify skill": opens a sandboxed Rex float, drives the matching journeys in a real terminal, and saves screen captures as evidence.'
---

# Verify git-ai in a terminal

## When to run

Once per task, after the last edit and after the task's checks pass (`make lint test py-lint py-type-check py-test`), when the task changed a file named in the Source map below. Never after each edit. Tasks that changed only other files (prompts, `scripts/`, `test/`, docs, CI) skip it, as do message-wording tweaks and single-line fixes.

Scope of that run:

1. Look up each file the task changed in the Source map.
2. Drive at most two journeys: the ones the most changed files map to, ties broken by Source map order.
3. In each, drive only the steps for the behavior the task changed, plus the earlier steps that create the state they need.
4. Report every other mapped journey, every skipped step, and everything under "Not driven here" that the task touched as not driven.

Drive both journeys in one `scripts/verify.sh up` session, then run `scripts/verify.sh down`.

When a step fails, read the source for that behavior before changing anything. If git-ai does what the task intended and the step is out of date, fix the step and drive it once more. If git-ai is wrong, fix it, rerun the task's checks, and drive that step once more. If it still fails, stop, run `scripts/verify.sh down`, and report the failure with its evidence path.

The full sweep (every journey, in Source map order) runs only when the user asks.

## Source map

- `lib/setup.sh`, `lib/setup-edit.sh`, `lib/setup-auth.sh`, `lib/setup-vertex.sh`, `lib/setup-shadow.sh`, `lib/config.sh` → Wizard
- `lib/discovery.sh` → Model list, Wizard
- `lib/provider.sh`, `lib/auth.sh` → Live call
- `bin/git-ai` (`cmd_pr`), `python/git_ai/_pr_repo_cli.py`, `python/git_ai/_pr_incremental.py`, `python/git_ai/_generate.py`, `python/git_ai/_pr_prompt_build.py`, `python/git_ai/_pr_draft.py` → PR draft
- `bin/git-ai` (`cmd_commit`), `python/git_ai/_commit_cli.py` → not driven (it acts on the user's staged changes): report `git-ai commit <provider>` as the manual check

## Launch

`scripts/verify.sh up` opens a float labelled `verify-git-ai` over the Rex window you are running in, without taking focus, started in the repo root, and prints `BLOCK=`, `SIZE=`, `SANDBOX=` and `EVIDENCE=`. It needs Rex: if `up` fails with `rex is required` or `Run inside a Rex pane`, do not drive another way; report every mapped journey as not driven and give its first command (`git-ai setup`, or `git-ai pr <provider> --base dev`) as the manual check. Inside the float `git-ai` is this working tree's `bin/git-ai`, and `XDG_CONFIG_HOME` is a throwaway directory holding a copy of the user's `options.conf`, so wizard edits never reach the real config. API keys still come from the user's keychain or environment. The model cache starts empty.

## Drive

- Type with `scripts/verify.sh type '<text>' enter`; press keys alone with `scripts/verify.sh key <key>...`. Key names are Rex's: `enter`, `tab`, `escape`, `space`, `up`, `down`, `ctrl+c`. In an fzf picker, type a few letters of the row to filter it, then `enter`. `tab` marks a row in a multi-select picker; `escape` cancels.
- Never call `rex send`, `rex send-key` or `rex capture` yourself: without the verify block they act on the pane you are running in.
- Wait with `scripts/verify.sh wait '<text on screen>' [seconds]`. No fixed sleeps. The wait text must not appear in the command you typed: the echoed command line matches too, so wait for `PR1-EXIT=0`, not `PR1-EXIT=`. `wait`, `screen` and `shot` read the last screenful of output, so text from an earlier step can still match: give each command its own marker.
- `$SANDBOX` and `$EVIDENCE` are not set inside the float: type the literal paths `up` printed.
- Read the screen with `scripts/verify.sh screen` before choosing a row: pickers list whatever the config and the provider return.
- Proof is the end state the step names, read from `$SANDBOX/git-ai/options.conf` or the command's output. "The menu opened" is not proof. Never edit that file by hand to stand in for a wizard step.

### Wizard

Start with `git-ai setup` and wait for `Action (Enter to finish)>`.

- "Change Vertex AI projects (GCP)": filter with `typeaproject`, `Tab` to mark the `— type a project id… —` row, `Enter`, type `verify-scratch` at `Additional project id(s), comma-separated:`, then `Enter` in the `models for Vertex AI [verify-scratch]>` picker to keep the inherited pins → `options.conf` gains `[vertex-gemini@verify-scratch]` and `[vertex-anthropic@verify-scratch]`; every other section is unchanged.
- "Change a provider's models", pick Vertex AI, then the `verify-scratch — …` row in the `Models for>` picker, `Tab` one more model → only the two `@verify-scratch` sections change.
- "Change Vertex AI projects (GCP)": filter with `verify-scratch`, `Tab` to unmark it, `Enter` → the screen shows `Dropped: verify-scratch`, both sections are gone, and `diff` against the user's real `options.conf` is empty.
- Older shared layout: write `[vertex]\nprojects = verify-scratch\n\n[vertex-gemini]\ngemini-x\n` to `$SANDBOX/legacy/git-ai/options.conf`, `export XDG_CONFIG_HOME=$SANDBOX/legacy`, run `git-ai setup`, "Change a provider's models", `Enter` on Vertex AI → the screen shows `older shared layout` before any model picker opens, and the file is byte-identical. Then "Remove a provider", Vertex AI, answer `y` to `Remove Vertex AI and its model pins? [y/N]` → the summary shows `(none)`. `export XDG_CONFIG_HOME=$SANDBOX` afterwards.
- Finish each wizard run with Enter on "Done" and wait for `Done. Config saved at`.

### Model list

- `bash -c 'source lib/ai-common.sh; _fetch_models <provider>'; echo ML-EXIT=$?` with the provider the task touched (default `openai-api`) → at least one model id and `ML-EXIT=0`.

### Live call and PR draft

Use provider `openai-api` and the first model pinned under `[openai-api]` in `options.conf`, unless the task changed another provider's runner and the config has that provider. Redirect stdout so git-ai sees a non-terminal and leaves the clipboard alone.

- `git-ai pr <provider> <model> --base dev --fresh >"<EVIDENCE>/pr-1.out" 2>"<EVIDENCE>/pr-1.err"; echo PR1-EXIT=$?` → `PR1-EXIT=0`; `pr-1.out` holds a title and a body; `pr-1.err` has no `failed to prepare PR context`.
- The same command without `--fresh`, to `pr-2.out`/`pr-2.err`, ending `echo PR2-EXIT=$?` → `PR2-EXIT=0`; `pr-2.err` contains `no new commits since last generation, using cached output`; `pr-2.out` is identical to `pr-1.out`.

## Not driven here

- Paste handling of the terminal app (Cmd+V into the key prompt): `verify.sh type` writes straight to the terminal, so the app's paste path is never exercised. Manual check: paste a key in `git-ai setup` → "Add a provider" and read the `Captured N chars` line.
- Storing an API key: it would write to the real keychain.
- The clipboard copy and the `$EDITOR` round trip.
- `git-ai commit`: see the Source map.
- A provider the user's config does not have.

## Evidence

Captures go in the `EVIDENCE` folder `up` printed (`.verify/evidence/<YYYYMMDD-HHMMSS>/`). Save one per step with `scripts/verify.sh shot NN-<step>`, taken after the end state is on screen. The final report lists the journeys and steps driven, the evidence paths, and what was not driven.

## Cleanup

`scripts/verify.sh down` after the last drive and after every failed attempt. It closes the float, restores the repo's saved PR draft state from before `up`, and deletes the sandbox. Evidence survives.

## Upkeep

Triggered by "audit the verify skill".

1. For each journey, read the source it names and fix drift in menu labels, messages and file names.
2. Drive every journey once live.
3. Edit only this skill and `scripts/verify.sh`, never product code.
4. A behavior git-ai no longer has is either skill drift (fix the skill) or a product bug (report it; do not paper over it).

Report the outcome as one of `clean`, `changed`, or `blocked`, with the evidence paths.

## Gotchas

- A keychain item created with `-T ""` raises an approval dialog on every read; a step that waits on one times out. Report it as not driven rather than retrying.
- Never type a space into a multi-select picker's filter: Space marks the focused row, so `type a project` silently unmarked a current project. Filter with spaceless text such as `typeaproject`.
- A running `git-ai setup` keeps the `lib/` code it loaded at start. After fixing a bug mid-drive, finish the wizard with "Done" and start it again before driving the step once more.
- The projects picker may first print `gcloud could not list projects for: <account>`. That account's projects are missing from the list; the custom row still works.
- The float takes its size from the Rex window, so `SIZE=` varies. Under about 160 columns, wide picker rows are cut: enlarge the Rex window, then `down` and `up` again.
