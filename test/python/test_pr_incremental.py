"""Tests for repo-mode incremental PR generation helpers."""

from __future__ import annotations

import os
import subprocess
import time
import typing
from pathlib import Path

import pytest
from git_ai import (
    DiffScope,
    RepoPrContext,
    build_mr_prompt,
    get_git_dir,
    get_head_sha,
    load_cached_content_id,
    load_cached_pr,
    load_cached_pr_sha,
    load_cached_suggested_branch,
    parse_mr_response,
    prepare_repo_pr_context,
    prune_pr_cache,
    save_cached_pr,
)
from git_ai._git_branch import branch_cache_dir


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def _commit(repo: Path, name: str, content: str, message: str) -> str:
    path = repo / name
    path.write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", name], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", message], cwd=repo, check=True)
    return _git(repo, "rev-parse", "HEAD")


def _make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-b", "main", repo], check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@test.com"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "--allow-empty", "-m", "init"], cwd=repo, check=True
    )
    subprocess.run(["git", "checkout", "-b", "feature/test"], cwd=repo, check=True)
    return repo


def test_prepare_repo_pr_context_uses_incremental_range_from_explicit_sha(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path)
    _commit(repo, "one.txt", "one\n", "feat: add first")
    first_sha = _git(repo, "rev-parse", "HEAD")
    _commit(repo, "two.txt", "two\n", "fix: add second")

    context = prepare_repo_pr_context(
        repo,
        base_branch="main",
        existing_pr="feat: existing title\n\n### Features\n- old",
        previous_head_sha=first_sha,
    )

    assert context.input_base == first_sha
    assert context.existing_pr == "feat: existing title\n\n### Features\n- old"
    assert "fix: add second" in context.commit_log
    assert "feat: add first" not in context.commit_log
    assert "two.txt" in context.diff_stat
    assert "GITAI_COMMIT" in context.commit_log


def test_prepare_repo_pr_context_raises_on_unresolvable_previous_head_sha(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path)
    _commit(repo, "one.txt", "one\n", "feat: add first")

    with pytest.raises(ValueError, match="not found in repo"):
        prepare_repo_pr_context(
            repo,
            base_branch="main",
            previous_head_sha="deadbeef00000000",
        )


def test_prepare_repo_pr_context_short_circuits_when_no_new_commits(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path)
    head_sha = _commit(repo, "one.txt", "one\n", "feat: add first")
    git_dir = get_git_dir(repo)

    save_cached_pr(
        git_dir,
        "feature/test",
        "main",
        "feat: cached title\n\n### Features\n- cached",
        head_sha,
    )

    context = prepare_repo_pr_context(repo, base_branch="main")

    assert context.no_changes is True
    assert context.existing_pr == "feat: cached title\n\n### Features\n- cached"
    assert context.diff == ""
    assert context.commit_log == ""


