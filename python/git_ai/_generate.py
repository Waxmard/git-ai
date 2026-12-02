"""Prompt builders and response parsers for commit + MR generation.

Provider-agnostic: never calls an LLM. Consumers wire their own model call
between the ``build_*_prompt`` and ``parse_*_response`` halves.
"""

from __future__ import annotations

import os
import re
import textwrap
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

from ._branch_name import (
    BRANCH_NAME_LIMIT,
    derive_branch_name,
    sanitize_branch_name,
)
from ._git import (
    DEFAULT_RELEASE_CONTEXT,
    _omit_large_file_diffs,
    derive_diff_stat,
    get_current_branch,
    get_diff_stat,
    get_git_dir,
    get_release_context,
    get_repo_root,
    get_staged_diff_context,
    largest_diff_files,
)
from ._git_branch import (
    format_branch_context,
    get_branch_commit_subjects,
    resolve_commit_base,
)
from ._instructions import format_repo_guidance, load_repo_instructions
from ._pr_prompt_build import DiffScope, build_mr_prompt_input

_PROMPTS_DIR = Path(__file__).parent / "prompts"
_DEFAULT_MAX_DIFF_BYTES = 900_000


def _max_diff_bytes() -> int:
    raw = os.environ.get("GIT_AI_MAX_DIFF_BYTES")
    if raw is None:
        return _DEFAULT_MAX_DIFF_BYTES
    try:
        return int(raw)
    except ValueError:
        return _DEFAULT_MAX_DIFF_BYTES


def _check_diff_size(diff: str) -> None:
    limit = _max_diff_bytes()
    if limit <= 0:
        return
    size = len(diff.encode("utf-8"))
    if size <= limit:
        return
    top = largest_diff_files(diff, 5)
    lines = [
        f"git-ai: diff is {size} bytes, exceeds limit ({limit}).",
        "Largest changed files:",
    ]
    for path, ins, dels in top:
        lines.append(f"   {ins + dels:>6} lines  {path}")
    lines.append(
        "Add patterns to .git-ai-ignore (repo root) to skip them, "
        "unstage them, or raise GIT_AI_MAX_DIFF_BYTES."
    )
    raise RuntimeError("\n".join(lines))


def _load_prompt(name: str) -> str:
    return (_PROMPTS_DIR / name).read_text(encoding="utf-8").rstrip()


_FENCE_OPEN_RE = re.compile(r"[ \t]*`{3,}[^`]*")
_FENCE_CLOSE_RE = re.compile(r"[ \t]*`{3,}[ \t]*")


def strip_fences(text: str) -> str:
    """Unwrap a fence only when it wraps the entire response.

    Fenced blocks *inside* a PR body are content — verification commands,
    deployment steps — so only a fence that opens the first line and closes the
    last is treated as the model wrapping its whole answer.
    """
    lines = text.strip().split("\n")
    if (
        len(lines) >= 2
        and _FENCE_OPEN_RE.fullmatch(lines[0])
        and _FENCE_CLOSE_RE.fullmatch(lines[-1])
    ):
        lines = lines[1:-1]
    text = "\n".join(lines).strip()
    lines = text.split("\n")
    if lines:
        m = re.fullmatch(r"[ \t]*(`+)([^`]+)\1[ \t]*", lines[0])
        if m:
            lines[0] = m.group(2).strip()
    return "\n".join(lines).strip()


