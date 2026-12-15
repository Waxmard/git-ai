#!/usr/bin/env python3
"""Render LLM prompts from templates in prompts/src/.

Templates pull shared prose in via ``{{ include:partials/<name>.txt }}``
directives so wording that must stay in lockstep across prompts lives once.

A ``{{ var:<name> }}`` directive resolves to a partial chosen per output, so
one template can render several prompts that differ in a single passage.

NO header comment is prepended: a generated prompt is fed verbatim to an LLM,
so any extra text would alter behavior.

commit.txt is not rendered here (it shares no text with the PR prompts); edit it
directly in python/git_ai/prompts/.

Usage:
    build_prompts.py --write    # render every template to its output
    build_prompts.py --check    # exit non-zero if any generated file is stale
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC = REPO_ROOT / "prompts" / "src"
OUT = REPO_ROOT / "python" / "git_ai" / "prompts"

TEMPLATES: dict[str, tuple[str, dict[str, str]]] = {
    "pr-two-pass.txt": ("pr-two-pass.txt", {}),
    "pr-two-pass-update.txt": (
        "pr-two-pass-update.txt",
        {"scope": "partials/scope-two-pass-branch.txt"},
    ),
    "pr-two-pass-update-incremental.txt": (
        "pr-two-pass-update.txt",
        {"scope": "partials/scope-two-pass-incremental.txt"},
    ),
    "pr-fallback.txt": ("pr-fallback.txt", {}),
    "pr-fallback-update.txt": (
        "pr-fallback-update.txt",
        {"scope": "partials/scope-fallback-branch.txt"},
    ),
    "pr-fallback-update-incremental.txt": (
        "pr-fallback-update.txt",
        {"scope": "partials/scope-fallback-incremental.txt"},
    ),
}

INCLUDE_RE = re.compile(r"\{\{\s*include:([^\s}]+)\s*\}\}")
VAR_RE = re.compile(r"\{\{\s*var:([^\s}]+)\s*\}\}")


def _partial(path: str) -> str:
    return (SRC / path).read_text(encoding="utf-8").strip()


def render(template: str, variables: dict[str, str] | None = None) -> str:
    values = variables or {}

    def _var(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in values:
            raise SystemExit(f"error: {template} has no value bound for var:{name}")
        return _partial(values[name])

    text = (SRC / template).read_text(encoding="utf-8")
    text = INCLUDE_RE.sub(lambda m: _partial(m.group(1)), text)
    return VAR_RE.sub(_var, text)


def main(argv: list[str]) -> int:
    if argv == ["--write"]:
        for out, (template, variables) in TEMPLATES.items():
            (OUT / out).write_text(render(template, variables), encoding="utf-8")
            print(f"wrote {out}")
        return 0

    if argv == ["--check"]:
        stale: list[str] = []
        for out, (template, variables) in TEMPLATES.items():
            path = OUT / out
            current = path.read_text(encoding="utf-8") if path.exists() else None
            if current != render(template, variables):
                stale.append(out)
        if stale:
            print(
                "Stale generated prompts (run `make prompts-build`):", file=sys.stderr
            )
            for out in stale:
                print(f"  - {out}", file=sys.stderr)
            return 1
        print("prompts up to date")
        return 0

    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
