# Predict-Label API

## Endpoints

### `POST /analyze`

Start an accessibility analysis job.

**Request body** (JSON):
```json
{
  "url": "https://example.com",
  "language": "en"
}
```
- `url` (required) – HTTP or HTTPS URL of the target site.
- `language` (optional, default `"en"`) – Report language (`"en"`, `"fr"`, or `"ar"`).

**Response** `202 Accepted`:
```json
{
  "job_id": "a1b2c3d4e5f6..."
}
```

**Error responses**:
| Status | When |
|--------|------|
| 400 | URL resolves to a private / reserved IP (SSRF protection) |
| 422 | Invalid request body (bad scheme, missing url, etc.) |
| 429 | Rate limit exceeded, or too many active jobs |

---

### `GET /result/{job_id}`

Retrieve the status and report for a job.

**Response** `200 OK` (`JobResult`):
```json
{
  "status": {
    "job_id": "a1b2c3d4...",
    "status": "done",
    "created_at": "2026-01-01T00:00:00Z",
    "error": null
  },
  "report": {
    "normalized": { "..." : "..." },
    "language": "en",
    "report_text": "...",
    "pdf_url": null
  }
}
```

When `status` is `"failed"`, `error` contains a description and `report` is `null`.
The report's `pdf_url` may be `null`; completed jobs can still be downloaded
through `GET /result/{job_id}/report.pdf`.

**Error responses**:
| Status | When |
|--------|------|
| 404 | Unknown `job_id` |

---

### `GET /result/{job_id}/report.pdf`

Download the completed report as an A4 PDF (`application/pdf`). The response
uses an attachment filename of `accessibility-report.pdf`.

**Error responses**:
| Status | When |
|--------|------|
| 404 | Unknown `job_id` |
| 409 | The job has not produced a report yet |

---

## Status flow

```
queued → crawling → scanning → generating_report → done
                                                  ↘ failed
```

Any step can fail, moving the job directly to `failed`. Terminal states (`done`, `failed`) never change.

---

## Step contract

The pipeline is composed of four callables in `PipelineSteps`:

| Step | Signature |
|------|-----------|
| `crawl` | `(url: str, screenshots_dir: Path) -> list[PageSnapshot]` |
| `scan` | `(snapshots: list[PageSnapshot]) -> dict` with keys `"raw_deterministic"` (`{tool: {page_url: raw}}`) and `"agent_findings"` (`list[Finding]`) |
| `normalize` | `(url: str, snapshots: list[PageSnapshot], scan_output: dict) -> NormalizedReport` |
| `write_report` | `(normalized: NormalizedReport, language: str) -> Report` |

- `scan` and `normalize` receive only non-`CRAWL_FAILED` snapshots.
- If the homepage itself fails, the job errors immediately.

---

## Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated allowed origins |
| `ANALYZE_RATE_LIMIT` | `5/minute` | slowapi rate limit string for `POST /analyze` |
| `MAX_ACTIVE_JOBS` | `3` | Max concurrent non-terminal jobs |
| `JOB_STORE` | `memory` | Job store backend (`memory` or `postgres`) |
| `DATABASE_URL` | `postgresql://predictlabel:predictlabel@localhost:5432/predictlabel` | PostgreSQL connection URL |

---

## Running locally

### Standalone (memory backend)
```bash
cd api
uvicorn app.main:app --reload
```

### With PostgreSQL & Docker Compose
```bash
docker compose up -d
```

### Database migrations
To run migrations against the database configured in `DATABASE_URL`:
```bash
cd api
alembic upgrade head
```

The server starts at `http://127.0.0.1:8000`. Interactive docs at `/docs`.

---

## Known limits

- **Job persistence depends on backend** – when using `JOB_STORE=memory` (the default), jobs are lost on restart. With `JOB_STORE=postgres`, jobs and reports persist across server restarts.
- **Redirects / DNS rebinding** – the crawler may follow redirects to internal hosts; re-checking final URLs is not yet implemented.
- **Limits are per-process, per-client-IP** – behind a reverse proxy all clients may share one IP.
- **Ports are not restricted** – any port on a public host is accepted.
- **Screenshots are not cleaned up** – the `output/screenshots/` directory grows over time.
