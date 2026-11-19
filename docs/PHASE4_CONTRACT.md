# Phase 4 Contract: scanner output

**Purpose:** every Phase 4 scanner returns the same shape, so Phase 5 (normalize and vote) and Phase 7/10 (API wiring) can plug them in without changes.

**Status:** v1. If something here conflicts with `PHASE5_CONTRACT.md` or `api/app/schemas.py`, those two files win. Tell me so this file gets fixed.

---

## 1. Who builds what

| Card | Owner | Fixed `source` name(s) |
|------|-------|------------------------|
| Keyboard trap test + focus order test | Minyar Mastouri | `keyboard_test`, `focus_order_test` |
| Navigation consistency test + fixtures + runner | mariem.abassia | `nav_consistency_test` |
| LLM check for link text and alt text | Tasnim Guetet | `llm_text_check` |

The `source` string is fixed. Use exactly the same value on every `Finding` you return. Phase 5 voting groups findings by source.

---

## 2. What you return

Return `list[Finding]`, imported from `app.schemas`.

```python
from app.schemas import Finding

Finding(
    check_id="keyboard_trap",          # snake_case, exists in data/checklist.csv
    source="keyboard_test",            # your fixed source name
    status="fail",                     # see allowed values below
    evidence="[https://example.com/] Focus is trapped in the cookie modal",
)
```

**Do not return dicts.**
**Do not use the old shape `{check_id, wcag_criterion, status, evidence}`.** It is outdated. `wcag_criterion` belongs to `CheckResult` and is added in Phase 5, so it must not appear in a `Finding`.

### Field rules (enforced by the schema)

| Field | Rule |
|-------|------|
| `check_id` | snake_case, pattern `^[a-z0-9]+(_[a-z0-9]+)*$`. Must match a `common_check_id` in `data/checklist.csv`. Check each one you use. |
| `source` | Your fixed source name from the table above. |
| `status` | One of: `pass`, `fail`, `needs-review`, `not-applicable`, `not-checked`. |
| `evidence` | Required (non-empty) when status is `fail` or `needs-review`. Otherwise may be empty. |

`Finding` has `extra="forbid"`: any extra field raises an error.

### Evidence format

Evidence about a specific page starts with the page URL in brackets:

```
[https://example.com/about] Tab order jumps from the footer back to the header
```

If a check covers several pages, return one `Finding` per page or one `Finding` whose evidence lists each page on its own `[url] ...` line. Pick one approach and keep it for all your checks.

---

## 3. What you receive

The input is the list of `PageSnapshot` objects from `api/app/crawler/crawler.py`:

```python
PageSnapshot(
    url, dom, screenshot_path, a11y_tree,
    load_time_ms, status, final_url, error,
)
```

- The API passes **only snapshots that are not `CRAWL_FAILED`**, but defend against it anyway: if you receive a failed one, skip it.
- Use `snapshot.url` for the evidence prefix.
- Browser-based checks (keyboard, focus order) open their own Playwright page for `snapshot.url`.

---

## 4. Suggested signature

One entry point per scanner, with the same shape for all of them:

```python
def run_<name>(snapshots: list[PageSnapshot]) -> list[Finding]:
    ...
```

Examples:

```python
def run_keyboard_test(snapshots: list[PageSnapshot]) -> list[Finding]: ...
def run_focus_order_test(snapshots: list[PageSnapshot]) -> list[Finding]: ...
def run_nav_consistency_test(snapshots: list[PageSnapshot]) -> list[Finding]: ...
def run_llm_text_check(snapshots: list[PageSnapshot]) -> list[Finding]: ...
```

If you prefer a different name or shape, tell Yosr **before** you finish, so Phase 10 can be wired to it. Please reply with your final function name and signature.

---

## 5. Rules for every scanner

1. **Sync only.** No `async def`. The crawler and scanners use sync Playwright, and the API runs jobs in a worker thread.
2. **Never raise on a bad page.** If a page cannot be tested (timeout, no focusable element, empty DOM), return `not-checked` or `needs-review` with a clear evidence message instead of raising.
3. **No secrets in evidence.** Never put API keys, tokens, URLs with keys or raw exception text in `evidence`.
4. **Tests use no real website, real LLM or WAVE.** Use local fixture pages and fakes. CI runs `ruff check .` and `pytest`.
5. **Do not edit** `api/app/schemas.py` or `data/checklist.csv`. If a `check_id` is missing from the checklist, tell Yosr.
6. **One module per scanner**, in the files that already exist in `api/app/scanners/`:
   - `keyboard.py`, `focus_order.py` (Minyar)
   - `nav_consistency.py` (mariem.abassia)
   - `link_text_agent.py` (Tasnim Guetet)

---

## 6. Task-specific notes

### Minyar Mastouri: keyboard trap and focus order
- Build the shared `tab_walk(page)` helper **first**, then the keyboard trap test, then the focus order test. Focus order depends on `tab_walk`.
- Both tests return `list[Finding]` from separate functions, with sources `keyboard_test` and `focus_order_test`.

### mariem.abassia: navigation consistency, fixtures and runner
- Your fixtures and runner are what the other scanners depend on. Please finish and merge them early, ideally before the Phase 5 mapping loader, so you do not block anyone.
- Keep a fixture for a real keyboard-trap page and a "click here" link-text page. The card "test against sites with known issues" has no owner yet.
- Source: `nav_consistency_test`.

### Tasnim Guetet: LLM check for link text and alt text
- Source: `llm_text_check`.
- Make the LLM call an **injectable function**, so tests use a fake and never call the real LLM.
- Tell Yosr which provider and free-tier limits you choose. The API rate limits and the number of calls per job depend on it.
- If the LLM call fails, return `not-checked` with a short, secret-free evidence message.

---

## 7. Done checklist (copy into your PR)

- [ ] Returns `list[Finding]`, never dicts
- [ ] `source` is my fixed name, identical on every Finding
- [ ] Every `check_id` exists in `data/checklist.csv` and is snake_case
- [ ] `fail` and `needs-review` always have non-empty evidence
- [ ] Page evidence starts with `[page_url] `
- [ ] Sync only, no `async def`
- [ ] Never raises on a bad page; skips `CRAWL_FAILED` snapshots
- [ ] No secrets or raw exception text in evidence
- [ ] Tests use fixtures or fakes only (no real site, LLM or WAVE)
- [ ] `ruff check .` and `pytest` pass
- [ ] `schemas.py` and `checklist.csv` untouched
- [ ] I sent Yosr my final function name and signature
- [ ] A teammate reviewed the PR (nobody merges their own PR)

---

## 8. Questions

Ask Yosr in the team channel, so the Phase 5 and 6 owners see the answer too.
