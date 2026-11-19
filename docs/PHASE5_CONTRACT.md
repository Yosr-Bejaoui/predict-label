# Phase 5 contract: normalization and voting

This file replaces "Step 0". Everything below is decided. Build exactly this. If you think a rule is wrong, open a PR that edits this file and tag the lead. Do not change behavior silently, and do not wait for a meeting.

Files (all under `api/app/normalize/`):

| File | Owner | Purpose |
|---|---|---|
| `voting.py` | A | `vote()` and the voting rules |
| `adapters.py` | B | raw tool output to `Finding`s, plus `load_mapping()` |
| `normalize.py` | C | assembly of the 78 rules, plus `load_checklist()` |

## 1. Shared vocabulary

- **Source:** the string in `Finding.source`. Fixed values: `axe-core`, `lighthouse`, `wave`, `keyboard_test`, `focus_order_test`, `nav_consistency_test`, `llm_text_check`.
- **Engine:** `axe-core` and `lighthouse` are the SAME engine (Lighthouse runs axe-core inside), called `axe`. `wave` is its own engine. Every agent source is its own engine (its source name).
- **Status priority inside one engine:** `fail` > `needs-review` > `pass` > `not-applicable`. A `not-checked` finding carries no information and is dropped before voting.
- **Pages:** findings from several pages are just more findings. Page-specific evidence MUST start with `[page_url] `. This applies to adapters and to Phase 4 scanners.
- **Evidence** is always English, per-source text is cut to 160 characters (add `...`), the total is cut to 600.

```python
# voting.py
@dataclass(frozen=True)
class VoteResult:
    status: Status          # from schemas.py
    confidence: float       # 0.0 to 1.0, 2 decimals
    evidence: str
    sources: list[str]      # sorted, unique, only sources that contributed a verdict

def vote(check_id: str, findings: list[Finding], coverage: str) -> VoteResult: ...
# coverage = the checklist's coverage_guess: "deterministic" | "agent" | "manual-only"

# adapters.py
Mapping = dict[str, dict[str, list[str]]]   # check_id -> {"axe": [...], "lighthouse": [...], "wave": [...]}
def load_mapping(path: Path) -> Mapping: ...
def adapt_axe(raw: dict, page_url: str, mapping: Mapping) -> list[Finding]: ...
def adapt_lighthouse(raw: dict, page_url: str, mapping: Mapping) -> list[Finding]: ...
def adapt_wave(raw: dict, page_url: str, mapping: Mapping) -> list[Finding]: ...

# normalize.py
def load_checklist(path: Path) -> list[dict]: ...       # rows of data/checklist.csv, in file order
def normalize(
    url: str, scanned_at: AwareDatetime, pages_scanned: int,
    raw_deterministic: dict,            # {"axe": {page_url: raw}, "lighthouse": {...}, "wave": {...}}  (any key may be missing)
    agent_findings: list[Finding],
    checklist: list[dict], mapping: Mapping,
) -> NormalizedReport: ...
```
`normalize()` is a pure function: it never reads files. Callers (Phase 7) use the two loaders and paths from `config.py`. The mapping file is `data/mapping_table_1.csv` (check the real name in `data/`). B reads its real header and splits cells on `;` or `,`.

## 2. Voting rules (A). First matching rule wins.

Steps: drop `not-checked`. Group by engine and take each engine's status by priority. If at least one engine has pass, fail or needs-review, drop the engines that only said `not-applicable`.

| # | Condition | status | confidence |
|---|---|---|---|
| 1 | No engine left | `not-checked` | 0.00 |
| 2 | All engines said `not-applicable` | `not-applicable` | 0.90 |
| 3 | At least one engine `fail` AND at least one engine `pass` | `needs-review` (disagreement) | 0.50 |
| 4 | Two or more engines `fail` | `fail` | 0.90 |
| 5 | One engine `fail` | `fail` | 0.70 |
| 6 | No fail, at least one engine `needs-review` | `needs-review` | 0.50 |
| 7 | All remaining engines `pass`, coverage `manual-only` | `needs-review` | 0.40 |
| 8 | All pass, coverage `agent`, and NO agent-source engine among them (only axe-core, lighthouse, wave) | `needs-review` | 0.40 |
| 9 | All pass, two or more engines | `pass` | 0.90 |
| 10 | All pass, one engine | `pass` | 0.80 |

Reasons: tools finding no violation is not proof the rule is met (rules 7 and 8), and `fail` only needs concrete evidence from one engine (rule 5). `wave` never produces `pass` (it only reports problems), so it can only contribute to rules 3 to 6.
Rule 8 means the row's tag in `checklist.csv` now matters: after the checklist review, retagged rows change behavior with no code change.