def build_commit_prompt(
    diff: str,
    *,
    diff_stat: str | None = None,
    release_context: str | None = None,
    branch_name: str | None = None,
    branch_commits: str | None = None,
    branch_diffstat: str | None = None,
    repo_guidance: str | None = None,
) -> tuple[str, str]:
    """Build the (system_prompt, user_input) pair for commit-message generation.

    The branch_* values describe the branch's overall purpose; the prompt uses
    them only to disambiguate the prefix when the staged diff alone is
    ambiguous. Empty branch tags are omitted. ``repo_guidance``
    (``.git-ai-instructions``) becomes an authoritative ``<repo_guidance>``
    block. Feed both returned strings to your LLM, then run the response
    through :func:`parse_commit_response`.

    Individual Git file patches over 50 KB are omitted after deriving
    ``diff_stat`` so their changed-file context remains available.

    Raises:
        ValueError: if ``diff`` and ``diff_stat`` are empty.
        RuntimeError: if the diff exceeds ``GIT_AI_MAX_DIFF_BYTES``.
    """
    if diff_stat is None:
        diff_stat = derive_diff_stat(diff)
    diff = _omit_large_file_diffs(diff)
    if not diff.strip() and not diff_stat.strip():
        raise ValueError("diff and diff_stat are empty")

    _check_diff_size(diff)

    if release_context is None:
        release_context = DEFAULT_RELEASE_CONTEXT

    parts = []
    guidance_block = format_repo_guidance(repo_guidance)
    if guidance_block:
        parts.append(guidance_block)
    parts.append(f"<release_context>{release_context}</release_context>")
    branch_block = format_branch_context(
        branch_name=branch_name,
        branch_commits=branch_commits,
        branch_diffstat=branch_diffstat,
    )
    if branch_block:
        parts.append(branch_block)
    parts.append(f"<changed_files>\n{diff_stat}\n</changed_files>")
    parts.append(f"<diff>\n{diff}\n</diff>")

    return _load_prompt("commit.txt"), "\n\n".join(parts)


def build_repo_commit_prompt(
    repo_path: str | Path = ".",
    *,
    base: str | None = None,
) -> tuple[str, str]:
    """Build a commit prompt from staged changes and repository context."""
    repo_root = get_repo_root(repo_path)
    diff, diff_stat = get_staged_diff_context(repo_root)
    release_context = get_release_context(repo_root)
    repo_guidance = load_repo_instructions(repo_root)
    branch_context: dict[str, str | None] = {}
    try:
        branch = get_current_branch(repo_root)
        resolved_base = resolve_commit_base(
            repo_root,
            override=base or os.environ.get("GIT_AI_COMMIT_BASE") or None,
            git_dir=get_git_dir(repo_root),
            branch=branch,
        )
        if resolved_base:
            branch_context = {
                "branch_name": branch,
                "branch_commits": get_branch_commit_subjects(repo_root, resolved_base),
                "branch_diffstat": get_diff_stat(repo_root, resolved_base),
            }
    except (OSError, RuntimeError):
        pass
    return build_commit_prompt(
        diff,
        diff_stat=diff_stat,
        release_context=release_context,
        repo_guidance=repo_guidance,
        **branch_context,
    )


def build_mr_prompt(
    *,
    diff: str,
    commit_log: str | None = None,
    diff_stat: str | None = None,
    release_context: str | None = None,
    existing_pr: str | None = None,
    churn_subjects: set[str] | None = None,
    repo_guidance: str | None = None,
    diff_scope: DiffScope = "since_existing",
) -> tuple[str, str]:
    """Build the (system_prompt, user_input) pair for MR/PR generation.

    Selects the two-pass or fallback prompt template based on whether
    ``commit_log`` (``GITAI_COMMIT``-prefixed, see :func:`format_commit_log`)
    is mostly Conventional Commits, and an update-flavoured variant when
    ``existing_pr`` is supplied. ``churn_subjects`` are commits that only
    refine code introduced earlier in the same branch — folded into the draft
    instead of emitted as standalone sections. Feed both returned strings to
    your LLM, then run the response through :func:`parse_mr_response`.

    **Contract for ``diff`` / ``commit_log``.** ``diff_scope`` declares what
    they span, and is meaningful only alongside ``existing_pr``:

    - ``"since_existing"`` (default) — they cover only the commits added since
      ``existing_pr`` was written. The prompt then treats ``existing_pr`` as the
      sole record of the earlier work and forbids dropping content merely
      because the diff does not show it.
    - ``"branch"`` — they cover the whole branch as it now stands (e.g. a
      three-dot diff against the base, or a re-describe after a rebase). The
      prompt may then prune content the branch no longer contains.

    Declaring ``"branch"`` while passing an incremental diff makes the model
    rewrite away everything ``existing_pr`` covers but the diff omits, so the
    default errs toward preservation: over-declaring ``"since_existing"`` only
    costs a stale sentence the model failed to prune.

    Individual Git file patches over 50 KB are omitted after deriving
    ``diff_stat`` so their changed-file context remains available.

    Raises:
        ValueError: if ``diff`` and ``diff_stat`` are empty, or ``diff_scope``
            is not a known scope.
        RuntimeError: if the diff exceeds ``GIT_AI_MAX_DIFF_BYTES``.
    """
    if diff_stat is None:
        diff_stat = derive_diff_stat(diff)
    diff = _omit_large_file_diffs(diff)
    _check_diff_size(diff)

    prompt_name, user_input = build_mr_prompt_input(
        diff=diff,
        commit_log=commit_log,
        diff_stat=diff_stat,
        release_context=release_context,
        existing_pr=existing_pr,
        churn_subjects=churn_subjects,
        repo_guidance=repo_guidance,
        diff_scope=diff_scope,
    )
    return _load_prompt(prompt_name), user_input


