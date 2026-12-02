"""Shared incremental PR-generation helpers for repo-mode callers."""

from __future__ import annotations

import shutil
import subprocess
import time
from dataclasses import dataclass, field, replace
from pathlib import Path

from ._branch_name import derive_branch_name
from ._git import (
    _git_try,
    check_git_repo,
    get_commit_log,
    get_current_branch,
    get_diff_context,
    get_git_dir,
    get_head_sha,
    get_mr_release_context,
    git_is_ancestor,
    git_merge_base,
    git_ref_exists,
)
from ._git_branch import (
    _best_base_ref,
    base_warnings,
    branch_cache_dir,
    branch_content_id,
    get_branch_churn_subjects,
)
from ._pr_prompt_build import DiffScope

_LEGACY_CACHE_MAX_AGE_DAYS = 90


@dataclass
class RepoPrContext:
    base_branch: str
    current_branch: str | None
    head_sha: str
    input_base: str
    existing_pr: str | None
    commit_log: str
    diff: str
    diff_stat: str
    release_context: str
    no_changes: bool = False
    churn_subjects: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    content_id: str | None = None
    diff_scope: DiffScope = "since_existing"
    suggested_branch: str | None = None


def _read_cache(
    git_dir: str | Path, branch_name: str, base_branch: str, name: str
) -> str | None:
    path = branch_cache_dir(git_dir, branch_name, base_branch) / name
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8")


def load_cached_pr(
    git_dir: str | Path, branch_name: str, base_branch: str
) -> str | None:
    text = _read_cache(git_dir, branch_name, base_branch, "last-output")
    return None if text is None else text.rstrip("\n")


def load_cached_pr_sha(
    git_dir: str | Path, branch_name: str, base_branch: str
) -> str | None:
    text = _read_cache(git_dir, branch_name, base_branch, "last-head-sha")
    return (text or "").strip() or None


def load_cached_content_id(
    git_dir: str | Path, branch_name: str, base_branch: str
) -> str | None:
    text = _read_cache(git_dir, branch_name, base_branch, "last-content-id")
    return (text or "").strip() or None


def load_cached_suggested_branch(
    git_dir: str | Path, branch_name: str, base_branch: str
) -> str | None:
    text = _read_cache(git_dir, branch_name, base_branch, "suggested-branch")
    return (text or "").strip() or None


def save_cached_pr(
    git_dir: str | Path,
    branch_name: str,
    base_branch: str,
    output: str,
    head_sha: str | None = None,
    content_id: str | None = None,
    suggested_branch: str | None = None,
) -> None:
    """Write ``output`` and its provenance to the branch's cache entry.

    A ``content_id`` of None means the fingerprint was unavailable for this
    output (branch over the commit cap, git failure) — the previous one is
    deleted rather than kept, since a stale id paired with newer text is what
    would let a later rewrite back onto that content reuse the wrong PR.
    """
    cache_dir = branch_cache_dir(git_dir, branch_name, base_branch)
    cache_dir.mkdir(parents=True, exist_ok=True)
    (cache_dir / "last-output").write_text(f"{output}\n", encoding="utf-8")
    (cache_dir / "branch-name").write_text(f"{branch_name}\n", encoding="utf-8")
    if head_sha:
        (cache_dir / "last-head-sha").write_text(f"{head_sha}\n", encoding="utf-8")
    content_id_path = cache_dir / "last-content-id"
    if content_id:
        content_id_path.write_text(f"{content_id}\n", encoding="utf-8")
    else:
        content_id_path.unlink(missing_ok=True)
    suggested_branch_path = cache_dir / "suggested-branch"
    if suggested_branch:
        suggested_branch_path.write_text(f"{suggested_branch}\n", encoding="utf-8")
    else:
        suggested_branch_path.unlink(missing_ok=True)