**Evidence templates** (fill `{...}`, join several sources with ` | `, sorted by source name):
- Rules 4, 5: `{source}: {evidence}`
- Rule 3: `Sources disagree. FAIL: {source}: {evidence}. PASS: {sources}.`
- Rule 6: `{source} could not decide: {evidence}`
- Rule 7: `No violation found by {sources}. This rule needs a human test (manual-only).`
- Rule 8: `No violation found by {sources}. This rule also needs a judgment check that was not run.`
- Rules 1, 2, 9, 10: evidence `""`.
If a template ends up empty for a fail or needs-review (the schema rejects that), use `No details provided by {sources}.`

**Golden tests for A** (copy as the first tests; E = engine):
1. no findings, deterministic, then not-checked 0.00
2. axe-core n/a only, then not-applicable 0.90
3. axe-core fail, wave fail (2 engines), then fail 0.90
4. axe-core fail, lighthouse fail (1 engine), then fail 0.70
5. axe-core fail, keyboard_test pass, then needs-review 0.50, evidence has "disagree"
6. axe-core needs-review, then needs-review 0.50
7. axe-core pass, coverage manual-only, then needs-review 0.40
8. axe-core pass, coverage agent, then needs-review 0.40
9. axe-core pass + keyboard_test pass, coverage agent, then pass 0.90
10. axe-core pass, coverage deterministic, then pass 0.80
11. axe-core pass on page 1 and fail on page 2 (same engine), then fail 0.70
12. axe-core pass + wave n/a, then pass 0.80
13. axe-core not-checked + wave fail, then fail 0.70, sources == ["wave"]

## 3. Adapters (B)

Return `Finding(check_id, source, status, evidence)`. One raw item can map to several `check_id`s: create one finding per `check_id`. Ignore raw ids not in the mapping (log them at DEBUG). Never invent a `check_id`. Evidence starts with `[page_url] `.

**axe** (`raw` = the axe-core results object, source `axe-core`): each entry of `violations` gives `fail`, evidence `{id}: {len(nodes)} element(s), e.g. {first node target}. {help}`; `incomplete` gives `needs-review`, evidence `axe could not decide {id}: {help}`; `passes` gives `pass`; `inapplicable` gives `not-applicable`. Look up `id` in `mapping[check_id]["axe"]`.

**lighthouse** (`raw` = the report JSON, source `lighthouse`): read `audits[id]`: `scoreDisplayMode` `binary` or `numeric`: score 1 gives `pass`, score below 1 gives `fail` (evidence `{id}: {title}; {n} item(s)` with n = `len(details.items)` if present); `notApplicable` gives `not-applicable`; `error` gives `needs-review`; `manual` and `informative` are ignored. Look up in `["lighthouse"]`.

**wave** (`raw` = the WAVE API JSON, source `wave`): `categories.error.items` and `categories.contrast.items` give `fail`; `categories.alert.items` gives `needs-review`; every other category is ignored. Evidence `{id}: {count} instance(s). {description}`. If `status.success` is false, return `[]`. Look up the item id in `["wave"]`. Never return `pass`.

The shapes above are from the tools' documentation. The real saved samples win: adapt the parsing, never the output type. Ask the Phase 3 authors to save one real output per tool in `api/tests/fixtures/raw/` on day 1; until then B writes tests on small hand-made dicts.

## 4. Assembly (C)

1. Adapt each tool for each page (`raw_deterministic[tool][page_url]`), then add `agent_findings`.
2. Drop findings whose `check_id` is not in the checklist (log a WARNING with the id).
3. For every checklist row, in file order: `vote()` with its findings (empty list is fine) and its `coverage_guess`.
4. Build one `CheckResult` per row: `check_id` = `common_check_id`, `wcag_criterion` = `wcag_id`, `level`, `scope` from the row, plus the `VoteResult` fields.
5. Return `NormalizedReport(url, scanned_at, pages_scanned, checks)`. Result: exactly one entry per checklist row (78 today), unique ids, same order as the file.

**Tests for C:** result length equals the checklist length; `summary()` counts required rules only; JSON round trip; a finding with an unknown `check_id` is dropped; every row with no finding is `not-checked`. Use a stub `vote()` until A is merged.

## 5. Rules for everyone

- No new files outside the three above (plus tests and fixtures). No change to `schemas.py` or `checklist.csv`.
- Tests: fixtures and hand-made dicts only, never real websites or the real LLM.
- Merge order: A, B, then C. C may merge first with a clear TODO if both are late, and the stub gets replaced afterward.
- Definition of done: `ruff check .` and `pytest` green, tests cover your whole section, PR description says what is finished and what is not.
- Phase 4 scanners must follow the `[page_url] ` evidence rule and the `source` names above. Tell the Phase 4 owners.