def _parse_response(raw: str) -> str:
    text = strip_fences((raw or "").strip())
    if not text:
        raise RuntimeError("LLM returned an empty response")
    return text


_ATTRIBUTION_TRAILER_RE = re.compile(
    r"^(?:co-authored-by:|\W*generated with \[)", re.IGNORECASE
)
_CLOSING_MARKER_RE = re.compile(
    r"(?:[ \t]*={2,} *[A-Za-z][A-Za-z0-9 _-]* *={2,})+[ \t]*$"
)


def _drop_trailing_noise(text: str) -> str:
    """Drop trailing closing markers and agent self-attribution lines.

    Agent CLIs (``claude -p``, ``codex exec``) carry a system prompt of their
    own instructing them to sign commits with ``Co-Authored-By:`` and PR bodies
    with a ``Generated with [...]`` line; that outranks anything the git-ai
    prompt says, so the trailer is stripped after the fact instead. Markers are
    any ``===WORD===`` line, not just the ones the prompt asks for: models
    routinely close a section with an invented ``===END===``.

    Both kinds go in one pass because they interleave — an agent that signs its
    work below its own ``===END===`` strands the marker if the two run as
    separate passes.
    """
    lines = text.split("\n")
    while lines:
        stripped = lines[-1].strip()
        if not stripped or _ATTRIBUTION_TRAILER_RE.match(stripped):
            lines.pop()
        elif m := _CLOSING_MARKER_RE.search(lines[-1]):
            if prefix := lines[-1][: m.start()].rstrip():
                lines[-1] = prefix
            else:
                lines.pop()
        else:
            break
    return "\n".join(lines)


def _drop_trailing_noise_safe(text: str) -> str:
    """``_drop_trailing_noise``, keeping ``text`` when noise is all there is."""
    stripped = _drop_trailing_noise(text)
    return stripped if stripped.strip() else text


_PR_TITLE_MARKER = "===TITLE==="
_PR_BRANCH_MARKER = "===BRANCH==="
_PR_BODY_MARKER = "===BODY==="


def _marker_index(lines: list[str], marker: str) -> int:
    for i, line in enumerate(lines):
        if line.strip() == marker:
            return i
    return -1


def _fence_open_at(lines: list[str]) -> bool:
    """True when ``lines`` leave a fence unclosed.

    An odd count is the tell: every fence line matches the open pattern, so a
    balanced example block inside a model's preamble cancels out while a
    wrapper the model opened before the markers does not.
    """
    return sum(1 for line in lines if _FENCE_OPEN_RE.fullmatch(line)) % 2 == 1


def _slice_at_closing_marker(text: str) -> str:
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if m := _CLOSING_MARKER_RE.search(line):
            prefix = line[: m.start()].rstrip()
            return "\n".join([*lines[:i], prefix] if prefix else lines[:i])
    return text


def _unwrap_trailing_fence(text: str, *, wrapped: bool) -> str:
    text = _drop_trailing_noise(text)
    if wrapped:
        lines = text.split("\n")
        if lines and _FENCE_CLOSE_RE.fullmatch(lines[-1]):
            text = _drop_trailing_noise("\n".join(lines[:-1]))
    return text