def _adopt_renamed_cache(
    repo_path: Path,
    git_dir: str,
    current_branch: str | None,
    base_branch: str,
    head_sha: str,
) -> None:
    """Move a renamed branch's cache entry under its new name. Best-effort.

    An entry is adopted only when the branch it records is gone, it was saved
    against the same base, and its saved HEAD is the current HEAD. Two or more
    such entries are ambiguous and left alone.
    """
    root = Path(git_dir) / "pr-cache"
    if not current_branch or not root.is_dir():
        return
    target = branch_cache_dir(git_dir, current_branch, base_branch)
    if target.exists():
        return
    matches: list[Path] = []
    try:
        for entry in root.iterdir():
            name_file = entry / "branch-name"
            sha_file = entry / "last-head-sha"
            if not (name_file.is_file() and sha_file.is_file()):
                continue
            old = name_file.read_text(encoding="utf-8").strip()
            if (
                old
                and entry.name == branch_cache_dir(git_dir, old, base_branch).name
                and sha_file.read_text(encoding="utf-8").strip() == head_sha
                and not git_ref_exists(repo_path, f"refs/heads/{old}")
            ):
                matches.append(entry)
        if len(matches) == 1:
            matches[0].rename(target)
            (target / "branch-name").write_text(f"{current_branch}\n", encoding="utf-8")
    except OSError:
        return


