"""Tests for branch-name sanitization, derivation, PR marker parsing, and CLI bridge."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from git_ai import (
    BRANCH_NAME_LIMIT,
    MrResponse,
    derive_branch_name,
    parse_mr_response,
    parse_mr_response_with_branch,
    sanitize_branch_name,
)
from git_ai._pr_repo_cli import main as pr_repo_cli_main


def test_derive_branch_name_cuts_at_word_boundary() -> None:
    title = "feat: show EV spread picks with changes versus your spread"
    branch = derive_branch_name(title)
    assert branch == "feat/show-ev-spread-picks-with"
    assert len(branch) <= BRANCH_NAME_LIMIT


def test_derive_branch_name_handles_scope_breaking_and_plain_title() -> None:
    assert derive_branch_name("fix(auth)!: Handle OAuth token refresh") == (
        "fix/handle-oauth-token-refresh"
    )
    assert derive_branch_name("Update README badges") == "update-readme-badges"
    assert derive_branch_name("   ") == ""


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("`Feat/EV_Spread_Picks`", "feat/ev-spread-picks"),
        ("feat/foo..bar.lock", "feat/foo-bar-lock"),
        ("feat/foo@{0} bar", "feat/foo-0-bar"),
        ("feat/", ""),
        ("/leading-slash", "leading-slash"),
        ("plain-slug-only", "plain-slug-only"),
        (
            "feat/supercalifragilisticexpialidociousword",
            "feat/supercalifragilisticexpialidoc",
        ),
    ],
)
def test_sanitize_branch_name_edge_cases(raw: str, expected: str) -> None:
    result = sanitize_branch_name(raw)
    assert result == expected
    assert len(result) <= BRANCH_NAME_LIMIT


def test_sanitize_branch_name_rejects_non_positive_limit() -> None:
    with pytest.raises(ValueError, match="limit"):
        sanitize_branch_name("feat/ok", limit=0)


def test_parse_mr_response_with_branch_canonical_order() -> None:
    raw = (
        "===TITLE===\n"
        "feat: show EV spread picks with changes\n"
        "===BRANCH===\n"
        "feat/ev-spread-picks\n"
        "===BODY===\n"
        "Summary of changes.\n"
        "===END===\n"
    )
    parsed = parse_mr_response_with_branch(raw)
    assert parsed == MrResponse(
        text="feat: show EV spread picks with changes\n\nSummary of changes.",
        branch_name="feat/ev-spread-picks",
    )
    assert parse_mr_response(raw) == parsed.text
    assert "===BRANCH===" not in parsed.text


def test_parse_mr_response_with_branch_before_title_and_after_body() -> None:
    before_title = (
        "===BRANCH===\n"
        "fix/retry-backoff\n"
        "===TITLE===\n"
        "fix: bound retry backoff\n"
        "===BODY===\n"
        "Caps exponential backoff.\n"
        "===END===\n"
    )
    after_body = (
        "===TITLE===\n"
        "fix: bound retry backoff\n"
        "===BODY===\n"
        "Caps exponential backoff.\n"
        "===BRANCH===\n"
        "fix/retry-backoff\n"
        "===END===\n"
    )
    for raw in (before_title, after_body):
        parsed = parse_mr_response_with_branch(raw)
        assert parsed.text == "fix: bound retry backoff\n\nCaps exponential backoff."
        assert parsed.branch_name == "fix/retry-backoff"
        assert parse_mr_response(raw) == parsed.text


def test_parse_mr_response_with_branch_enforces_limit_and_falls_back() -> None:
    overshoot = (
        "===TITLE===\n"
        "feat: add short branch names\n"
        "===BRANCH===\n"
        "feat/this-suggested-branch-name-is-way-too-long-for-the-cap\n"
        "===BODY===\n"
        "Details.\n"
        "===END===\n"
    )
    parsed_over = parse_mr_response_with_branch(overshoot)
    assert parsed_over.branch_name == "feat/this-suggested-branch-name-is"
    assert len(parsed_over.branch_name) <= BRANCH_NAME_LIMIT

    missing = (
        "===TITLE===\n"
        "feat: show EV spread picks with changes versus your spread\n"
        "===BODY===\n"
        "Details.\n"
        "===END===\n"
    )
    parsed_missing = parse_mr_response_with_branch(missing)
    assert parsed_missing.branch_name == "feat/show-ev-spread-picks-with"

    empty_branch = (
        "===TITLE===\n"
        "chore: tighten lint rules\n"
        "===BRANCH===\n"
        "chore/\n"
        "===BODY===\n"
        "Details.\n"
        "===END===\n"
    )
    parsed_empty = parse_mr_response_with_branch(empty_branch)
    assert parsed_empty.branch_name == "chore/tighten-lint-rules"


def test_pr_repo_cli_format_branch_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    raw = (
        "===TITLE===\n"
        "feat: add branch name support\n"
        "===BRANCH===\n"
        "`feat/branch-name-support`\n"
        "===BODY===\n"
        "Adds --branch-file.\n"
        "===END===\n"
    )
    branch_file = tmp_path / "branch.txt"
    monkeypatch.setattr("sys.stdin", io.StringIO(raw))

    rc = pr_repo_cli_main(["format", "--branch-file", str(branch_file)])

    assert rc == 0
    assert capsys.readouterr().out == (
        "feat: add branch name support\n\nAdds --branch-file."
    )
    assert branch_file.read_text(encoding="utf-8") == "feat/branch-name-support\n"
