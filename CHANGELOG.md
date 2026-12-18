# Changelog

## [7.2.0](https://github.com/Waxmard/git-ai/compare/v7.1.0...v7.2.0) (2026-12-18)


### Features

* add pull-all to update every repo under a directory ([#187](https://github.com/Waxmard/git-ai/issues/187)) ([abf0d3b](https://github.com/Waxmard/git-ai/commit/abf0d3b8dbb955a6c1f2744c5d0baed14676c968))
* re-enable the antigravity provider ([44e16ff](https://github.com/Waxmard/git-ai/commit/44e16ff30f3fbb45e0f3b664af5024a8fc19e414))


### Bug Fixes

* discover Vertex AI models from configured project profiles ([#190](https://github.com/Waxmard/git-ai/issues/190)) ([c6fb809](https://github.com/Waxmard/git-ai/commit/c6fb809dcfe059c47fde1c560d4b03979f0ef83d))

## [7.1.0](https://github.com/Waxmard/git-ai/compare/v7.0.0...v7.1.0) (2026-12-07)


### Features

* suggest a short branch name in git-ai pr ([#181](https://github.com/Waxmard/git-ai/issues/181)) ([03ac7bc](https://github.com/Waxmard/git-ai/commit/03ac7bc2fcb85e46691a4c1794401ce215d635d1))


### Performance Improvements

* make git-ai generate commit and PR text faster ([#183](https://github.com/Waxmard/git-ai/issues/183)) ([a1cbaf0](https://github.com/Waxmard/git-ai/commit/a1cbaf02f90d11d5c16c5eae3cb745977e268841))

## [7.0.0](https://github.com/Waxmard/git-ai/compare/v6.14.0...v7.0.0) (2026-11-30)


### ⚠ BREAKING CHANGES

* disable the antigravity provider

### Bug Fixes

* disable the antigravity provider ([f62d1c3](https://github.com/Waxmard/git-ai/commit/f62d1c3a90ff79065d3e3e0ee224f49cfb50727c))
* refuse legacy Vertex config before setup pickers open ([#177](https://github.com/Waxmard/git-ai/issues/177)) ([6935601](https://github.com/Waxmard/git-ai/commit/6935601dba18d88e20c5f96b1db702a2c464a1e6))

## [6.14.0](https://github.com/Waxmard/git-ai/compare/v6.13.0...v6.14.0) (2026-11-09)


### Features

* auto-copy commit and PR output to clipboard in interactive mode ([#166](https://github.com/Waxmard/git-ai/issues/166)) ([abfacc7](https://github.com/Waxmard/git-ai/commit/abfacc77e12a0581cb163ee7dc95a09289dce62a))


### Bug Fixes

* stop leaving end markers on the last line of commits and PRs ([#169](https://github.com/Waxmard/git-ai/issues/169)) ([7affc08](https://github.com/Waxmard/git-ai/commit/7affc0866606e947e9bef1af123d5d451a866a40))
* stop PR output from auto-linking bare issue and MR refs ([#168](https://github.com/Waxmard/git-ai/issues/168)) ([d01b2ab](https://github.com/Waxmard/git-ai/commit/d01b2aba9641607a5fc0cc28f13efc1653ca2a65))


### Continuous Integration

* bump uv.lock package version in release-please ([b2cb3f2](https://github.com/Waxmard/git-ai/commit/b2cb3f24b680a97fd6a2d9b37a56b8abd82646ef))

## [6.13.0](https://github.com/Waxmard/git-ai/compare/v6.12.0...v6.13.0) (2026-10-28)


### Features

* allow Space to toggle items in setup menus ([#156](https://github.com/Waxmard/git-ai/issues/156)) ([f664625](https://github.com/Waxmard/git-ai/commit/f664625c651047612115d31e9008dea3876d3af2))


### Bug Fixes

* drop post-response babble and trailing continuation dumps ([#155](https://github.com/Waxmard/git-ai/issues/155)) ([945d23b](https://github.com/Waxmard/git-ai/commit/945d23bbd0ed91e813042b38daef78f518f2f736))
* offer account pin when Vertex Anthropic inherits wrong account ([d8d3f00](https://github.com/Waxmard/git-ai/commit/d8d3f00639789b48f14726e7c2c64726858640a3))
* pipe Antigravity prompt over stdin instead of -p ([#160](https://github.com/Waxmard/git-ai/issues/160)) ([8db11c2](https://github.com/Waxmard/git-ai/commit/8db11c2a436d630b04669769ae0b88c139d29dc3))
* show gcloud errors and login hints on Vertex auth failures ([#158](https://github.com/Waxmard/git-ai/issues/158)) ([c313dd8](https://github.com/Waxmard/git-ai/commit/c313dd8bbb77c616538c1c14e532085b080cac05))


### Continuous Integration

* rebase dev onto main during release back-sync ([b47dcc6](https://github.com/Waxmard/git-ai/commit/b47dcc6cb6bdc5f88cfa0266c5fc2fe5ada9609b))

## [6.12.0](https://github.com/Waxmard/git-ai/compare/v6.11.0...v6.12.0) (2026-10-16)


### Features

* focus generated commits and PRs on user-facing outcomes ([#149](https://github.com/Waxmard/git-ai/issues/149)) ([e4a01b5](https://github.com/Waxmard/git-ai/commit/e4a01b59a2ce29d1ba9b4ec789d14c9cda668d91))


### Bug Fixes

* fail cleanly on empty or missing OpenAI chat response content ([748d130](https://github.com/Waxmard/git-ai/commit/748d1303449d9a7ea90ab4967e376276ac7e57b2))

## [6.11.0](https://github.com/Waxmard/git-ai/compare/v6.10.0...v6.11.0) (2026-10-01)


### Features

* add OpenAI-compatible dispatch ([#141](https://github.com/Waxmard/git-ai/issues/141)) ([4143368](https://github.com/Waxmard/git-ai/commit/41433686f5a35d2ad54b6684a5993cad31afdf09))
* focus PR verification guidance on runtime behavior ([#145](https://github.com/Waxmard/git-ai/issues/145)) ([47e21da](https://github.com/Waxmard/git-ai/commit/47e21da35def1c0db8c7b3a7b17232fa5c978d5e))
* target OpenAI-compatible hosts and block providers by directory ([#144](https://github.com/Waxmard/git-ai/issues/144)) ([872f888](https://github.com/Waxmard/git-ai/commit/872f8889238d982e8bdfa29b6ac045ea5689d395))


### Code Refactoring

* streamline shell and Python internal helpers ([#143](https://github.com/Waxmard/git-ai/issues/143)) ([6e360ce](https://github.com/Waxmard/git-ai/commit/6e360cefb2af478658a982ae03b7fbf409a8daf1))

## [6.10.0](https://github.com/Waxmard/git-ai/compare/v6.9.0...v6.10.0) (2026-09-14)


### Features

* add build_repo_commit_prompt and cap file patches at 50 KB ([#137](https://github.com/Waxmard/git-ai/issues/137)) ([124938b](https://github.com/Waxmard/git-ai/commit/124938b34f78617c63b42256629f99d2aa9c19be))

## [6.9.0](https://github.com/Waxmard/git-ai/compare/v6.8.0...v6.9.0) (2026-09-11)


### Features

* include bounded lockfile context in generated text ([#132](https://github.com/Waxmard/git-ai/issues/132)) ([7498ee4](https://github.com/Waxmard/git-ai/commit/7498ee4c9580a30e58feb8582611c74d12c0b449))


### Bug Fixes

* flag breaking changes across every PR generation path ([#134](https://github.com/Waxmard/git-ai/issues/134)) ([74476c8](https://github.com/Waxmard/git-ai/commit/74476c8532e930457ca08f49ce13130e05623769))


### Miscellaneous Chores

* **ci:** bump the actions group across 1 directory with 3 updates ([7a141b6](https://github.com/Waxmard/git-ai/commit/7a141b6f797818655f24d14ede7342ef74cca6e8))
* update recommended provider models ([56363fd](https://github.com/Waxmard/git-ai/commit/56363fd765ed97f506f2186b9c356d1ca757b4e9))

## [6.8.0](https://github.com/Waxmard/git-ai/compare/v6.7.2...v6.8.0) (2026-08-19)


### Features

* add Antigravity provider and call Gemini API directly ([#127](https://github.com/Waxmard/git-ai/issues/127)) ([2119e50](https://github.com/Waxmard/git-ai/commit/2119e502090bf01f1528f712e071f83cad7afc92))
* pin Vertex AI models per GCP project in setup ([#124](https://github.com/Waxmard/git-ai/issues/124)) ([b52e2ce](https://github.com/Waxmard/git-ai/commit/b52e2cef9228ccfd9cf2fa9df09759ec534c38c5))


### Documentation

* hand-edit AGENTS.md directly instead of generating docs ([#126](https://github.com/Waxmard/git-ai/issues/126)) ([9235000](https://github.com/Waxmard/git-ai/commit/9235000461e6da6efd8c52afdc9f1fba9f364d1a))

## [6.7.2](https://github.com/Waxmard/git-ai/compare/v6.7.1...v6.7.2) (2026-08-04)


### Bug Fixes

* stop blank commit_log tag from implying a branch has no commits ([#120](https://github.com/Waxmard/git-ai/issues/120)) ([e40eae2](https://github.com/Waxmard/git-ai/commit/e40eae24c671309b0cd6af9baeb9858015f203a7))

## [6.7.1](https://github.com/Waxmard/git-ai/compare/v6.7.0...v6.7.1) (2026-08-04)


### Bug Fixes

* preserve earlier PR content when updating from new commits ([#117](https://github.com/Waxmard/git-ai/issues/117)) ([e7e3731](https://github.com/Waxmard/git-ai/commit/e7e3731fe1d0786cc9734d50f8669fdb1af436bf))

## [6.7.0](https://github.com/Waxmard/git-ai/compare/v6.6.1...v6.7.0) (2026-08-04)

> **Note for Python library consumers upgrading through 6.7.0** — this release changed what
> `build_mr_prompt(existing_pr=...)` assumes about `diff` without changing its signature:
> the update prompts began asserting that `diff`/`commit_log` cover the whole branch. If
> you feed an *incremental* diff (the commits since the prior description was written),
> the model was told that partial slice was the branch's current state and rewrote away
> the earlier content `existing_pr` described. 6.7.1 adds an explicit `diff_scope` argument
> (`"since_existing"` — the default — or `"branch"`) and selects a prompt that states the
> declared scope. No action is needed on the default; pass `diff_scope="branch"` if you
> feed a full-branch diff and want stale content pruned. Note that 6.7.1 prevents further
> loss but cannot restore text an earlier run already dropped — regenerate from scratch.


### Features

* reuse PR cache across rebases and force-pushes ([#112](https://github.com/Waxmard/git-ai/issues/112)) ([99be953](https://github.com/Waxmard/git-ai/commit/99be9530e1f2423f89d48bde6c5bb7bf294bc7dd))
* rewrite generated commit and PR text as structured prose ([#114](https://github.com/Waxmard/git-ai/issues/114)) ([07fbc0d](https://github.com/Waxmard/git-ai/commit/07fbc0d8b3c5bd11d729a9740ef4a13cf1c1abd1))

## [6.6.1](https://github.com/Waxmard/git-ai/compare/v6.6.0...v6.6.1) (2026-07-28)


### Bug Fixes

* prevent stray markers and turn limits from corrupting generated text ([#109](https://github.com/Waxmard/git-ai/issues/109)) ([3792254](https://github.com/Waxmard/git-ai/commit/37922548c573cbd780e7ce4957f30a4467057122))

## [6.6.0](https://github.com/Waxmard/git-ai/compare/v6.5.2...v6.6.0) (2026-07-28)


### Features

* setup wizard validates API keys and guards vertex account mismatches ([#106](https://github.com/Waxmard/git-ai/issues/106)) ([7b0a267](https://github.com/Waxmard/git-ai/commit/7b0a2670808d1ec8416b07df184a05d89f733b27))


### Bug Fixes

* classify pinned values correctly in generated PRs ([#104](https://github.com/Waxmard/git-ai/issues/104)) ([ba438f2](https://github.com/Waxmard/git-ai/commit/ba438f2ebcb6893ea37c491dc4de53973ded06e8))
* refresh provider readiness after inline auth setup ([7b0a267](https://github.com/Waxmard/git-ai/commit/7b0a2670808d1ec8416b07df184a05d89f733b27))

## [6.5.2](https://github.com/Waxmard/git-ai/compare/v6.5.1...v6.5.2) (2026-07-01)


### Miscellaneous Chores

* **ci:** bump anthropics/claude-code-action ([f02a550](https://github.com/Waxmard/git-ai/commit/f02a5501e4b4c26c2edbfd953940281a53116e8a))
* **config:** update anthropic sonnet to version 5 ([#97](https://github.com/Waxmard/git-ai/issues/97)) ([41e5b56](https://github.com/Waxmard/git-ai/commit/41e5b5661b62fe995bd2354b7bec9fa315f09744))

## [6.5.1](https://github.com/Waxmard/git-ai/compare/v6.5.0...v6.5.1) (2026-06-29)


### Bug Fixes

* strip whitespace from commit message before empty check ([f407e81](https://github.com/Waxmard/git-ai/commit/f407e818449342a1d48b004cb057d7715a4833d3))

## [6.5.0](https://github.com/Waxmard/git-ai/compare/v6.4.0...v6.5.0) (2026-06-26)


### Features

* install git-ai via pip with full Bash CLI bundled ([#89](https://github.com/Waxmard/git-ai/issues/89)) ([7ec9668](https://github.com/Waxmard/git-ai/commit/7ec96685a4a35082a538f30f43b042986742dadb))
* open editor directly after generating a commit message ([#88](https://github.com/Waxmard/git-ai/issues/88)) ([20f4e51](https://github.com/Waxmard/git-ai/commit/20f4e51a4cd71caaf6f529f29c2d12ce1c91df30))

## [6.4.0](https://github.com/Waxmard/git-ai/compare/v6.3.0...v6.4.0) (2026-06-17)


### Features

* support repo-local commit/PR conventions via `.git-ai-instructions` ([#81](https://github.com/Waxmard/git-ai/issues/81)) ([cc24335](https://github.com/Waxmard/git-ai/commit/cc243357edcb1679f4eea39862b8666181cf0e5c))


### Bug Fixes

* surface lockfile bumps in PR diff stat for dependency-only branches ([#83](https://github.com/Waxmard/git-ai/issues/83)) ([f974da3](https://github.com/Waxmard/git-ai/commit/f974da37b618912fb7f32f591fccc43e5d5b9a5a))


### Miscellaneous Chores

* add MIT license ([128f198](https://github.com/Waxmard/git-ai/commit/128f198253ced68d254929bac56985a98584dfea))

## [6.3.0](https://github.com/Waxmard/git-ai/compare/v6.2.2...v6.3.0) (2026-06-11)


### Features

* add interactive setup wizard with live model discovery and provider auth ([#73](https://github.com/Waxmard/git-ai/issues/73)) ([32d42b6](https://github.com/Waxmard/git-ai/commit/32d42b63c1b9530dbee909bfa1703e6f9cf0b0fd))
* smarter PR base detection and single-commit fast path ([#79](https://github.com/Waxmard/git-ai/issues/79)) ([cc6311f](https://github.com/Waxmard/git-ai/commit/cc6311f3663b20668c7ea932aca6fa4dd784a99c))


### Bug Fixes

* avoid exporting API keys to env and write config atomically ([04370fb](https://github.com/Waxmard/git-ai/commit/04370fbce9d08a07f1fc8bc13b96fc4a0fe773dd))
* harden key-file cleanup and config edge-case handling ([157bbb9](https://github.com/Waxmard/git-ai/commit/157bbb992b2325ffe3eae6619e4d589c039560a7))
* improve commit and PR output to be reader-focused and concise ([e86626d](https://github.com/Waxmard/git-ai/commit/e86626d725a78db47e8e7822893fec409fe4fc91))
* suppress fork warning on detached HEAD in base_warnings ([9a3dd8a](https://github.com/Waxmard/git-ai/commit/9a3dd8afa03301dd147c0714554d522dfbb84372))
* tighten feat/style/branch-context classification rules in commit prompt ([1159a68](https://github.com/Waxmard/git-ai/commit/1159a68b9de13937cf94e31b4b68d912ea1a243f))


### Documentation

* condense setup wizard and discovery sections in agent/user guides ([5a5e9ec](https://github.com/Waxmard/git-ai/commit/5a5e9ecd2b16e9614d18b50879cab1eb34a02095))


### Build System

* add changelog-sections to release-please config ([9bee42f](https://github.com/Waxmard/git-ai/commit/9bee42ff4ee016ada72036297ae1d927dacf3e49))

## [6.2.2](https://github.com/Waxmard/git-ai/compare/v6.2.1...v6.2.2) (2026-06-04)


### Bug Fixes

* add type-selection precedence and role-based classification rules to PR prompts ([f096966](https://github.com/Waxmard/git-ai/commit/f0969664e8b01450971fd680755fa549945b7725))

## [6.2.1](https://github.com/Waxmard/git-ai/compare/v6.2.0...v6.2.1) (2026-06-03)


### Bug Fixes

* sharpen commit prefix rules for restructuring and config-file changes ([#65](https://github.com/Waxmard/git-ai/issues/65)) ([eaaeac8](https://github.com/Waxmard/git-ai/commit/eaaeac88c35c59c30510ce9fca549a7db201fceb))

## [6.2.0](https://github.com/Waxmard/git-ai/compare/v6.1.0...v6.2.0) (2026-06-01)


### Features

* branch-aware commit prefixes and intra-branch churn folding in PR drafts ([#58](https://github.com/Waxmard/git-ai/issues/58)) ([0de98fb](https://github.com/Waxmard/git-ai/commit/0de98fbb957c06563edb6a4c9be80d01c32948c9))
* Vertex multi-profile layered config, docs generation pipeline, and security CI ([#57](https://github.com/Waxmard/git-ai/issues/57)) ([aa4a001](https://github.com/Waxmard/git-ai/commit/aa4a0016f9c68f9d70948c9077735b54698a5594))


### Bug Fixes

* guard path traversal in docs include and catch OSError in pr-repo CLI ([a1861fc](https://github.com/Waxmard/git-ai/commit/a1861fca8eaf8f3c01bc447eb996d54c800b464c))

## [6.1.0](https://github.com/Waxmard/git-ai/compare/v6.0.1...v6.1.0) (2026-05-28)


### Features

* replace interactive PR diff output with markdown summary ([#55](https://github.com/Waxmard/git-ai/issues/55)) ([bb80127](https://github.com/Waxmard/git-ai/commit/bb80127bf6a442c7e7546e054622ab8e6c20df92))

## [6.0.1](https://github.com/Waxmard/git-ai/compare/v6.0.0...v6.0.1) (2026-05-14)


### Bug Fixes

* migrate pre-commit hooks to lefthook and fix strip_fences backtick bug ([#53](https://github.com/Waxmard/git-ai/issues/53)) ([3fd955e](https://github.com/Waxmard/git-ai/commit/3fd955ef014766b8d32349863f630f9b32b3d6b0))

## [6.0.0](https://github.com/Waxmard/git-ai/compare/v5.0.0...v6.0.0) (2026-05-09)


### ⚠ BREAKING CHANGES

* auto-load ignore patterns in diff helpers ([#49](https://github.com/Waxmard/git-ai/issues/49))

### Features

* auto-load ignore patterns in diff helpers ([#49](https://github.com/Waxmard/git-ai/issues/49)) ([df02e64](https://github.com/Waxmard/git-ai/commit/df02e64eef71c3b563a68c2dd9bd71ada8b4c1a8))

## [5.0.0](https://github.com/Waxmard/git-ai/compare/v4.1.4...v5.0.0) (2026-04-29)


### ⚠ BREAKING CHANGES

* diff ignore rules, size guard, and vertex provider split ([#44](https://github.com/Waxmard/git-ai/issues/44))

### Features

* diff ignore rules, size guard, and vertex provider split ([#44](https://github.com/Waxmard/git-ai/issues/44)) ([35dac3b](https://github.com/Waxmard/git-ai/commit/35dac3b7877298addd22dc2d01ef9f29c5854bac))

## [4.1.4](https://github.com/Waxmard/git-ai/compare/v4.1.3...v4.1.4) (2026-04-22)


### Bug Fixes

* update npm publish workflow to Node 24 ([af7dbee](https://github.com/Waxmard/git-ai/commit/af7dbee5a96e3ca94bd1f98995c2dffd02301f55))

## [4.1.3](https://github.com/Waxmard/git-ai/compare/v4.1.2...v4.1.3) (2026-04-22)


### Bug Fixes

* adjust npm publish workflow ([1e29a96](https://github.com/Waxmard/git-ai/commit/1e29a96030d9791ad37477e984e3d58ec71b9435))

## [4.1.2](https://github.com/Waxmard/git-ai/compare/v4.1.1...v4.1.2) (2026-04-22)


### Bug Fixes

* include merge commits in commit logs and update npm publish to Node 22 ([#37](https://github.com/Waxmard/git-ai/issues/37)) ([dce6e9a](https://github.com/Waxmard/git-ai/commit/dce6e9a3038ccaebc1659d8b49b2dbdaa8ccecd7))

## [4.1.1](https://github.com/Waxmard/git-ai/compare/v4.1.0...v4.1.1) (2026-04-22)


### Bug Fixes

* include merge commits in commit logs and update npm publish to Node 22 ([#37](https://github.com/Waxmard/git-ai/issues/37)) ([dce6e9a](https://github.com/Waxmard/git-ai/commit/dce6e9a3038ccaebc1659d8b49b2dbdaa8ccecd7))

## [4.1.0](https://github.com/Waxmard/git-ai/compare/v4.0.0...v4.1.0) (2026-04-22)


### Features

* improve PR draft generation with incremental regeneration support ([#34](https://github.com/Waxmard/git-ai/issues/34)) ([839008a](https://github.com/Waxmard/git-ai/commit/839008a2f31cfbc9ec2d765513ed65b38632fcdb))

## [4.0.0](https://github.com/Waxmard/git-ai/compare/v3.1.1...v4.0.0) (2026-04-21)


### ⚠ BREAKING CHANGES

* introduce user-configurable provider/model selection and enhanced PR rendering ([#32](https://github.com/Waxmard/git-ai/issues/32))

### Features

* introduce user-configurable provider/model selection and enhanced PR rendering ([#32](https://github.com/Waxmard/git-ai/issues/32)) ([3620d3c](https://github.com/Waxmard/git-ai/commit/3620d3c143bbfbe4e2a95613bbbb5fc407695603))

## [3.1.1](https://github.com/Waxmard/git-ai/compare/v3.1.0...v3.1.1) (2026-04-16)


### Bug Fixes

* add README metadata and sync lock version ([cfc4da9](https://github.com/Waxmard/git-ai/commit/cfc4da96f972a1e226b0a72f80423558e7c5dbbc))

## [3.1.0](https://github.com/Waxmard/git-ai/compare/v3.0.0...v3.1.0) (2026-04-16)


### Features

* add Python-backed generators and incremental PR draft caching ([#27](https://github.com/Waxmard/git-ai/issues/27)) ([75887ee](https://github.com/Waxmard/git-ai/commit/75887ee3ccb451680b91d36356217219c0be35f7))

## [3.0.0](https://github.com/Waxmard/git-ai/compare/v2.0.0...v3.0.0) (2026-04-15)


### ⚠ BREAKING CHANGES

* add model tier selection for LLM providers ([#7](https://github.com/Waxmard/git-ai/issues/7))

### Features

* add adaptive provider defaults and persist last provider selection ([#5](https://github.com/Waxmard/git-ai/issues/5)) ([bc6c80b](https://github.com/Waxmard/git-ai/commit/bc6c80bfa1a5290f99b3dc1118800c89ba6c5b8e))
* add git-ai CLI tools for LLM-powered commit and PR title generation ([36a655f](https://github.com/Waxmard/git-ai/commit/36a655f0ed6ae1f6145d9bba580cbe558019d898))
* add model tier selection for LLM providers ([#7](https://github.com/Waxmard/git-ai/issues/7)) ([4f0d4c7](https://github.com/Waxmard/git-ai/commit/4f0d4c7c094cd8559d67374c65596793c4a175b9))
* add release context to generated prompts ([#14](https://github.com/Waxmard/git-ai/issues/14)) ([73fc310](https://github.com/Waxmard/git-ai/commit/73fc310200896ed9861a99ec74ebb3abf2e74e28))
* **auth:** expand provider auth fallbacks and default to gemini ([#12](https://github.com/Waxmard/git-ai/issues/12)) ([69eee1a](https://github.com/Waxmard/git-ai/commit/69eee1a7daba067954a02de55fad6efea52ff88a))
* reuse saved commit messages when the staged diff is unchanged ([#17](https://github.com/Waxmard/git-ai/issues/17)) ([352f2d4](https://github.com/Waxmard/git-ai/commit/352f2d4dddb6fda28515625dd825bcd4f711a895))
* two-pass PR generation with grouped sections and --no-test-plan flag ([#10](https://github.com/Waxmard/git-ai/issues/10)) ([a44cef4](https://github.com/Waxmard/git-ai/commit/a44cef479b27fe6af08ca7b582993081a11dcb8e))
* unify git-ai workflows, cache PR drafts by branch/base, and clarify semver guidance ([#19](https://github.com/Waxmard/git-ai/issues/19)) ([82f68a8](https://github.com/Waxmard/git-ai/commit/82f68a889eb46414fa6fc304c86d20f1d5b507dd))

## [2.0.0](https://github.com/Waxmard/git-ai/compare/git-ai-v1.4.0...git-ai-v2.0.0) (2026-04-15)


### ⚠ BREAKING CHANGES

* add model tier selection for LLM providers ([#7](https://github.com/Waxmard/git-ai/issues/7))

### Features

* add adaptive provider defaults and persist last provider selection ([#5](https://github.com/Waxmard/git-ai/issues/5)) ([bc6c80b](https://github.com/Waxmard/git-ai/commit/bc6c80bfa1a5290f99b3dc1118800c89ba6c5b8e))
* add git-ai CLI tools for LLM-powered commit and PR title generation ([36a655f](https://github.com/Waxmard/git-ai/commit/36a655f0ed6ae1f6145d9bba580cbe558019d898))
* add model tier selection for LLM providers ([#7](https://github.com/Waxmard/git-ai/issues/7)) ([4f0d4c7](https://github.com/Waxmard/git-ai/commit/4f0d4c7c094cd8559d67374c65596793c4a175b9))
* add release context to generated prompts ([#14](https://github.com/Waxmard/git-ai/issues/14)) ([73fc310](https://github.com/Waxmard/git-ai/commit/73fc310200896ed9861a99ec74ebb3abf2e74e28))
* **auth:** expand provider auth fallbacks and default to gemini ([#12](https://github.com/Waxmard/git-ai/issues/12)) ([69eee1a](https://github.com/Waxmard/git-ai/commit/69eee1a7daba067954a02de55fad6efea52ff88a))
* reuse saved commit messages when the staged diff is unchanged ([#17](https://github.com/Waxmard/git-ai/issues/17)) ([352f2d4](https://github.com/Waxmard/git-ai/commit/352f2d4dddb6fda28515625dd825bcd4f711a895))
* two-pass PR generation with grouped sections and --no-test-plan flag ([#10](https://github.com/Waxmard/git-ai/issues/10)) ([a44cef4](https://github.com/Waxmard/git-ai/commit/a44cef479b27fe6af08ca7b582993081a11dcb8e))
* unify git-ai workflows, cache PR drafts by branch/base, and clarify semver guidance ([#19](https://github.com/Waxmard/git-ai/issues/19)) ([82f68a8](https://github.com/Waxmard/git-ai/commit/82f68a889eb46414fa6fc304c86d20f1d5b507dd))

## [1.4.0](https://github.com/Waxmard/git-ai/compare/v1.3.0...v1.4.0) (2026-04-13)


### Features

* reuse saved commit messages when the staged diff is unchanged ([#17](https://github.com/Waxmard/git-ai/issues/17)) ([352f2d4](https://github.com/Waxmard/git-ai/commit/352f2d4dddb6fda28515625dd825bcd4f711a895))

## [1.3.0](https://github.com/Waxmard/git-ai/compare/v1.2.0...v1.3.0) (2026-04-08)


### Features

* add release context to generated prompts ([#14](https://github.com/Waxmard/git-ai/issues/14)) ([73fc310](https://github.com/Waxmard/git-ai/commit/73fc310200896ed9861a99ec74ebb3abf2e74e28))

## [1.2.0](https://github.com/Waxmard/git-ai/compare/v1.1.0...v1.2.0) (2026-04-08)


### Features

* **auth:** expand provider auth fallbacks and default to gemini ([#12](https://github.com/Waxmard/git-ai/issues/12)) ([69eee1a](https://github.com/Waxmard/git-ai/commit/69eee1a7daba067954a02de55fad6efea52ff88a))

## [1.1.0](https://github.com/Waxmard/git-ai/compare/v1.0.0...v1.1.0) (2026-04-07)


### Features

* two-pass PR generation with grouped sections and --no-test-plan flag ([#10](https://github.com/Waxmard/git-ai/issues/10)) ([a44cef4](https://github.com/Waxmard/git-ai/commit/a44cef479b27fe6af08ca7b582993081a11dcb8e))

## [1.0.0](https://github.com/Waxmard/git-ai/compare/v0.1.2...v1.0.0) (2026-04-03)


### ⚠ BREAKING CHANGES

* add model tier selection for LLM providers ([#7](https://github.com/Waxmard/git-ai/issues/7))

### Features

* add model tier selection for LLM providers ([#7](https://github.com/Waxmard/git-ai/issues/7)) ([4f0d4c7](https://github.com/Waxmard/git-ai/commit/4f0d4c7c094cd8559d67374c65596793c4a175b9))

## [0.1.2](https://github.com/Waxmard/git-ai/compare/v0.1.1...v0.1.2) (2026-04-03)


### Features

* add adaptive provider defaults and persist last provider selection ([#5](https://github.com/Waxmard/git-ai/issues/5)) ([bc6c80b](https://github.com/Waxmard/git-ai/commit/bc6c80bfa1a5290f99b3dc1118800c89ba6c5b8e))

## [0.1.1](https://github.com/Waxmard/git-ai/compare/v0.1.0...v0.1.1) (2026-04-01)


### Features

* add git-ai CLI tools for LLM-powered commit and PR title generation ([36a655f](https://github.com/Waxmard/git-ai/commit/36a655f0ed6ae1f6145d9bba580cbe558019d898))