def prune_pr_cache(git_dir: str | Path) -> None:
    """Drop cache entries for branches that no longer exist. Best-effort.

    Skips entirely when the branch list can't be read — deleting on an unknown
    ref set would wipe live entries. Cached PR text is regenerable, so a wrong
    keep costs nothing and a wrong delete costs one LLM call. Writers don't call
    this: ``save_cached_pr`` is free to cache a branch that has no local ref.
    """
    root = Path(git_dir) / "pr-cache"
    if not root.is_dir():
        return
    result = subprocess.run(
        [
            "git",
            "--git-dir",
            str(git_dir),
            "for-each-ref",
            "--format=%(refname)",
            "refs/heads",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return
    live = {
        line.strip().removeprefix("refs/heads/")
        for line in result.stdout.splitlines()
        if line.strip().startswith("refs/heads/")
    }
    cutoff = time.time() - _LEGACY_CACHE_MAX_AGE_DAYS * 86400
    try:
        entries = list(root.iterdir())
    except OSError:
        return
    for entry in entries:
        if not entry.is_dir():
            continue
        name_file = entry / "branch-name"
        try:
            if name_file.is_file():
                stale = name_file.read_text(encoding="utf-8").strip() not in live
            else:
                stale = entry.stat().st_mtime < cutoff
        except OSError:
            continue
        if stale:
            shutil.rmtree(entry, ignore_errors=True)


def _rewritten_cache_check(
    repo_path: Path,
    git_dir: str,
    *,
    base_ref: str | None,
    base_branch: str,
    current_branch: str | None,
    effective_existing: str | None,
) -> tuple[str | None, str, bool]:
    """Return (content_id, warning, whether the rewrite preserved the content)."""
    content_id = branch_content_id(repo_path, base_ref) if base_ref else None
    unchanged = bool(
        content_id
        and effective_existing
        and current_branch
        and content_id == load_cached_content_id(git_dir, current_branch, base_branch)
    )
    warning = (
        "branch was rewritten (rebase/amend) but its content is unchanged — "
        "reusing cached output."
        if unchanged
        else "branch history was rewritten (rebase/amend) since the last run; "
        "regenerating from the full branch diff."
    )
    return content_id, warning, unchanged


def _is_stale_branch_cache(repo_path: Path, base_ref: str, cached_sha: str) -> bool:
    """Return True when ``cached_sha`` belongs to an earlier branch of the same name.

    Stale means the cached commit is already in the base, shares no history
    with it, merges into it without changing its tree (squash or rebase merge),
    or shares no changed file and no commit subject with the current branch.
    A cached commit outside the base that HEAD still contains, or any other
    git failure, counts as not stale: a wrong keep refines an old draft, a
    wrong drop costs one LLM call. A failed merge-base counts as stale.
    """
    if git_is_ancestor(repo_path, cached_sha, base_ref):
        return True
    if git_is_ancestor(repo_path, cached_sha, "HEAD"):
        return False
    cached_base = git_merge_base(repo_path, base_ref, cached_sha)
    if cached_base is None:
        return True
    old_files_out = _git_try(
        repo_path, "diff", "--name-only", f"{cached_base}..{cached_sha}"
    )
    if old_files_out is None:
        return False
    old_files = {line for line in old_files_out.splitlines() if line}
    if old_files:
        merged_tree = _git_try(
            repo_path,
            "merge-tree",
            "--write-tree",
            f"--merge-base={cached_base}",
            base_ref,
            cached_sha,
        )
        base_tree = _git_try(repo_path, "rev-parse", f"{base_ref}^{{tree}}")
        if (
            merged_tree
            and base_tree
            and merged_tree.splitlines()[0].strip() == base_tree.strip()
        ):
            return True
    new_files_out = _git_try(repo_path, "diff", "--name-only", f"{base_ref}...HEAD")
    old_subjects_out = _git_try(
        repo_path, "log", "--format=%s", f"{cached_base}..{cached_sha}"
    )
    new_subjects_out = _git_try(repo_path, "log", "--format=%s", f"{base_ref}..HEAD")
    if new_files_out is None or old_subjects_out is None or new_subjects_out is None:
        return False
    new_files = {line for line in new_files_out.splitlines() if line}
    old_subjects = {line for line in old_subjects_out.splitlines() if line}
    new_subjects = {line for line in new_subjects_out.splitlines() if line}
    return bool(
        (old_files or old_subjects)
        and not (old_files & new_files)
        and not (old_subjects & new_subjects)
    )


def _resolve_cache_state(
    repo_path: Path,
    git_dir: str,
    *,
    base_branch: str,
    base_ref: str | None,
    current_branch: str | None,
    existing_pr: str | None,
    previous_head_sha: str | None,
    fresh: bool,
) -> tuple[str | None, str, bool, bool]:
    """Return the PR text to refine, the diff base, and two flags.

    The flags are whether HEAD was rewritten and whether a stale cache was
    dropped. A cached SHA that is no longer an ancestor of HEAD means a rebase,
    amend or reset replaced the branch: the incremental base is gone, so the
    caller falls back to the base branch. A cache left by an earlier branch of
    the same name (see ``_is_stale_branch_cache``) is deleted from disk and
    ignored.
    """
    cached_pr: str | None = None
    cached_sha: str | None = None
    if not fresh and current_branch:
        cached_pr = load_cached_pr(git_dir, current_branch, base_branch)
        cached_sha = load_cached_pr_sha(git_dir, current_branch, base_branch)
    effective_existing = existing_pr if existing_pr is not None else cached_pr

    if previous_head_sha:
        if not git_ref_exists(repo_path, previous_head_sha):
            raise ValueError(
                f"previous_head_sha {previous_head_sha!r} not found in repo"
            )
        if not git_is_ancestor(repo_path, previous_head_sha, "HEAD"):
            raise ValueError(
                f"previous_head_sha {previous_head_sha!r} is not an ancestor of HEAD "
                f"— a rebase or amend since then rewrote it. Re-run without "
                f"previous_head_sha to describe the whole branch, or with fresh=True "
                f"to also drop the cached wording."
            )
        return effective_existing, previous_head_sha, False, False
    if (
        not fresh
        and current_branch
        and cached_sha
        and base_ref
        and git_ref_exists(repo_path, cached_sha)
        and _is_stale_branch_cache(repo_path, base_ref, cached_sha)
    ):
        shutil.rmtree(
            branch_cache_dir(git_dir, current_branch, base_branch),
            ignore_errors=True,
        )
        return existing_pr, base_branch, False, True
    if cached_sha:
        if git_ref_exists(repo_path, cached_sha) and git_is_ancestor(
            repo_path, cached_sha, "HEAD"
        ):
            return effective_existing, cached_sha, False, False
        return effective_existing, base_branch, True, False
    return effective_existing, base_branch, False, False


def prepare_repo_pr_context(
    repo_path: str | Path = ".",
    *,
    base_branch: str,
    existing_pr: str | None = None,
    previous_head_sha: str | None = None,
    fresh: bool = False,
) -> RepoPrContext:
    if fresh and previous_head_sha:
        raise ValueError("fresh=True cannot be combined with previous_head_sha")

    repo_path = Path(repo_path)
    check_git_repo(repo_path)

    current_branch = get_current_branch(repo_path)
    git_dir = get_git_dir(repo_path)
    head_sha = get_head_sha(repo_path)
    _adopt_renamed_cache(repo_path, git_dir, current_branch, base_branch, head_sha)
    prune_pr_cache(git_dir)

    base_ref = _best_base_ref(repo_path, base_branch)
    effective_existing, input_base, history_rewritten, stale_cache_dropped = (
        _resolve_cache_state(
            repo_path,
            git_dir,
            base_branch=base_branch,
            base_ref=base_ref,
            current_branch=current_branch,
            existing_pr=existing_pr,
            previous_head_sha=previous_head_sha,
            fresh=fresh,
        )
    )
    diff_scope: DiffScope = "branch" if input_base == base_branch else "since_existing"
    if input_base == base_branch:
        if base_ref is None:
            raise RuntimeError(
                f"base branch {base_branch!r} not found in this repository "
                f"(looked for {base_branch!r} and 'origin/{base_branch}')."
            )
        diff_ref = base_ref
        if git_merge_base(repo_path, diff_ref, "HEAD") is None:
            raise RuntimeError(
                f"{base_branch!r} and HEAD share no common ancestor, so they "
                f"cannot be compared. Is the base branch correct? It may have "
                f"been force-pushed or replaced with unrelated history."
            )
    else:
        diff_ref = input_base

    content_id: str | None = None
    warnings: list[str] = (
        [
            f"cached PR draft for '{current_branch}' belongs to an earlier branch; "
            "generating fresh."
        ]
        if stale_cache_dropped and current_branch
        else []
    )
    context = RepoPrContext(
        base_branch=base_branch,
        current_branch=current_branch,
        head_sha=head_sha,
        input_base=input_base,
        existing_pr=effective_existing,
        commit_log="",
        diff="",
        diff_stat="",
        release_context=get_mr_release_context(repo_path),
        diff_scope=diff_scope,
        no_changes=True,
        warnings=warnings,
    )

    def _cached_branch() -> str | None:
        cached = (
            load_cached_suggested_branch(git_dir, current_branch, base_branch)
            if current_branch
            else None
        )
        if cached:
            return cached
        if effective_existing:
            return derive_branch_name(effective_existing) or None
        return None

    if history_rewritten:
        content_id, warning, rewritten_unchanged = _rewritten_cache_check(
            repo_path,
            git_dir,
            base_ref=base_ref,
            base_branch=base_branch,
            current_branch=current_branch,
            effective_existing=effective_existing,
        )
        warnings.append(warning)
        if rewritten_unchanged:
            suggested_branch = _cached_branch()
            if current_branch and effective_existing:
                save_cached_pr(
                    git_dir,
                    current_branch,
                    base_branch,
                    effective_existing,
                    head_sha,
                    content_id,
                    suggested_branch,
                )
            return replace(
                context, content_id=content_id, suggested_branch=suggested_branch
            )

    commit_log = get_commit_log(repo_path, diff_ref)
    if input_base != base_branch and effective_existing and not commit_log.strip():
        return replace(
            context, content_id=content_id, suggested_branch=_cached_branch()
        )

    if input_base == base_branch and not commit_log.strip():
        raise RuntimeError(f"No commits ahead of {base_branch}")

    if input_base != base_branch and not commit_log.strip():
        raise RuntimeError(
            f"No commits since {input_base[:12]} and no existing_pr to refine"
        )

    three_dot = input_base == base_branch
    diff, diff_stat = get_diff_context(repo_path, diff_ref, three_dot=three_dot)
    churn_base = base_ref if base_ref is not None else diff_ref
    churn_subjects = get_branch_churn_subjects(
        repo_path, churn_base, classify_base=diff_ref
    )
    if content_id is None and base_ref:
        content_id = branch_content_id(repo_path, base_ref)
    if current_branch is None:
        warnings.append("detached HEAD: PR caching is disabled for this run.")
    if three_dot:
        warnings.extend(base_warnings(repo_path, base_branch, current_branch))
    return replace(
        context,
        commit_log=commit_log,
        diff=diff,
        diff_stat=diff_stat,
        content_id=content_id,
        churn_subjects=churn_subjects,
        no_changes=False,
        suggested_branch=_cached_branch(),
    )
