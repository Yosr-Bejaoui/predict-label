# Predict-Label Shared Data Schema (v1.0.0)

This document describes the shared data contract for the `predict-label` project. It is written in plain language for all teammates, whether you write code or design workflows.

---

## Status values

Every finding and finalized check result reports one of five standardized status values:

| Status | Meaning | Description |
| :--- | :--- | :--- |
| `pass` | Checked, rule met | The rule was tested on the page and no violations were found. |
| `fail` | Checked, rule not met | The rule was tested and one or more accessibility violations were detected. Evidence is mandatory. |
| `needs-review` | Tools unsure or disagree, a human should look | Automated tools or agents could not determine compliance with high confidence or disagreed on the outcome. Evidence is mandatory. |
| `not-applicable` | Nothing on the page triggers this rule (e.g. no video) | The element or situation targeted by the rule does not exist on the scanned page (for example, no `<video>` element on a text-only page). |
| `not-checked` | No scanner covers it (manual-only or optional rules) | No automated scanner or agent evaluates this rule (such as manual-only checks or unsupported optional AAA rules). |

---

## Who uses what

This table outlines which development phase produces and consumes each model in the pipeline:

| Phase | Description | Models produced | Models consumed / used |
| :--- | :--- | :--- | :--- |
| **Phase 1** | Schema & Shared Contract | Schema definition (`SCHEMA_VERSION = "1.0.0"`) | Shared by all phases |
| **Phase 2** | Crawler (Playwright) | Job status updates (`crawling`) | `AnalyzeRequest` (target URL) |
| **Phase 3** | Deterministic Scanners (axe-core, etc.) | `Finding` | Crawled page snapshots |
| **Phase 4** | Heuristic & Agent Scanners (Keyboard, Focus, etc.) | `Finding` | Crawled page snapshots |
| **Phase 5** | Normalization & Voting | `CheckResult`, `NormalizedReport` | `Finding` (multiple sources) |
| **Phase 6** | Report Generation (LLM & PDF) | `Report` | `NormalizedReport` |
| **Phase 7** | FastAPI Backend | `JobStatus`, `JobResult` | `AnalyzeRequest`, `Report` |
| **Phase 8** | Database (PostgreSQL) | Persisted records of jobs and audits | `JobStatus`, `NormalizedReport`, `Report` |
| **Phase 9** | React Frontend (Vite) | `AnalyzeRequest` (user form input) | `JobStatus`, `JobResult`, `Report` |

---

## Data Models

### 1. AnalyzeRequest

- **What it represents**: The initial scan request submitted by a user from the web UI or via the API.
- **Which phase produces it**: Phase 9 (Frontend form submission) or an external API caller.
- **Which phase uses it**: Phase 7 (FastAPI endpoint `POST /analyze`) and Phase 2 (Crawler).

#### Fields
- `url` (*string, required*): The fully-qualified HTTP or HTTPS web address to crawl and analyze. Must be a valid URL (e.g., `https://example.com`).
- `language` (*string, optional, default: `"en"`*): The target language for the generated report. Allowed values: `"en"`, `"fr"`, `"ar"`.

#### JSON example
```json
{
  "url": "https://example.com",
  "language": "en"
}
```

---

### 2. JobStatus

- **What it represents**: The current execution progress and lifecycle status of an asynchronous analysis job.
- **Which phase produces it**: Phase 7 (API orchestrator), Phase 2 (Crawler), Phase 3/4 (Scanners), Phase 5 (Normalization), Phase 6 (Report generation).
- **Which phase uses it**: Phase 7 (API status endpoint `GET /status/{job_id}`), Phase 8 (Database persistence), and Phase 9 (Frontend polling progress indicator).

#### Fields
- `job_id` (*string, required*): Unique identifier string for the analysis job (e.g. `"job_abc123"`).
- `status` (*string, required*): The current lifecycle state. Allowed values:
  - `"queued"`: Job received, awaiting worker pickup.
  - `"crawling"`: Playwright is discovering and capturing pages.
  - `"scanning"`: Deterministic and agent scanners are evaluating rules.
  - `"generating_report"`: Report narrative and PDF are being compiled.
  - `"done"`: Analysis finished successfully.
  - `"failed"`: An error interrupted the job.
