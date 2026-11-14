"""Scanner interface (Phase 4).

Every scanner exposes one sync entry point:

    run_<name>(snapshots: list[PageSnapshot]) -> list[Finding]

- Finding is imported from app.schemas (check_id, source, status, evidence). Never return dicts.
- source is fixed per scanner: keyboard_test, focus_order_test, nav_consistency_test, llm_text_check.
- status is one of: pass, fail, needs-review, not-applicable, not-checked.
- fail and needs-review always carry non-empty evidence.
- Evidence lines start with the page URL in brackets: "[url] message".
- Skip CRAWL_FAILED snapshots. Never raise on a bad page; return not-checked instead.
"""