def _finish_payload(payload: str, *, wrapped: bool) -> str:
    """Trim noise off a marker-delimited slice, plus a wrapper's closing fence.

    ``strip_fences`` only unwraps a fence sitting on the response's first and
    last line, so a model that reasons before the fence or signs its work after
    it leaves the closing ``` inside the payload.
    """
    return _unwrap_trailing_fence(
        _slice_at_closing_marker(payload), wrapped=wrapped
    ).strip()


def _extract_pr_sections(text: str) -> tuple[str, str | None]:
    """Slice ``title\\n\\nbody`` and optional branch name out of PR markers.

    Preamble, reasoning, or char-count chatter outside the markers is
    discarded. Falls back to ``(text, None)`` unchanged when the markers are
    absent or malformed (older or non-compliant models).
    """
    lines = text.split("\n")
    t_idx = _marker_index(lines, _PR_TITLE_MARKER)
    b_idx = _marker_index(lines, _PR_BODY_MARKER)
    if t_idx < 0 or b_idx < 0 or t_idx >= b_idx:
        return text, None
    br_idx = _marker_index(lines, _PR_BRANCH_MARKER)
    first_idx = min(i for i in (t_idx, br_idx) if i >= 0)
    wrapped = _fence_open_at(lines[:first_idx])
    if t_idx < br_idx < b_idx:
        title = "\n".join(lines[t_idx + 1 : br_idx]).strip()
        raw_branch = "\n".join(lines[br_idx + 1 : b_idx]).strip()
        body = _finish_payload("\n".join(lines[b_idx + 1 :]), wrapped=wrapped)
    elif br_idx > b_idx:
        title = "\n".join(lines[t_idx + 1 : b_idx]).strip()
        body = _finish_payload("\n".join(lines[b_idx + 1 : br_idx]), wrapped=wrapped)
        raw_branch = _finish_payload("\n".join(lines[br_idx + 1 :]), wrapped=wrapped)
    elif 0 <= br_idx < t_idx:
        raw_branch = "\n".join(lines[br_idx + 1 : t_idx]).strip()
        title = "\n".join(lines[t_idx + 1 : b_idx]).strip()
        body = _finish_payload("\n".join(lines[b_idx + 1 :]), wrapped=wrapped)
    else:
        title = "\n".join(lines[t_idx + 1 : b_idx]).strip()
        raw_branch = ""
        body = _finish_payload("\n".join(lines[b_idx + 1 :]), wrapped=wrapped)
    if not title:
        return text, None
    pr_text = f"{title}\n\n{body}" if body else title
    return pr_text, raw_branch or None


_COMMIT_MARKER = "===COMMIT==="
_COMMIT_TYPES = "feat|fix|refactor|build|chore|docs|style|test|perf|ci|revert"
_COMMIT_PREFIX_RE = re.compile(rf"^(?:{_COMMIT_TYPES})(?:\([^)]*\))?!?: ")
_COMMIT_SUBJECT_RE = re.compile(rf"^(?:{_COMMIT_TYPES})(?:\([^)]*\))?!?: \S")

_COMMIT_CONTINUATION_RE = re.compile(
    r"^(?:"
    r"#{1,6}[ \t]+\S"
    r"|\|.+\|$"
    r"|(?:-{3,}|\*{3,}|_{3,})$"
    r"|</?(?:changed_files|diff|repo_guidance|release_context"
    r"|branch(?:_commits|_diffstat)?|skills|preloaded_skill"
    r"|user_information|USER_REQUEST|ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)\b"
    r")"
)
_BARE_PATH_LINE_RE = re.compile(
    r"^\.?[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+\.[A-Za-z0-9]+"
    r"(?:[ \t]+#{1,6}[ \t]+\S.*)?$"
)