def test_prepare_repo_pr_context_rejects_fresh_and_previous_sha(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    _commit(repo, "one.txt", "one\n", "feat: add first")

    with pytest.raises(ValueError, match="fresh=True cannot be combined"):
        prepare_repo_pr_context(
            repo,
            base_branch="main",
            previous_head_sha="abc123",
            fresh=True,
        )


def test_caller_flow_caches_and_short_circuits_on_unchanged_head(
    tmp_path: Path,
) -> None:
    """End-to-end repo-mode caller flow: generate → save → reuse without LLM."""
    repo = _make_repo(tmp_path)
    _commit(repo, "one.txt", "one\n", "feat: add first")

    first_ctx = prepare_repo_pr_context(repo, base_branch="main")
    assert first_ctx.no_changes is False
    system, user = build_mr_prompt(
        diff=first_ctx.diff,
        commit_log=first_ctx.commit_log,
        diff_stat=first_ctx.diff_stat,
        release_context=first_ctx.release_context,
        existing_pr=first_ctx.existing_pr,
    )
    assert system and user
    first_text = parse_mr_response("feat: title\n\n### Features\n- first")
    assert first_ctx.current_branch == "feature/test"
    save_cached_pr(
        get_git_dir(repo),
        first_ctx.current_branch,
        "main",
        first_text,
        first_ctx.head_sha,
    )

    second_ctx = prepare_repo_pr_context(repo, base_branch="main")
    assert second_ctx.no_changes is True
    assert second_ctx.existing_pr == first_text

    git_dir = get_git_dir(repo)
    assert load_cached_pr(git_dir, "feature/test", "main") == first_text
    assert load_cached_pr_sha(git_dir, "feature/test", "main") == get_head_sha(repo)


def test_caller_flow_previous_head_sha_overrides_cache(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path)
    _commit(repo, "one.txt", "one\n", "feat: add first")
    first_sha = _git(repo, "rev-parse", "HEAD")
    _commit(repo, "two.txt", "two\n", "fix: add second")

    ctx = prepare_repo_pr_context(
        repo,
        base_branch="main",
        previous_head_sha=first_sha,
        existing_pr="feat: title\n\n### Features\n- first",
    )
    _, user = build_mr_prompt(
        diff=ctx.diff,
        commit_log=ctx.commit_log,
        diff_stat=ctx.diff_stat,
        release_context=ctx.release_context,
        existing_pr=ctx.existing_pr,
    )

    assert "<existing_pr>" in user
    assert "add second" in user
    assert "add first" not in user


def test_prepare_repo_pr_context_raises_on_non_ancestor_previous_head_sha(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path)
    _commit(repo, "one.txt", "one\n", "feat: add first")
    subprocess.run(["git", "checkout", "--orphan", "orphan-tmp"], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "--allow-empty", "-m", "orphan"], cwd=repo, check=True
    )
    orphan_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    subprocess.run(["git", "checkout", "feature/test"], cwd=repo, check=True)

    with pytest.raises(ValueError, match="not an ancestor"):
        prepare_repo_pr_context(repo, base_branch="main", previous_head_sha=orphan_sha)


def test_prepare_repo_pr_context_diff_stat_honors_user_ignore(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path)
    (repo / ".git-ai-ignore").write_text("generated.txt\n", encoding="utf-8")
    _commit(repo, "package-lock.json", "lock_contents\n", "chore: lockfile")
    _commit(repo, "generated.txt", "noise\n", "chore: generated")
    _commit(repo, "app.py", "print('hi')\n", "feat: add app")

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert "package-lock.json" in ctx.diff_stat
    assert "generated.txt" not in ctx.diff_stat


def test_prepare_repo_pr_context_non_ancestor_cached_sha_falls_back(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path)
    _commit(repo, "one.txt", "one\n", "feat: add first")
    subprocess.run(["git", "checkout", "--orphan", "orphan-tmp2"], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "--allow-empty", "-m", "orphan"], cwd=repo, check=True
    )
    orphan_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    subprocess.run(["git", "checkout", "feature/test"], cwd=repo, check=True)

    git_dir = Path(repo) / ".git"
    save_cached_pr(git_dir, "feature/test", "main", "old pr text", orphan_sha)

    ctx = prepare_repo_pr_context(repo, base_branch="main")
    assert ctx.input_base == "main"
    assert ctx.no_changes is False
    assert "feat: add first" in ctx.commit_log


def test_prepare_repo_pr_context_raises_on_missing_base_branch(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path)
    _commit(repo, "one.txt", "one\n", "feat: add first")

    with pytest.raises(RuntimeError, match="base branch 'dev' not found"):
        prepare_repo_pr_context(repo, base_branch="dev")


def test_prepare_repo_pr_context_uses_origin_base_when_local_missing(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path)
    base_sha = _git(repo, "rev-parse", "HEAD")
    _git(repo, "update-ref", "refs/remotes/origin/dev", base_sha)
    _commit(repo, "one.txt", "one\n", "feat: add first")

    ctx = prepare_repo_pr_context(repo, base_branch="dev")
    assert ctx.no_changes is False
    assert "feat: add first" in ctx.commit_log


