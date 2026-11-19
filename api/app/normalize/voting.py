"""Vote on findings from deterministic tools and agents."""

from dataclasses import dataclass

from app.schemas import Finding, Status


@dataclass(frozen=True)
class VoteResult:
    status: Status
    confidence: float
    evidence: str
    sources: list[str]


_STATUS_PRIORITY: dict[Status, int] = {
    "not-applicable": 0,
    "pass": 1,
    "needs-review": 2,
    "fail": 3,
}
_AXE_ENGINE_SOURCES = {"axe-core", "lighthouse"}
_MAX_SOURCE_EVIDENCE = 160
_MAX_EVIDENCE = 600


def _engine(source: str) -> str:
    return "axe" if source in _AXE_ENGINE_SOURCES else source


def _trim(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."


def _source_evidence(finding: Finding) -> str:
    evidence = _trim(finding.evidence, _MAX_SOURCE_EVIDENCE)
    return f"{finding.source}: {evidence}"


def _join_and_trim(parts: list[str]) -> str:
    return _trim(" | ".join(parts), _MAX_EVIDENCE)


def _fallback(sources: list[str]) -> str:
    return f"No details provided by {', '.join(sources)}."


def vote(check_id: str, findings: list[Finding], coverage: str) -> VoteResult:
    """Return the contract-defined consensus verdict for one check."""
    del check_id

    usable = [finding for finding in findings if finding.status != "not-checked"]
    by_engine: dict[str, list[Finding]] = {}
    for finding in usable:
        by_engine.setdefault(_engine(finding.source), []).append(finding)

    engine_findings: dict[str, list[Finding]] = {}
    engine_statuses: dict[str, Status] = {}
    for engine, grouped in by_engine.items():
        status = max(grouped, key=lambda finding: _STATUS_PRIORITY[finding.status]).status
        engine_statuses[engine] = status
        engine_findings[engine] = [
            finding for finding in grouped if finding.status == status
        ]

    informative = {
        engine: status
        for engine, status in engine_statuses.items()
        if status != "not-applicable"
    }
    sources = sorted(
        {
            finding.source
            for engine in informative
            for finding in engine_findings[engine]
        }
    )

    if not informative:
        if engine_statuses:
            return VoteResult("not-applicable", 0.90, "", sorted(
                {finding.source for finding in usable}
            ))
        return VoteResult("not-checked", 0.00, "", [])

    fail_engines = [engine for engine, status in informative.items() if status == "fail"]
    pass_engines = [engine for engine, status in informative.items() if status == "pass"]
    review_engines = [
        engine for engine, status in informative.items() if status == "needs-review"
    ]

    if fail_engines and pass_engines:
        fail_sources = sorted(
            finding.source
            for engine in fail_engines
            for finding in engine_findings[engine]
        )
        pass_sources = sorted(
            finding.source
            for engine in pass_engines
            for finding in engine_findings[engine]
        )
        evidence = (
            f"Sources disagree. FAIL: "
            f"{_join_and_trim([_source_evidence(finding) for engine in fail_engines for finding in engine_findings[engine]])}. "
            f"PASS: {', '.join(pass_sources)}."
        )
        evidence = _trim(evidence, _MAX_EVIDENCE)
        return VoteResult("needs-review", 0.50, evidence, sorted(set(fail_sources + pass_sources)))

    if len(fail_engines) >= 2:
        detailed = [
            _source_evidence(finding)
            for engine in fail_engines
            for finding in engine_findings[engine]
            if finding.evidence and finding.evidence.strip()
        ]
        evidence = _join_and_trim(detailed)
        return VoteResult("fail", 0.90, evidence or _fallback(sources), sources)

    if len(fail_engines) == 1:
        detailed = [
            _source_evidence(finding)
            for finding in engine_findings[fail_engines[0]]
            if finding.evidence and finding.evidence.strip()
        ]
        evidence = _join_and_trim(detailed)
        return VoteResult("fail", 0.70, evidence or _fallback(sources), sources)

    if review_engines:
        detailed = [
            f"{finding.source} could not decide: {finding.evidence}"
            for engine in review_engines
            for finding in engine_findings[engine]
            if finding.evidence and finding.evidence.strip()
        ]
        evidence = _join_and_trim(detailed)
        return VoteResult("needs-review", 0.50, evidence or _fallback(sources), sources)

    if coverage == "manual-only":
        evidence = f"No violation found by {', '.join(sources)}. This rule needs a human test (manual-only)."
        return VoteResult("needs-review", 0.40, _trim(evidence, _MAX_EVIDENCE), sources)

    agent_sources = set(sources) - _AXE_ENGINE_SOURCES
    if coverage == "agent" and not agent_sources:
        evidence = (
            f"No violation found by {', '.join(sources)}. "
            "This rule also needs a judgment check that was not run."
        )
        return VoteResult("needs-review", 0.40, _trim(evidence, _MAX_EVIDENCE), sources)

    if len(informative) >= 2:
        return VoteResult("pass", 0.90, "", sources)
    return VoteResult("pass", 0.80, "", sources)