- `created_at` (*string, required*): ISO 8601 UTC timestamp with timezone offset (`AwareDatetime`). Timezone-naive datetimes are rejected.
- `error` (*string or null, optional, default: `null`*): Explanatory error details. **Mandatory and non-empty** if `status` is `"failed"`, otherwise `null`.

#### JSON example
```json
{
  "job_id": "job_98765",
  "status": "scanning",
  "created_at": "2026-11-01T12:00:00Z",
  "error": null
}
```

---

### 3. Finding

- **What it represents**: A single scanner or agent's raw verdict on one specific check rule. This is the input to the consensus voting layer.
- **Which phase produces it**: Phase 3 (Deterministic scanners like axe-core) and Phase 4 (Heuristic and agent scanners like keyboard navigation or focus order).
- **Which phase uses it**: Phase 5 (Voting and normalization engine).

#### Fields
- `check_id` (*string, required*): Identifier of the rule in lowercase snake_case (e.g., `"alt_text"`, `"focus_visible"`). Must match regex `^[a-z0-9]+(_[a-z0-9]+)*$`.
- `source` (*string, required*): Name of the scanner or tool that produced this finding (e.g., `"axe-core"`, `"lighthouse"`, `"wave"`, `"keyboard_test"`).
- `status` (*string, required*): Scanner's verdict. Allowed values: `"pass"`, `"fail"`, `"needs-review"`, `"not-applicable"`, `"not-checked"`.
- `evidence` (*string, optional, default: `""`*): Supporting details or violation explanation. **Mandatory** and cannot be empty or whitespace if status is `"fail"` or `"needs-review"`.

#### JSON example
```json
{
  "check_id": "alt_text",
  "source": "axe-core",
  "status": "fail",
  "evidence": "Found 3 <img> elements missing an alt attribute on the homepage."
}
```

---

### 4. CheckResult

- **What it represents**: The consolidated final verdict for one accessibility rule after all scanner findings have been aggregated and voted on.
- **Which phase produces it**: Phase 5 (Normalization and voting engine).
- **Which phase uses it**: Phase 5 (included in `NormalizedReport`), Phase 6 (Report generation), Phase 8 (Database storage).

#### Fields
- `check_id` (*string, required*): Snake_case rule identifier matching regex `^[a-z0-9]+(_[a-z0-9]+)*$`.
- `wcag_criterion` (*string, required*): The WCAG success criterion identifier matching regex `^[1-4]\.\d{1,2}\.\d{1,2}$` (e.g., `"1.1.1"`, `"1.4.10"`).
- `level` (*string, required*): WCAG conformance tier. Allowed values: `"A"`, `"AA"`, `"AAA"`.
- `scope` (*string, required*): Legal compliance classification. Allowed values: `"required"` (for Level A and AA rules) or `"optional"` (for Level AAA rules).
- `status` (*string, required*): Consolidated final verdict. Allowed values: `"pass"`, `"fail"`, `"needs-review"`, `"not-applicable"`, `"not-checked"`.
- `confidence` (*number, required*): Confidence score between `0.0` and `1.0` inclusive representing tool agreement or certainty.
- `evidence` (*string, optional, default: `""`*): Summarized explanation or violation locations. **Mandatory** if status is `"fail"` or `"needs-review"`.
- `sources` (*array of strings, optional, default: `[]`*): List of tools and agents that provided data for this rule (e.g. `["axe-core", "lighthouse"]`).

#### JSON example
```json
{
  "check_id": "alt_text",
  "wcag_criterion": "1.1.1",
  "level": "A",
  "scope": "required",
  "status": "fail",
  "confidence": 0.95,
  "evidence": "axe-core and lighthouse confirmed missing alt attributes on 3 key images.",
  "sources": ["axe-core", "lighthouse"]
}
```

---

### 5. NormalizedReport

- **What it represents**: The unified, normalized audit dataset holding all check results across all scanned pages of a site.
- **Which phase produces it**: Phase 5 (Normalization and aggregation layer).
- **Which phase uses it**: Phase 6 (Report generation), Phase 8 (Database archiving).

