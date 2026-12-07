from __future__ import annotations

from pathlib import Path

DEFAULT_EXCLUDES_FILE = "default-excludes.txt"
IGNORE_FILENAME = ".git-ai-ignore"


def _read_pattern_file(path: Path) -> tuple[str, ...]:
    patterns: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        patterns.append(line)
    return tuple(patterns)


DEFAULT_EXCLUDES: tuple[str, ...] = _read_pattern_file(
    Path(__file__).with_name(DEFAULT_EXCLUDES_FILE)
)


def _parse_ignore_file(text: str) -> tuple[list[str], list[str]]:
    additions: list[str] = []
    negations: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("!"):
            negated = line[1:].strip()
            if negated:
                negations.append(negated)
            continue
        additions.append(line)
    return additions, negations


def load_ignore_patterns(
    repo_path: str | Path, *, include_defaults: bool = True
) -> list[str]:
    additions: list[str] = []
    negations: list[str] = []
    ignore_path = Path(repo_path) / IGNORE_FILENAME
    if ignore_path.is_file():
        additions, negations = _parse_ignore_file(
            ignore_path.read_text(encoding="utf-8")
        )

    defaults = DEFAULT_EXCLUDES if include_defaults else ()
    negated = set(negations)
    seen: set[str] = set()
    result: list[str] = []
    for pattern in (*defaults, *additions):
        if pattern in negated or pattern in seen:
            continue
        seen.add(pattern)
        result.append(pattern)
    return result


def to_pathspec_args(patterns: list[str] | tuple[str, ...] | None) -> list[str]:
    if not patterns:
        return []
    specs: list[str] = []
    for pattern in patterns:
        stem = pattern.rstrip("/")
        if not stem:
            continue
        specs.append(f":(top,exclude,glob)**/{stem}")
        specs.append(f":(top,exclude,glob)**/{stem}/**")
    if not specs:
        return []
    return ["--", ":/", *specs]
