#!/usr/bin/env python3
from __future__ import annotations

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
        for line, comment in comments_in(path.read_text(encoding="utf-8")):
            if not is_kept(comment):
                print(f"{path}:{line}: {MESSAGE}", file=sys.stderr)
                failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