def test_prepare_repo_pr_context_prefers_origin_over_stale_local_base(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-b", "main", repo], check=True)
    subprocess.run(["git", "config", "user.email", "t@t.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=repo, check=True)
    sha_a = _commit(repo, "a.txt", "a\n", "chore: init")
    sha_b = _commit(repo, "b.txt", "b\n", "feat: upstream work already merged")
    subprocess.run(["git", "checkout", "-b", "feature/x"], cwd=repo, check=True)
    _commit(repo, "c.txt", "c\n", "refactor: branch-only work")
    _git(repo, "update-ref", "refs/remotes/origin/main", sha_b)
    _git(repo, "branch", "-f", "main", sha_a)

    ctx = prepare_repo_pr_context(repo, base_branch="main")
    assert "refactor: branch-only work" in ctx.commit_log
    assert "upstream work already merged" not in ctx.commit_log
    assert "c.txt" in ctx.diff
    assert "b.txt" not in ctx.diff
    assert any("behind 'origin/main'" in w for w in ctx.warnings)


def test_prepare_warns_when_no_origin_base(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    _commit(repo, "one.txt", "one\n", "feat: add first")

    ctx = prepare_repo_pr_context(repo, base_branch="main")
    assert any("no remote-tracking 'origin/main'" in w for w in ctx.warnings)


def test_prepare_warns_when_forked_from_other_branch(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-b", "main", repo], check=True)
    subprocess.run(["git", "config", "user.email", "t@t.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=repo, check=True)
    _commit(repo, "a.txt", "a\n", "chore: init")
    subprocess.run(["git", "checkout", "-b", "feat-x"], cwd=repo, check=True)
    _commit(repo, "x.txt", "x\n", "feat: x work")
    subprocess.run(["git", "checkout", "-b", "feature/test"], cwd=repo, check=True)
    _commit(repo, "y.txt", "y\n", "feat: build on x")

    ctx = prepare_repo_pr_context(repo, base_branch="main")
    assert any(
        "forked from 'feat-x'" in w and "--base feat-x" in w for w in ctx.warnings
    )


def test_prepare_raises_on_no_common_ancestor(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-b", "main", repo], check=True)
    subprocess.run(["git", "config", "user.email", "t@t.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=repo, check=True)
    _commit(repo, "a.txt", "a\n", "chore: init main")
    subprocess.run(["git", "checkout", "--orphan", "unrelated"], cwd=repo, check=True)
    _commit(repo, "u.txt", "u\n", "feat: unrelated root")

    with pytest.raises(RuntimeError, match="no common ancestor"):
        prepare_repo_pr_context(repo, base_branch="main")


def test_prepare_warns_on_detached_head(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    feature_sha = _commit(repo, "one.txt", "one\n", "feat: add first")
    subprocess.run(["git", "checkout", feature_sha], cwd=repo, check=True)

    ctx = prepare_repo_pr_context(repo, base_branch="main")
    assert ctx.current_branch is None
    assert any("detached HEAD" in w for w in ctx.warnings)


def test_prepare_no_warnings_on_clean_tree(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    base_sha = _git(repo, "rev-parse", "HEAD")
    _git(repo, "update-ref", "refs/remotes/origin/main", base_sha)
    _commit(repo, "one.txt", "one\n", "feat: add first")

    ctx = prepare_repo_pr_context(repo, base_branch="main")
    assert ctx.warnings == []


def _rebase_repo(tmp_path: Path) -> Path:
    repo = _make_repo(tmp_path)
    _commit(repo, "f.txt", "a\nb\n", "feat: add f")
    _commit(repo, "f.txt", "a\nb\nc\n", "fix: extend f")
    return repo


def _seed_cache(repo: Path, text: str = "feat: cached title\n\ncached body") -> None:
    ctx = prepare_repo_pr_context(repo, base_branch="main")
    save_cached_pr(
        get_git_dir(repo),
        ctx.current_branch or "feature/test",
        "main",
        text,
        ctx.head_sha,
        ctx.content_id,
    )


def _move_main_and_rebase(repo: Path) -> None:
    subprocess.run(["git", "checkout", "main"], cwd=repo, check=True)
    _commit(repo, "other.txt", "x\n", "chore: main moves")
    subprocess.run(["git", "checkout", "feature/test"], cwd=repo, check=True)
    subprocess.run(["git", "rebase", "main"], cwd=repo, check=True)


def test_prepare_reuses_cache_after_content_preserving_rebase(tmp_path: Path) -> None:
    repo = _rebase_repo(tmp_path)
    _seed_cache(repo)
    _move_main_and_rebase(repo)

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert ctx.no_changes is True
    assert ctx.existing_pr == "feat: cached title\n\ncached body"
    assert any("content is unchanged" in w for w in ctx.warnings)


def test_save_cached_pr_clears_a_stale_content_id(tmp_path: Path) -> None:
    repo = _rebase_repo(tmp_path)
    git_dir = get_git_dir(repo)
    save_cached_pr(git_dir, "feature/test", "main", "first", "sha1", "fingerprint")

    save_cached_pr(git_dir, "feature/test", "main", "second", "sha2", None)

    assert load_cached_content_id(git_dir, "feature/test", "main") is None


def test_save_cached_pr_clears_a_stale_suggested_branch(tmp_path: Path) -> None:
    repo = _rebase_repo(tmp_path)
    git_dir = get_git_dir(repo)
    save_cached_pr(git_dir, "feature/test", "main", "first", "sha1", None, "feat/first")

    save_cached_pr(git_dir, "feature/test", "main", "second", "sha2", None)

    assert load_cached_suggested_branch(git_dir, "feature/test", "main") is None


def test_prepare_advances_cached_sha_after_unchanged_rebase(tmp_path: Path) -> None:
    repo = _rebase_repo(tmp_path)
    _seed_cache(repo)
    _move_main_and_rebase(repo)

    prepare_repo_pr_context(repo, base_branch="main")

    assert load_cached_pr_sha(get_git_dir(repo), "feature/test", "main") == _git(
        repo, "rev-parse", "HEAD"
    )
    again = prepare_repo_pr_context(repo, base_branch="main")
    assert again.no_changes is True
    assert again.warnings == []


def test_prepare_regenerates_when_rebase_carries_new_work(tmp_path: Path) -> None:
    repo = _rebase_repo(tmp_path)
    _seed_cache(repo)
    _move_main_and_rebase(repo)
    _commit(repo, "f.txt", "a\nb\nc\nd\n", "feat: more work")

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert ctx.no_changes is False
    assert ctx.existing_pr == "feat: cached title\n\ncached body"
    assert ctx.input_base == "main"
    assert "feat: add f" in ctx.commit_log
    assert any("history was rewritten" in w for w in ctx.warnings)


def test_prepare_regenerates_after_reword_only_rewrite(tmp_path: Path) -> None:
    repo = _rebase_repo(tmp_path)
    _seed_cache(repo)
    subprocess.run(
        ["git", "commit", "--amend", "-m", "fix: extend f, reworded"],
        cwd=repo,
        check=True,
    )

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert ctx.no_changes is False
    assert any("history was rewritten" in w for w in ctx.warnings)


def test_prepare_previous_head_sha_error_names_rebase(tmp_path: Path) -> None:
    repo = _rebase_repo(tmp_path)
    stale_sha = _git(repo, "rev-parse", "HEAD")
    subprocess.run(
        ["git", "commit", "--amend", "-m", "fix: extend f, reworded"],
        cwd=repo,
        check=True,
    )

    with pytest.raises(ValueError, match="rebase or amend"):
        prepare_repo_pr_context(repo, base_branch="main", previous_head_sha=stale_sha)


def test_save_cached_pr_round_trips_content_id(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    git_dir = get_git_dir(repo)

    save_cached_pr(git_dir, "feature/test", "main", "text", "abc123", "fingerprint")
    save_cached_pr(git_dir, "feature/test", "develop", "other", "def456", "other-fp")

    assert load_cached_pr(git_dir, "feature/test", "main") == "text"
    assert load_cached_content_id(git_dir, "feature/test", "main") == "fingerprint"


def test_prune_pr_cache_drops_entries_for_deleted_branches(tmp_path: Path) -> None:
    repo = _rebase_repo(tmp_path)
    git_dir = get_git_dir(repo)
    save_cached_pr(git_dir, "feature/test", "main", "live text", "sha1")
    save_cached_pr(git_dir, "feature/gone", "main", "dead text", "sha2")

    prune_pr_cache(git_dir)

    assert load_cached_pr(git_dir, "feature/test", "main") == "live text"
    assert load_cached_pr(git_dir, "feature/gone", "main") is None


def test_prune_pr_cache_keeps_branch_with_a_same_named_tag(tmp_path: Path) -> None:
    repo = _rebase_repo(tmp_path)
    git_dir = get_git_dir(repo)
    _git(repo, "branch", "release")
    _git(repo, "tag", "release")
    save_cached_pr(git_dir, "release", "main", "live text", "sha1")

    prune_pr_cache(git_dir)

    assert load_cached_pr(git_dir, "release", "main") == "live text"


def test_prune_pr_cache_ages_out_entries_without_a_branch_name(
    tmp_path: Path,
) -> None:
    repo = _rebase_repo(tmp_path)
    git_dir = get_git_dir(repo)
    save_cached_pr(git_dir, "feature/test", "main", "legacy text", "sha1")
    legacy_dir = branch_cache_dir(git_dir, "feature/test", "main")
    (legacy_dir / "branch-name").unlink()

    prune_pr_cache(git_dir)
    assert load_cached_pr(git_dir, "feature/test", "main") == "legacy text"

    aged = time.time() - 91 * 86400
    os.utime(legacy_dir, (aged, aged))
    prune_pr_cache(git_dir)

    assert load_cached_pr(git_dir, "feature/test", "main") is None


def test_prepare_skips_fingerprint_on_unchanged_head(tmp_path: Path) -> None:
    repo = _rebase_repo(tmp_path)
    _seed_cache(repo)

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert ctx.no_changes is True
    assert ctx.content_id is None


def test_prepare_stamps_fingerprint_when_regenerating(tmp_path: Path) -> None:
    repo = _rebase_repo(tmp_path)

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert ctx.no_changes is False
    assert ctx.content_id is not None


def test_repo_pr_context_annotations_resolve_at_runtime() -> None:
    """RepoPrContext is public, so a serialization layer may reflect over it."""
    assert typing.get_type_hints(RepoPrContext)["diff_scope"] == DiffScope


def test_prepare_declares_incremental_scope_on_the_cached_ancestor_path(
    tmp_path: Path,
) -> None:
    repo = _rebase_repo(tmp_path)
    _seed_cache(repo)
    _commit(repo, "later.txt", "later\n", "feat: add later work")

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert ctx.input_base != "main"
    assert ctx.diff_scope == "since_existing"
    assert "feat: add later work" in ctx.commit_log
    assert "f.txt" not in ctx.diff


def test_prepare_declares_branch_scope_when_diffing_against_the_base(
    tmp_path: Path,
) -> None:
    repo = _rebase_repo(tmp_path)

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert ctx.input_base == "main"
    assert ctx.diff_scope == "branch"


def test_prepare_declares_branch_scope_after_a_rewrite_carrying_new_work(
    tmp_path: Path,
) -> None:
    repo = _rebase_repo(tmp_path)
    _seed_cache(repo)
    _move_main_and_rebase(repo)
    _commit(repo, "f.txt", "a\nb\nc\nd\n", "feat: more work")

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert ctx.diff_scope == "branch"


def test_prepare_declares_incremental_scope_from_an_explicit_previous_sha(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path)
    _commit(repo, "one.txt", "one\n", "feat: add first")
    first_sha = _git(repo, "rev-parse", "HEAD")
    _commit(repo, "two.txt", "two\n", "feat: add second")

    ctx = prepare_repo_pr_context(
        repo,
        base_branch="main",
        existing_pr="feat: old title\n\nold body",
        previous_head_sha=first_sha,
    )

    assert ctx.diff_scope == "since_existing"


def test_suggested_branch_persists_across_exact_and_rebase_cache_hits(
    tmp_path: Path,
) -> None:
    repo = _rebase_repo(tmp_path)
    git_dir = get_git_dir(repo)
    head_sha = get_head_sha(repo)
    ctx_initial = prepare_repo_pr_context(repo, base_branch="main")
    save_cached_pr(
        git_dir,
        "feature/test",
        "main",
        "feat: long title that would otherwise be derived\n\nbody",
        head_sha,
        ctx_initial.content_id,
        "feat/short-name",
    )
    assert (
        load_cached_suggested_branch(git_dir, "feature/test", "main")
        == "feat/short-name"
    )

    ctx_exact = prepare_repo_pr_context(repo, base_branch="main")
    assert ctx_exact.no_changes is True
    assert ctx_exact.suggested_branch == "feat/short-name"

    _move_main_and_rebase(repo)
    ctx_rebased = prepare_repo_pr_context(repo, base_branch="main")
    assert ctx_rebased.no_changes is True
    assert ctx_rebased.suggested_branch == "feat/short-name"
    assert (
        load_cached_suggested_branch(git_dir, "feature/test", "main")
        == "feat/short-name"
    )


def test_prepare_carries_cache_across_branch_rename(tmp_path: Path) -> None:
    repo = _rebase_repo(tmp_path)
    git_dir = get_git_dir(repo)
    save_cached_pr(
        git_dir,
        "feature/test",
        "main",
        "feat: title\n\nbody",
        get_head_sha(repo),
        None,
        "feat/short-name",
    )
    _git(repo, "branch", "-m", "feat/short-name")

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert ctx.no_changes is True
    assert ctx.existing_pr == "feat: title\n\nbody"
    assert ctx.suggested_branch == "feat/short-name"
    assert load_cached_pr(git_dir, "feature/test", "main") is None


def test_prepare_does_not_adopt_cache_of_a_branch_that_still_exists(
    tmp_path: Path,
) -> None:
    repo = _rebase_repo(tmp_path)
    git_dir = get_git_dir(repo)
    save_cached_pr(
        git_dir, "feature/test", "main", "feat: title\n\nbody", get_head_sha(repo)
    )
    _git(repo, "checkout", "-q", "-b", "other")

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert ctx.no_changes is False
    assert ctx.existing_pr is None
    assert load_cached_pr(git_dir, "feature/test", "main") == "feat: title\n\nbody"


def test_prepare_leaves_ambiguous_renamed_caches_alone(tmp_path: Path) -> None:
    repo = _rebase_repo(tmp_path)
    git_dir = get_git_dir(repo)
    head = get_head_sha(repo)
    save_cached_pr(git_dir, "gone-a", "main", "feat: a\n\nbody", head)
    save_cached_pr(git_dir, "gone-b", "main", "feat: b\n\nbody", head)

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert ctx.existing_pr is None


def test_prepare_does_not_adopt_cache_saved_against_another_base(
    tmp_path: Path,
) -> None:
    repo = _rebase_repo(tmp_path)
    git_dir = get_git_dir(repo)
    save_cached_pr(git_dir, "gone", "develop", "feat: a\n\nbody", get_head_sha(repo))

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert ctx.existing_pr is None


def test_pre_upgrade_cache_without_suggested_branch_derives_from_title(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path)
    _commit(repo, "one.txt", "one\n", "feat: add first")
    git_dir = get_git_dir(repo)
    head_sha = get_head_sha(repo)
    save_cached_pr(
        git_dir,
        "feature/test",
        "main",
        "feat: show EV spread picks with changes versus your spread\n\nbody",
        head_sha,
    )
    assert load_cached_suggested_branch(git_dir, "feature/test", "main") is None

    ctx = prepare_repo_pr_context(repo, base_branch="main")
    assert ctx.no_changes is True
    assert ctx.suggested_branch == "feat/show-ev-spread-picks-with"


def test_prepare_drops_cache_when_reused_branch_was_merged_into_base(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path)
    _git(repo, "checkout", "-b", "sync")
    _commit(repo, "f.txt", "old\n", "feat: old sync")
    _seed_cache(repo, "feat: old sync\n\nold body")
    git_dir = get_git_dir(repo)
    cache_dir = branch_cache_dir(git_dir, "sync", "main")
    assert cache_dir.exists()

    _git(repo, "checkout", "main")
    _git(repo, "merge", "--no-ff", "sync", "-m", "merge sync")
    _git(repo, "branch", "-d", "sync")
    _git(repo, "checkout", "-b", "sync")
    _commit(repo, "f.txt", "new\n", "feat: new sync")

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert ctx.existing_pr is None
    assert ctx.input_base == "main"
    assert ctx.no_changes is False
    assert ctx.suggested_branch is None
    assert any("earlier branch" in w for w in ctx.warnings)
    assert not cache_dir.exists()


def test_prepare_drops_cache_when_reused_branch_was_squash_merged_same_file(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path)
    _git(repo, "checkout", "-b", "sync")
    _commit(repo, "f.txt", "old\n", "feat: old sync")
    _seed_cache(repo, "feat: old sync\n\nold body")

    _git(repo, "checkout", "main")
    _git(repo, "merge", "--squash", "sync")
    _git(repo, "commit", "-m", "feat: old sync (squash)")
    _git(repo, "branch", "-D", "sync")
    _git(repo, "checkout", "-b", "sync")
    _commit(repo, "f.txt", "new\n", "feat: new sync")

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert ctx.existing_pr is None
    assert ctx.input_base == "main"
    assert ctx.no_changes is False
    assert any("earlier branch" in w for w in ctx.warnings)


def test_prepare_drops_cache_when_reused_branch_is_disjoint_after_follow_up_and_squash(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path)
    _git(repo, "checkout", "-b", "sync")
    _commit(repo, "f.txt", "v1\n", "feat: sync v1")
    _seed_cache(repo, "feat: sync v1\n\nold body")
    _commit(repo, "f.txt", "v2\n", "fix: sync follow-up")

    _git(repo, "checkout", "main")
    _git(repo, "merge", "--squash", "sync")
    _git(repo, "commit", "-m", "feat: sync squashed")
    _git(repo, "branch", "-D", "sync")
    _git(repo, "checkout", "-b", "sync")
    _commit(repo, "doc-budgets.md", "budget\n", "docs: add doc budgets")

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert ctx.existing_pr is None
    assert ctx.input_base == "main"
    assert "docs: add doc budgets" in ctx.commit_log
    assert "feat: sync v1" not in ctx.commit_log
    assert any("earlier branch" in w for w in ctx.warnings)


def test_prepare_drops_cache_when_unmerged_branch_reused_unrelated(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path)
    _git(repo, "checkout", "-b", "sync")
    _commit(repo, "a.txt", "a\n", "feat: old a")
    _seed_cache(repo, "feat: old a\n\nold body")

    _git(repo, "checkout", "main")
    _git(repo, "branch", "-D", "sync")
    _git(repo, "checkout", "-b", "sync")
    _commit(repo, "b.txt", "b\n", "feat: new b")

    ctx = prepare_repo_pr_context(repo, base_branch="main")

    assert ctx.existing_pr is None
    assert ctx.input_base == "main"