def _strip_commit_continuation(text: str, *, wrapped: bool = False) -> str:
    lines = text.split("\n")
    fence: tuple[str, int] | None = None
    for i in range(1, len(lines)):
        if fence is None:
            stripped = lines[i].strip()
            if _COMMIT_CONTINUATION_RE.match(stripped):
                cut = (
                    i - 1
                    if i > 1 and _BARE_PATH_LINE_RE.fullmatch(lines[i - 1].strip())
                    else i
                )
                return _unwrap_trailing_fence(
                    "\n".join(lines[:cut]), wrapped=wrapped
                ).strip()
            if _BARE_PATH_LINE_RE.fullmatch(stripped):
                prev = lines[i - 1].strip().rstrip("'\"`)]>")
                next_ln = lines[i + 1].strip() if i + 1 < len(lines) else ""
                if "#" in stripped or (
                    (not prev or prev.endswith((".", "!", "?", ":")))
                    and not next_ln[:1].islower()
                ):
                    return _unwrap_trailing_fence(
                        "\n".join(lines[:i]), wrapped=wrapped
                    ).strip()
        fence = _fence_state([lines[i]], fence)
    return text


def _extract_commit_message(text: str) -> str:
    """Slice the message out of a commit response, discarding any preamble.

    Reasoning models emit their type-choice rationale ahead of the message,
    which otherwise lands as the subject line. Prefers everything after the
    ``===COMMIT===`` marker; falls back to the first Conventional Commits
    subject line onward for models that drop the marker, and to ``text``
    unchanged when neither is present.
    """
    lines = text.split("\n")
    idx = _marker_index(lines, _COMMIT_MARKER)
    if idx >= 0:
        wrapped = _fence_open_at(lines[:idx])
        after = _strip_commit_continuation(
            _finish_payload("\n".join(lines[idx + 1 :]), wrapped=wrapped),
            wrapped=wrapped,
        )
        if after:
            return after
    for i, line in enumerate(lines):
        if _COMMIT_SUBJECT_RE.match(line.strip()):
            wrapped = _fence_open_at(lines[:i])
            return _strip_commit_continuation(
                _finish_payload("\n".join(lines[i:]), wrapped=wrapped),
                wrapped=wrapped,
            )
    return text


SUBJECT_LIMIT = 70
_MIN_TRIMMED_SUBJECT = 24
_CLAUSE_SEPARATORS = (" and ", " plus ", ", ", "; ")


class SubjectTrim(NamedTuple):
    """Result of ``enforce_subject_limit``.

    ``dropped`` is the clause removed from the subject, empty when nothing was
    trimmed; ``over_limit`` says whether the subject still exceeds the limit,
    which is how a caller knows to warn.
    """

    message: str
    dropped: str
    subject_length: int
    over_limit: bool


def _clause_break_positions(subject: str, start: int) -> Iterator[int]:
    """Yield indices in ``subject`` at or after ``start`` that may hold a break.

    Skips anything nested in brackets or a code span: a separator inside a code
    reference (``parse(foo, bar)``) is punctuation, not a clause boundary, and
    cutting there leaves a mangled half-identifier. Code spans follow CommonMark
    — a run of backticks closes only on a run of the same length — so a span
    opened with two backticks can hold a literal backtick without ending early.
    An unclosed bracket or span suppresses every later position, which degrades
    to the untouched ``over_limit`` path rather than a bad trim.
    """
    depth = 0
    code_run = 0
    i = 0
    while i < len(subject):
        ch = subject[i]
        if ch == "`":
            run = len(subject[i:]) - len(subject[i:].lstrip("`"))
            if code_run == 0:
                code_run = run
            elif run == code_run:
                code_run = 0
            i += run
            continue
        if code_run == 0:
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth = max(0, depth - 1)
            if i >= start and depth == 0:
                yield i
        i += 1


def enforce_subject_limit(message: str, limit: int = SUBJECT_LIMIT) -> SubjectTrim:
    """Shorten an over-long commit subject at a clause boundary.

    Long subjects are near-always two clauses joined by ``and`` / ``,`` / ``;``,
    so cutting at the last such break under ``limit`` leaves a whole,
    grammatical subject and the dropped detail is already covered by the body.
    A subject with no usable break is returned untouched with ``over_limit``
    set — a mid-word truncation reads worse than an over-long subject, so the
    caller warns instead. Separators inside the Conventional Commits prefix are
    skipped so a multi-word scope can't be cut in half.
    """
    subject, newline, rest = message.partition("\n")
    length = len(subject)
    if length <= limit:
        return SubjectTrim(message, "", length, False)

    prefix = _COMMIT_PREFIX_RE.match(subject)
    best = ""
    for i in _clause_break_positions(subject, prefix.end() if prefix else 0):
        if not any(subject.startswith(sep, i) for sep in _CLAUSE_SEPARATORS):
            continue
        head = subject[:i].rstrip(" ,;")
        if _MIN_TRIMMED_SUBJECT <= len(head) <= limit and len(head) > len(best):
            best = head
    if not best:
        return SubjectTrim(message, "", length, True)
    dropped = subject[len(best) :].strip(" ,;")
    return SubjectTrim(best + newline + rest, dropped, length, False)


