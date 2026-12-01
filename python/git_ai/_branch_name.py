"""Branch-name sanitization and fallback derivation from PR titles."""

from __future__ import annotations

import re

BRANCH_NAME_LIMIT = 35

_BRANCH_PREFIX_RE = re.compile(r"[a-z][a-z0-9-]*")
_CONVENTIONAL_TITLE_RE = re.compile(r"^([a-zA-Z]+)(?:\([^)]*\))?!?:\s*(.+)$")


def sanitize_branch_name(raw: str, *, limit: int = BRANCH_NAME_LIMIT) -> str:
    """Normalize a candidate branch name and enforce a word-boundary length cap."""
    if limit < 1:
        raise ValueError("limit must be >= 1")
    line = next((part.strip() for part in raw.splitlines() if part.strip()), "")
    line = line.strip("`\"' \t").lower()
    if not line:
        return ""

    if "/" in line:
        head_raw, rest_raw = line.split("/", 1)
        head = re.sub(r"[^a-z0-9-]+", "-", head_raw).strip("-")
        rest = re.sub(r"[^a-z0-9]+", "-", rest_raw).strip("-")
        if not rest:
            return ""
        if head and _BRANCH_PREFIX_RE.fullmatch(head):
            prefix, slug = head, rest
        elif not head:
            prefix, slug = "", rest
        else:
            prefix = ""
            slug = re.sub(r"[^a-z0-9]+", "-", line).strip("-")
    else:
        prefix = ""
        slug = re.sub(r"[^a-z0-9]+", "-", line).strip("-")

    if not slug:
        return ""

    slug_limit = limit - len(prefix) - 1 if prefix else limit
    if slug_limit <= 0:
        return ""

    if len(slug) > slug_limit:
        cut = slug.rfind("-", 0, slug_limit + 1)
        slug = (slug[:cut] if cut > 0 else slug[:slug_limit]).rstrip("-")
    if not slug:
        return ""
    return f"{prefix}/{slug}" if prefix else slug


def derive_branch_name(title: str, *, limit: int = BRANCH_NAME_LIMIT) -> str:
    """Derive a sanitized branch name from a PR title."""
    line = next((part.strip() for part in title.splitlines() if part.strip()), "")
    line = line.strip("` \t")
    if not line:
        return ""
    match = _CONVENTIONAL_TITLE_RE.match(line)
    if match:
        return sanitize_branch_name(f"{match.group(1)}/{match.group(2)}", limit=limit)
    return sanitize_branch_name(line, limit=limit)
