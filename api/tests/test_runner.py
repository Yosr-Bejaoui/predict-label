from app.scanners.runner import run_agent_scanners
from app.schemas import Finding


def make_scanner(source):
    def scanner(snapshots):
        return [Finding(check_id="some_check", source=source, status="pass")]

    return scanner


def crashing(snapshots):
    raise RuntimeError("boom")


def test_merges_findings_from_all_scanners():
    findings = run_agent_scanners([], [("a", make_scanner("a")), ("b", make_scanner("b"))])
    assert [f.source for f in findings] == ["a", "b"]


def test_crashing_scanner_does_not_stop_others():
    scanners = [("a", make_scanner("a")), ("bad", crashing), ("c", make_scanner("c"))]
    findings = run_agent_scanners([], scanners)
    assert [f.source for f in findings] == ["a", "c"]


def test_non_finding_items_are_ignored():
    def returns_dicts(snapshots):
        return [{"check_id": "x", "status": "pass"}]

    scanners = [("dicts", returns_dicts), ("a", make_scanner("a"))]
    findings = run_agent_scanners([], scanners)
    assert [f.source for f in findings] == ["a"]


def test_none_result_is_handled():
    assert run_agent_scanners([], [("none", lambda s: None)]) == []