BODY_WRAP_WIDTH = 72
_PARAGRAPH_BREAK_RE = re.compile(r"(\n[ \t]*\n)")
_LIST_ITEM_RE = re.compile(r"(?:[-*+]|\d+[.)]) ")
_TRAILER_LINE_RE = re.compile(r"[A-Za-z][A-Za-z0-9-]*:(?: \S.*)?")
_FENCE_DELIM_RE = re.compile(r"[ \t]*((`|~)\2{2,})(.*)")
_FENCE_ANY_RE = re.compile(r"`{3,}|~{3,}")


def _fence_state(
    lines: list[str], fence: tuple[str, int] | None
) -> tuple[str, int] | None:
    """Track fence nesting across ``lines``, returning the open delimiter.

    ``None`` means "not inside a fence"; otherwise (character, run length).
    Follows CommonMark: a fence closes only on a run of the *same* character at
    least as long as the one that opened it, so a four-backtick block can hold a
    three-backtick example without either the inner opener or its closer ending
    the outer block. Only a backtick opener's info string is restricted (it may
    not contain a backtick); a tilde opener's is free-form.
    """
    for ln in lines:
        m = _FENCE_DELIM_RE.fullmatch(ln)
        if not m:
            continue
        run, char, rest = m.group(1), m.group(2), m.group(3)
        if fence:
            if char == fence[0] and len(run) >= fence[1] and not rest.strip():
                fence = None
        elif char == "~" or "`" not in rest:
            fence = (char, len(run))
    return fence


def _reflowable(lines: list[str], is_last: bool) -> bool:
    if is_last and all(_TRAILER_LINE_RE.fullmatch(ln) for ln in lines):
        return False
    return all(
        ln[:1].strip() and not _LIST_ITEM_RE.match(ln) and not _FENCE_ANY_RE.search(ln)
        for ln in lines
    )


def wrap_commit_body(message: str, width: int = BODY_WRAP_WIDTH) -> str:
    """Hard-wrap the prose paragraphs of a commit body at ``width`` columns.

    git renders commit bodies verbatim, so an unwrapped paragraph is a single
    long line in ``git log``; models wrap inconsistently, so it is done here.
    Reflow is confined to plain prose — indented lines, list items, fenced
    blocks, and a trailing trailer block keep their line structure, which is
    load-bearing. The subject is never touched (see ``enforce_subject_limit``).
    """
    subject, newline, body = message.partition("\n")
    if not newline:
        return message
    core = body.lstrip("\n")
    lead = len(body) - len(core)
    tail = len(core) - len(core.rstrip("\n"))
    blocks = _PARAGRAPH_BREAK_RE.split(core[: len(core) - tail])
    content = [i for i, b in enumerate(blocks) if i % 2 == 0 and b.strip()]
    last = content[-1] if content else -1
    out = []
    fence: tuple[str, int] | None = None
    for i, block in enumerate(blocks):
        if i % 2 or not block.strip():
            out.append(block)
            continue
        lines = block.split("\n")
        reflow = not fence and _reflowable(lines, i == last)
        fence = _fence_state(lines, fence)
        if not reflow:
            out.append(block)
            continue
        out.append(
            textwrap.fill(
                " ".join(lines),
                width=width,
                break_long_words=False,
                break_on_hyphens=False,
            )
        )
    return subject + newline + "\n" * lead + "".join(out) + "\n" * tail


_REFERENCE_TOKEN_RE = re.compile(r"(?<![\w&])([#!])(\d+)(?!\w)")
_LINK_SPAN_RE = re.compile(r"!?\[[^\]]*\]\([^)]*\)")
_URL_SPAN_RE = re.compile(r"(?:https?://|www\.)[^\s<>()]+")
_INDENTED_CODE_RE = re.compile(r"(?: {4}|\t)")