#### Fields
- `schema_version` (*string, optional, default: `"1.0.0"`*): The contract version string (`SCHEMA_VERSION`).
- `url` (*string, required*): The target web address scanned.
- `scanned_at` (*string, required*): ISO 8601 UTC timestamp with timezone offset (`AwareDatetime`). Timezone-naive datetimes are rejected.
- `pages_scanned` (*integer, required*): Total count of distinct pages crawled and scanned (must be >= 0).
- `checks` (*array of CheckResult objects, required*): The full list of evaluated check results. **Every check must have a unique `check_id`**; duplicate check IDs within a report are strictly forbidden.

#### Methods
- `summary() -> dict[str, int]`: Returns a status breakdown `{ "pass": n, "fail": n, "needs-review": n, "not-applicable": n, "not-checked": n }` counting **only** checks where `scope == "required"`. All five status keys are always present.

#### JSON example
```json
{
  "schema_version": "1.0.0",
  "url": "https://example.com",
  "scanned_at": "2026-11-01T12:05:00Z",
  "pages_scanned": 4,
  "checks": [
    {
      "check_id": "alt_text",
      "wcag_criterion": "1.1.1",
      "level": "A",
      "scope": "required",
      "status": "pass",
      "confidence": 0.9,
      "evidence": "",
      "sources": ["axe-core"]
    },
    {
      "check_id": "keyboard_trap",
      "wcag_criterion": "2.1.2",
      "level": "A",
      "scope": "required",
      "status": "fail",
      "confidence": 1.0,
      "evidence": "Modal dialog traps keyboard focus; user cannot tab past close button.",
      "sources": ["keyboard_test"]
    }
  ]
}
```

---

### 6. Report

- **What it represents**: The user-facing accessibility audit report, including localized markdown text and an optional downloadable PDF URL.
- **Which phase produces it**: Phase 6 (Report generator & PDF exporter).
- **Which phase uses it**: Phase 7 (FastAPI delivery), Phase 8 (Database persistence), Phase 9 (Frontend rendering).

#### Fields
- `normalized` (*NormalizedReport, required*): The underlying normalized check results and metadata.
- `language` (*string, required*): Language of the report text. Allowed values: `"en"`, `"fr"`, `"ar"`.
- `report_text` (*string, required*): Formatted markdown content describing findings, recommendations, and executive summaries.
- `pdf_url` (*string or null, optional, default: `null`*): Public or signed URL to download the exported PDF report, or `null` if not yet generated.

#### JSON example
```json
{
  "normalized": {
    "schema_version": "1.0.0",
    "url": "https://example.com",
    "scanned_at": "2026-11-01T12:05:00Z",
    "pages_scanned": 1,
    "checks": []
  },
  "language": "en",
  "report_text": "# Accessibility Audit Report\n\nOverall compliance score: 85%...",
  "pdf_url": "https://example.com/reports/audit_98765.pdf"
}
```

---

### 7. JobResult

- **What it represents**: The composite response model returned by the REST API endpoint `GET /result/{job_id}`.
- **Which phase produces it**: Phase 7 (FastAPI endpoint `GET /result/{job_id}`).
- **Which phase uses it**: Phase 9 (React frontend client polling for completion).

#### Fields
- `status` (*JobStatus, required*): The job's status record showing whether it is still running, completed, or failed.
- `report` (*Report or null, optional, default: `null`*): The finalized `Report` object. **Mandatory (must not be `null`)** when `status.status == "done"`. For any other status (`"queued"`, `"crawling"`, `"scanning"`, `"generating_report"`, `"failed"`), `report` **must be `null`**.

#### JSON example
```json
{
  "status": {
    "job_id": "job_98765",
    "status": "done",
    "created_at": "2026-11-01T12:00:00Z",
    "error": null
  },
  "report": {
    "normalized": {
      "schema_version": "1.0.0",
      "url": "https://example.com",
      "scanned_at": "2026-11-01T12:05:00Z",
      "pages_scanned": 1,
      "checks": []
    },
    "language": "en",
    "report_text": "# Accessibility Audit Report\n\nAll checks complete.",
    "pdf_url": null
  }
}
```

---

Schema v1 is frozen. Any change must be flagged to the whole team before merging.
