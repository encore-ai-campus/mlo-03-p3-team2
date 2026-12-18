import pytest

from infra.jenkins import select_release as selector

BLUE_SHA = "a" * 40
GREEN_SHA = "b" * 40
BOTH_SHA = "c" * 40


def pull_request(number: int, sha: str) -> dict:
    return {
        "number": number,
        "merge_commit_sha": sha,
        "base": {"ref": "main"},
        "merged_at": "2026-12-18T08:00:00Z",
    }


@pytest.mark.parametrize(
    ("domain", "expected"),
    [("frontend", GREEN_SHA), ("backend", BLUE_SHA)],
)
def test_selects_latest_matching_merge(domain: str, expected: str) -> None:
    prs = {
        GREEN_SHA: pull_request(18, GREEN_SHA),
        BLUE_SHA: pull_request(16, BLUE_SHA),
    }
    labels = {18: frozenset({"frontend", "docs"}), 16: frozenset({"backend"})}
    result = selector.select_release(
        [(GREEN_SHA, 2), (BLUE_SHA, 2)],
        domain,
        lambda sha: iter([prs[sha]]),
        lambda number, sha: labels[number],
    )
    assert result is not None and result.sha == expected


@pytest.mark.parametrize("domain", ["frontend", "backend"])
def test_dual_label_selects_same_release(domain: str) -> None:
    result = selector.select_release(
        [(BOTH_SHA, 2)],
        domain,
        lambda sha: iter([pull_request(20, sha)]),
        lambda number, sha: frozenset({"frontend", "backend"}),
    )
    assert result is not None and result.sha == BOTH_SHA


def test_skips_direct_push_and_similar_label() -> None:
    result = selector.select_release(
        [(BOTH_SHA, 1), (GREEN_SHA, 2)],
        "frontend",
        lambda sha: iter([pull_request(18, sha)] if sha == GREEN_SHA else []),
        lambda number, sha: frozenset({"frontend-preview"}),
    )
    assert result is None


def test_unresolved_merge_fails_without_scanning_past_it() -> None:
    with pytest.raises(ValueError, match=BLUE_SHA):
        selector.select_release(
            [(BLUE_SHA, 2)],
            "backend",
            lambda sha: iter([]),
            lambda number, sha: frozenset(),
        )


def test_uses_labels_at_merge_not_later_edits(monkeypatch: pytest.MonkeyPatch) -> None:
    events = [
        {"event": "labeled", "label": {"name": "backend"}},
        {"event": "labeled", "label": {"name": "frontend"}},
        {"event": "unlabeled", "label": {"name": "backend"}},
        {"event": "merged", "commit_id": GREEN_SHA},
        {"event": "labeled", "label": {"name": "backend"}},
    ]
    monkeypatch.setattr(selector, "pages", lambda path: iter(events))
    assert selector.labels_at_merge(18, GREEN_SHA) == {"frontend"}
