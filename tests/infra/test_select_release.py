import pytest

from infra.jenkins import select_release as selector

A, B, C = ("a" * 40, "b" * 40, "c" * 40)


def tag(sha, number, scope):
    return f"{sha}\trefs/tags/jenkins/merge/{number}/{scope}"


@pytest.mark.parametrize("domain,expected", [("backend", A), ("frontend", B)])
def test_latest_matching_merge(domain, expected):
    refs = "\n".join([tag(A, 41, "backend"), tag(B, 42, "frontend"), tag(C, 43, "none")])
    rows = [f"{sha}\tx y\tmerge" for sha in [C, B, A]]
    assert selector.select_release(rows, domain, selector.releases(refs)).sha == expected


@pytest.mark.parametrize("domain", ["backend", "frontend"])
def test_dual_label(domain):
    records = selector.releases(tag(A, 41, "backend-frontend"))
    assert selector.select_release([f"{A}\tx y\tmerge"], domain, records).number == 41


def test_skip_direct_push():
    assert selector.select_release([f"{A}\tx\tREADME"], "backend", {}) is None


@pytest.mark.parametrize("row", ["x y\tmerge", "x\tfeature (#41)"])
def test_missing_merge(row):
    with pytest.raises(LookupError):
        selector.select_release([f"{A}\t{row}"], "backend", {})


@pytest.mark.parametrize("extra", [tag(A, 41, "frontend"), tag(B, 41, "none"), tag(B, 42, "backend2")])
def test_conflict(extra):
    with pytest.raises(ValueError):
        selector.releases(tag(A, 41, "backend") + "\n" + extra)


def test_push_before_action(monkeypatch):
    refs = iter(["", tag(B, 42, "backend")])

    def git(cmd, *args):
        if cmd == "ls-remote":
            return next(refs)
        if cmd == "rev-parse":
            return "false" if args[0] == "--is-shallow-repository" else B
        return {"log": f"{B}\tx y\tmerge", "rev-list": f"{B}\n{A}"}[cmd]

    monkeypatch.setattr(selector, "git", git)
    monkeypatch.setattr(selector.time, "sleep", lambda _: None)
    assert selector.resolve("backend", A, None) == [B, B, "42"]


def test_legacy_pending_backend():
    records = selector.releases("")
    item = records["fc9047240906b75a0dfdd6d116947804b833a566"]
    assert item.number == 27 and item.labels == {"backend"}