def _code_span_close(line: str, start: int, run: int) -> int:
    """Return the end index of the code span opened by ``run`` backticks.

    CommonMark closes a span only on a run of *exactly* ``run`` backticks, so a
    longer run inside stays literal. Returns ``-1`` when the span never closes.
    """
    close = re.compile(rf"(?<!`)`{{{run}}}(?!`)")
    m = close.search(line, start)
    return m.end() if m else -1


def _neutralize_plain(text: str) -> str:
    return _REFERENCE_TOKEN_RE.sub(lambda m: m.group(1) + "\u200b" + m.group(2), text)


def _neutralize_refs_inline(line: str) -> str:
    """Split ``#``/``!`` from a following number, except inside markup."""
    out: list[str] = []
    plain_start = 0
    i = 0
    while i < len(line):
        ch = line[i]
        end = -1
        if ch == "`":
            tail = line[i:]
            run = len(tail) - len(tail.lstrip("`"))
            end = _code_span_close(line, i + run, run)
        elif ch in "[!":
            m = _LINK_SPAN_RE.match(line, i)
            end = m.end() if m else -1
        elif ch in "hw":
            m = _URL_SPAN_RE.match(line, i)
            end = m.end() if m else -1
        elif line.startswith("<!--", i):
            close = line.find("-->", i + 4)
            end = close + 3 if close >= 0 else -1
        if end <= i:
            i += 1
            continue
        out.append(_neutralize_plain(line[plain_start:i]))
        out.append(line[i:end])
        plain_start = i = end
    out.append(_neutralize_plain(line[plain_start:]))
    return "".join(out)


def neutralize_references(text: str) -> str:
    """Insert a zero-width space between a bare ``#``/``!`` and its number.

    See ``python/AGENTS.md`` for why, and for the spans left verbatim.
    """
    out: list[str] = []
    fence: tuple[str, int] | None = None
    indented = False
    prev_blank = True
    for line in text.split("\n"):
        before = fence
        fence = _fence_state([line], fence)
        if before or fence:
            indented = False
        elif line.strip():
            indented = bool(_INDENTED_CODE_RE.match(line)) and (indented or prev_blank)
        verbatim = before or fence or indented
        out.append(line if verbatim else _neutralize_refs_inline(line))
        prev_blank = not line.strip()
    return "\n".join(out)


def parse_commit_response(raw: str) -> str:
    """Strip fences, unwrap the ``===COMMIT===`` marker, drop agent trailers.

    Falls back to the fence-stripped text when the marker is absent. Raises if
    the response cleans to empty.
    """
    return _drop_trailing_noise_safe(_extract_commit_message(_parse_response(raw)))


class MrResponse(NamedTuple):
    text: str
    branch_name: str


def parse_mr_response_with_branch(
    raw: str, *, branch_limit: int = BRANCH_NAME_LIMIT
) -> MrResponse:
    """Parse an MR/PR response and return cleaned text plus a sanitized branch name."""
    pr_text, raw_branch = _extract_pr_sections(_parse_response(raw))
    text = neutralize_references(_drop_trailing_noise_safe(pr_text))
    branch = sanitize_branch_name(raw_branch, limit=branch_limit) if raw_branch else ""
    if not branch:
        branch = derive_branch_name(text, limit=branch_limit)
    return MrResponse(text=text, branch_name=branch)


def parse_mr_response(raw: str) -> str:
    """Strip fences, unwrap ``===TITLE===`` / ``===BODY===``, drop agent trailers.

    A ``===BRANCH===`` section is dropped; ``parse_mr_response_with_branch``
    returns it.

    Falls back to the fence-stripped text when the markers are absent. Raises
    if the response cleans to empty. Bare ``#N`` / ``!N`` references are
    neutralized (see ``neutralize_references``) so the platform does not
    auto-link them.
    """
    pr_text, _ = _extract_pr_sections(_parse_response(raw))
    return neutralize_references(_drop_trailing_noise_safe(pr_text))
