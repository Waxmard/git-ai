#!/usr/bin/env python3
from __future__ import annotations

import ast
import io
import re
import subprocess
import sys
import tokenize
from pathlib import Path

KEEP_PREFIXES = ("SPDX-License-Identifier:", "ponytail:")
URL_RE = re.compile(r"https?://\S+")
SUPPRESSION_RE = re.compile(r"#\s*noqa\b|#\s*type:\s*ignore\b")
MESSAGE = (
    "disallowed comment; delete narration or encode the constraint in a type, "
    "lint, or test"
)
ALLOWED_DOCSTRINGS = frozenset(
    {
        "python/git_ai/_commit_cli.py:<module>",
        "python/git_ai/_generate.py:SubjectTrim",
        "python/git_ai/_generate.py:build_commit_prompt",
        "python/git_ai/_generate.py:build_mr_prompt",
        "python/git_ai/_generate.py:build_repo_commit_prompt",
        "python/git_ai/_generate.py:enforce_subject_limit",
        "python/git_ai/_generate.py:neutralize_references",
        "python/git_ai/_generate.py:parse_commit_response",
        "python/git_ai/_generate.py:parse_mr_response",
        "python/git_ai/_generate.py:parse_mr_response_with_branch",
        "python/git_ai/_generate.py:strip_fences",
        "python/git_ai/_generate.py:wrap_commit_body",
        "python/git_ai/_git.py:derive_diff_stat",
        "python/git_ai/_git.py:format_commit_log",
        "python/git_ai/_git.py:get_current_branch",
        "python/git_ai/_git.py:get_diff",
        "python/git_ai/_git.py:get_diff_stat",
        "python/git_ai/_git.py:get_mr_release_context",
        "python/git_ai/_git.py:get_staged_diff",
        "python/git_ai/_git_branch.py:_branch_ahead_behind",
        "python/git_ai/_git_branch.py:branch_content_id",
        "python/git_ai/_git_branch.py:format_branch_context",
        "python/git_ai/_git_branch.py:get_branch_churn_subjects",
        "python/git_ai/_git_branch.py:get_default_branch",
        "python/git_ai/_git_branch.py:resolve_commit_base",
        "python/git_ai/_instructions.py:format_repo_guidance",
        "python/git_ai/_instructions.py:load_repo_instructions",
        "python/git_ai/_pr_incremental.py:_is_stale_branch_cache",
        "python/git_ai/_pr_incremental.py:prune_pr_cache",
        "python/git_ai/_pr_incremental.py:save_cached_pr",
        "python/git_ai/_pr_render.py:render_pr_diff",
        "python/git_ai/_pr_render.py:summarize_pr_changes",
        "scripts/build_prompts.py:<module>",
    }
)
DOCSTRING_MESSAGE = (
    "disallowed docstring; delete it, or rename the function, class or test so "
    "the name says it"
)


def is_kept(comment: str) -> bool:
    if comment.startswith("#!"):
        return True
    if SUPPRESSION_RE.search(comment):
        return False
    body = comment.lstrip("#").strip()
    return body.startswith(KEEP_PREFIXES) or bool(URL_RE.search(body))


def comments_in(text: str) -> list[tuple[int, str]]:
    tokens = tokenize.generate_tokens(io.StringIO(text).readline)
    return [(t.start[0], t.string) for t in tokens if t.type == tokenize.COMMENT]


def disallowed_docstrings(path: Path, text: str) -> list[int]:
    rel = path.as_posix()
    return [
        node.body[0].lineno
        for node in ast.walk(ast.parse(text))
        if isinstance(
            node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        )
        and ast.get_docstring(node, clean=False) is not None
        and f"{rel}:{getattr(node, 'name', '<module>')}" not in ALLOWED_DOCSTRINGS
    ]


def iter_target_files(args: list[str]) -> list[Path]:
    names = (
        args
        or subprocess.run(
            ["git", "ls-files", "-z"], capture_output=True, text=True, check=True
        ).stdout.split("\0")
    )
    return [Path(name) for name in names if Path(name).suffix == ".py"]


def main() -> int:
    failed = False
    for path in iter_target_files(sys.argv[1:]):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for line, comment in comments_in(text):
            if not is_kept(comment):
                print(f"{path}:{line}: {MESSAGE}", file=sys.stderr)
                failed = True
        for line in disallowed_docstrings(path, text):
            print(f"{path}:{line}: {DOCSTRING_MESSAGE}", file=sys.stderr)
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
