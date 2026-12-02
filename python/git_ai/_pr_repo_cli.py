"""CLI helpers for repo-mode PR prompt building/cache persistence."""

from __future__ import annotations

import argparse
import shlex
import sys
from collections.abc import Callable
from pathlib import Path
from typing import cast

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "git_ai"

from ._generate import (
    build_mr_prompt,
    neutralize_references,
    parse_mr_response,
    parse_mr_response_with_branch,
)
from ._git import get_repo_root
from ._instructions import load_repo_instructions
from ._pr_incremental import prepare_repo_pr_context, save_cached_pr


def _write_shell_fields(fields: dict[str, str]) -> None:
    for key, value in fields.items():
        sys.stdout.write(f"{key}={shlex.quote(value)}\n")


def _cmd_prepare(args: argparse.Namespace) -> int:
    context = prepare_repo_pr_context(
        args.repo_path,
        base_branch=args.base_branch,
        previous_head_sha=args.previous_head_sha,
        fresh=args.fresh,
    )
    existing_pr = (
        neutralize_references(context.existing_pr) if context.existing_pr else ""
    )
    prompt = user_input = ""
    if not context.no_changes:
        prompt, user_input = build_mr_prompt(
            diff=context.diff,
            commit_log=context.commit_log,
            diff_stat=context.diff_stat,
            release_context=context.release_context,
            existing_pr=existing_pr,
            churn_subjects=set(context.churn_subjects),
            repo_guidance=load_repo_instructions(get_repo_root(args.repo_path)),
            diff_scope=context.diff_scope,
        )
    fields = {
        "CURRENT_BRANCH": context.current_branch or "",
        "HEAD_SHA": context.head_sha,
        "EXISTING_PR": existing_pr,
        "CONTENT_ID": context.content_id or "",
        "NO_CHANGES": "true" if context.no_changes else "false",
        "SUGGESTED_BRANCH": context.suggested_branch or "",
        "WARNINGS": "\n".join(context.warnings),
        "PROMPT": prompt.rstrip("\n"),
        "INPUT": user_input.rstrip("\n"),
    }
    _write_shell_fields(fields)
    return 0


def _cmd_save(args: argparse.Namespace) -> int:
    output = Path(args.output_file).read_text(encoding="utf-8")
    save_cached_pr(
        args.git_dir,
        args.branch_name,
        args.base_branch,
        output,
        args.head_sha,
        args.content_id,
        args.suggested_branch,
    )
    return 0


def _cmd_format(args: argparse.Namespace) -> int:
    raw = sys.stdin.read()
    if args.shell:
        parsed = parse_mr_response_with_branch(raw)
        _write_shell_fields(
            {
                "OUTPUT": parsed.text.rstrip("\n"),
                "SUGGESTED_BRANCH": parsed.branch_name,
            }
        )
    else:
        sys.stdout.write(parse_mr_response(raw))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="git_ai._pr_repo_cli")
    sub = parser.add_subparsers(dest="command", required=True)

    prepare = sub.add_parser("prepare")
    prepare.add_argument("--repo-path", default=".")
    prepare.add_argument("--base-branch", required=True)
    prepare.add_argument("--previous-head-sha")
    prepare.add_argument("--fresh", action="store_true")
    prepare.set_defaults(func=_cmd_prepare)

    save = sub.add_parser("save-cache")
    save.add_argument("--git-dir", required=True)
    save.add_argument("--branch-name", required=True)
    save.add_argument("--base-branch", required=True)
    save.add_argument("--output-file", required=True)
    save.add_argument("--head-sha")
    save.add_argument("--content-id")
    save.add_argument("--suggested-branch")
    save.set_defaults(func=_cmd_save)

    fmt = sub.add_parser("format")
    fmt.add_argument("--shell", action="store_true")
    fmt.set_defaults(func=_cmd_format)

    args = parser.parse_args(argv)
    func = cast(Callable[[argparse.Namespace], int], args.func)
    try:
        return func(args)
    except (RuntimeError, ValueError, OSError) as exc:
        sys.stderr.write(f"git-ai: {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
