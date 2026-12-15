#!/usr/bin/env bats
load '../helpers/common'

setup() {
  load_bats_libs
  export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
  export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
  source "${REPO_ROOT}/lib/ai-common.sh"
  source "${REPO_ROOT}/bin/git-ai"
  WORK="$(mktemp -d)"
  cd "$WORK"
  {
    git init -q --bare -b main origin.git
    git clone -q origin.git seed
    git -C seed commit -q --allow-empty -m init
    git -C seed push -q origin HEAD:main
    for r in a-local c-gone-merged d-gone-unmerged e-ahead f-merged h-empty; do git clone -q origin.git "$r"; done
    git -C a-local checkout -q -b feat-local
    echo a >a-local/a
    git -C a-local add a
    git -C a-local commit -q -m a
    for r in c-gone-merged d-gone-unmerged e-ahead f-merged; do
      git -C "$r" checkout -q -b "br-$r"
      echo "$r" >"$r/$r.txt"
      git -C "$r" add .
      git -C "$r" commit -q -m "one $r"
      echo more >>"$r/$r.txt"
      git -C "$r" commit -q -am "two $r"
      git -C "$r" push -q -u origin "br-$r"
    done
    git -C h-empty checkout -q -b feat-empty
    git -C seed fetch -q
    for r in c-gone-merged f-merged; do
      git -C seed merge -q --squash "origin/br-$r"
      git -C seed commit -q -m "squash $r"
    done
    git -C seed push -q origin HEAD:main
    git -C seed push -q origin --delete br-c-gone-merged br-d-gone-unmerged
    rm -rf seed
  } >/dev/null 2>&1
}

teardown() {
  cd /tmp
  rm -rf "$WORK"
}

pull_all() { cmd_pull_all | sed $'s/\x1b\\[[0-9;]*m//g'; }

@test "pull-all: tells local-only, deleted, and merged branches apart" {
  run pull_all <<<$'y\nn\nn\ny'
  assert_success
  assert_line "a-local (feat-local) — local only, not pulled"
  assert_line "c-gone-merged (br-c-gone-merged) — remote branch deleted"
  assert_line "c-gone-merged (br-c-gone-merged -> main) merged, switching — +2 commits"
  assert_line "    deleted local branch br-c-gone-merged"
  assert_line "d-gone-unmerged (br-d-gone-unmerged) — remote branch deleted"
  assert_line "e-ahead (br-e-ahead) — up to date"
  assert_line "f-merged (br-f-merged -> main) merged, switching — +2 commits"
  assert_line "h-empty (feat-empty -> main) — +2 commits"
  refute_output --partial "Failed"
  [ "$(git -C a-local branch --show-current)" = feat-local ]
  [ "$(git -C d-gone-unmerged branch --show-current)" = br-d-gone-unmerged ]
  [ "$(git -C e-ahead branch --show-current)" = br-e-ahead ]
  [ "$(git -C c-gone-merged branch --format='%(refname:short)')" = main ]
  git -C f-merged show-ref --verify --quiet refs/heads/br-f-merged
}

@test "pull-all: no input still auto-switches merged branches but deletes and asks nothing" {
  run pull_all </dev/null
  assert_success
  [ "$(git -C c-gone-merged branch --show-current)" = main ]
  [ "$(git -C f-merged branch --show-current)" = main ]
  git -C c-gone-merged show-ref --verify --quiet refs/heads/br-c-gone-merged
  [ "$(git -C d-gone-unmerged branch --show-current)" = br-d-gone-unmerged ]
  [ "$(git -C h-empty branch --show-current)" = feat-empty ]
}

@test "pull-all: git-ai.pullIgnore skips a repo" {
  git -C e-ahead config git-ai.pullIgnore true
  run pull_all </dev/null
  refute_output --partial "e-ahead"
}

@test "pull-all: skips dirty repos and lists them" {
  echo x >e-ahead/untracked
  run pull_all </dev/null
  assert_line "e-ahead (br-e-ahead) — dirty, skipped"
  assert_line "    e-ahead (br-e-ahead)"
}

@test "pull-all: git-ai.pullCmd replaces the fast-forward" {
  git -C e-ahead config git-ai.pullCmd 'touch ran'
  run pull_all </dev/null
  assert_line "e-ahead (br-e-ahead) — up to date"
  [ -f e-ahead/ran ]
}

@test "pull-all: a branch with no upstream is local, whatever the remote is called" {
  git clone -q -o up origin.git g-up
  git -C g-up checkout -q -b wip
  git init -q -b main k-main
  git -C k-main commit -q --allow-empty -m k
  git -C k-main remote add origin ../origin.git
  run pull_all </dev/null
  assert_line "g-up (wip) — local only, not pulled"
  assert_line "k-main (main) — local only, not pulled"
  refute_output --partial "Failed"
}

@test "pull-all: rejects a non-numeric depth" {
  run cmd_pull_all abc
  assert_failure
  assert_output --partial "usage: git-ai pull-all [depth]"
}
