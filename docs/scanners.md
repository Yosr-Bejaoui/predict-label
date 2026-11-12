# Deterministic Accessibility Scanners (Phase 3)

## Overview
Phase 3 integrates three automated, deterministic accessibility engines to inspect web pages and return raw diagnostic reports:

1. **axe-core** (v4.14.0):
   - **Mechanism**: Injected directly into the browser DOM via Playwright (`node_modules/axe-core/axe.min.js`), running `axe.run()` in the page context with Content Security Policy bypassed.
   - **Cost & Nature**: Open source, fast, fully local, runs headlessly with no external network calls.
   - **Output**: Full axe-core result payload containing `violations`, `passes`, `incomplete`, and `inapplicable` arrays.

2. **Google Lighthouse**:
   - **Mechanism**: Executed as a standalone Node CLI process (`lighthouse <url> --only-categories=accessibility --output=json --port=<remote-debug-port> --quiet`) connected to a headless Chromium instance via the Chrome DevTools Protocol.
   - **Cost & Nature**: Open source, local CLI, comprehensive audits evaluating accessibility best practices.
   - **Output**: Full Lighthouse JSON report with accessibility audit scores, descriptions, and element selectors.

3. **WebAIM WAVE API**:
   - **Mechanism**: External cloud REST service (`https://wave.webaim.org/api/request?key=...&url=...&format=json&reporttype=4`).
   - **Cost & Nature**: Commercial, paid per-request API. Consumes account credits upon each inspection.
   - **Output**: Raw JSON response containing categories (`error`, `contrast`, `alert`, `feature`, `structure`), item counts, and selectors/xpaths, along with mapped WCAG findings (`mapped`).

WAVE quota: a new account gets 100 free credits; a basic report costs 1 credit; our reporttype=4 costs 3 credits, so about 33 homepage scans on the free credits (sources: https://wave.webaim.org/api/ and https://wave.webaim.org/api/details, checked 2026-11-07).

---

## Result Shape and Tool Isolation

Every tool runs inside an independent `try...except` block so that a failure in one tool (e.g. missing CLI or network glitch) never prevents the remaining tools from completing.

Each scanner returns a standardized dictionary shape:
```json
{
  "status": "ok | error | skipped",
  "raw": { ... },
  "error": "Error message string or null",
  "time": 1.23
}
```

- `"status"` values:
  - `"ok"`: Scanner executed successfully and generated raw findings.
  - `"error"`: Scanner failed (e.g., timeout, execution error, non-zero exit code).
  - `"skipped"`: Scanner was bypassed deliberately (e.g., snapshot status was `CRAWL_FAILED`, `WAVE_API_KEY` was missing, or `wave_scope` excluded the page).
- `"raw"`: Unmodified output payload from the tool.
- `"mapped"` (WAVE only): WCAG-correlated findings derived from `data/mapping_table_1.csv`.
- `"error"`: Detailed error description when status is `"error"` or `"skipped"`, otherwise `None`.
- `"time"`: Elapsed execution duration in seconds (float, 0.0 when skipped).

`run_deterministic_scanners` returns:
```json
{
  "axe": { "status": "...", "raw": ..., "error": ..., "time": ... },
  "lighthouse": { "status": "...", "raw": ..., "error": ..., "time": ... },
  "wave": { "status": "...", "raw": ..., "mapped": ..., "error": ..., "time": ... }
}
```

---

## Page Scope per Tool

Running paid API calls across an entire site crawl would quickly exhaust API credit allowances. Therefore, scanning scope is partitioned as follows:

| Tool | Default Scope | Configurable Options | Notes |
|---|---|---|---|
| **axe-core** | All pages | Evaluates all successfully crawled pages | Fast and free; evaluated on homepage and all internal links. |
| **Lighthouse** | All pages | Evaluates all successfully crawled pages | Runs locally in headless Chromium for each crawled page. |
| **WAVE** | `homepage_only` | `homepage_only`, `all_pages`, `none` | Controlled by the `wave_scope` parameter (default `"homepage_only"`) to conserve API credits. Inner pages are marked `"status": "skipped"` unless explicitly requested. |

---

## Scanning Target: Uniform URL (`snapshot.url`)

### Context and Previous Implementation
Previously, `axe-core` and `Lighthouse` evaluated a locally hosted HTML file (`http://127.0.0.1:{port}/index.html`) created by writing the captured DOM to a temporary directory. Meanwhile, `WAVE` (an external cloud service) analyzed `snapshot.url` directly because it cannot reach localhost.

### Problem
This led to inconsistent evaluation targets:
- Static local HTML loses live server response headers, cookies, dynamic server scripts, and external relative assets.
- Cross-tool discrepancies could stem from evaluating different environments rather than rule differences.

### Architectural Decision
All three deterministic scanners (`axe-core`, `Lighthouse`, and `WAVE`) now evaluate `snapshot.url` directly:
- **Consistency**: All tools evaluate the exact same URL under real network, CSS, and dynamic DOM conditions.
- **Simplicity**: Eliminates the overhead and socket port race conditions of ephemeral local HTTP servers per snapshot.
- **Fair Comparison**: Discrepancies between tool findings accurately reflect differences in rules, not environment.

---

## WCAG Mapping Table & Verification Status

The correlation between deterministic tool rules and WCAG criteria is maintained in `data/mapping_table_1.csv`.

The `verified` column in `data/mapping_table_1.csv` covers WAVE codes only:
- **`verified = no`**: Assigned to all 22 criteria where WAVE codes were drafted from memory and have not yet been validated against official WebAIM documentation.
- **`verified = yes`**: Assigned to the remaining 56 criteria where `wave_code = none` (no automated WAVE rules claimed).
