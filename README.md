# predict-label

Web accessibility checker with a FastAPI backend, React frontend, and PostgreSQL database.

## Project structure

```text
predict-label/
├── api/
│   ├── app/
│   │   ├── crawler/
│   │   ├── db/
│   │   ├── normalize/
│   │   ├── report/
│   │   ├── scanners/
│   │   ├── config.py
│   │   ├── main.py
│   │   └── schemas.py
│   ├── tests/
│   │   └── test_schemas.py
│   ├── Dockerfile
│   ├── requirements.txt
│   └── requirements-dev.txt
├── data/
├── docs/
├── frontend/
└── pyproject.toml
```

- `api/`: FastAPI backend service, container setup, and Python dependencies (Phases 1-8).
- `api/app/`: Core backend application code, routing, and shared modules (Phases 1-8).
- `api/app/crawler/`: Web crawler and page snapshotting using Playwright (Phase 2).
- `api/app/scanners/`: Accessibility scanners, deterministic checks, and LLM/agent evaluations (Phases 3 and 4).
- `api/app/normalize/`: Result deduplication, normalization, and consensus voting aggregation (Phase 5).
- `api/app/report/`: Accessibility report generation, LLM prompts, and PDF exports (Phase 6).
- `api/app/db/`: PostgreSQL database models, migrations, and session management (Phase 8).
- `api/tests/`: Automated unit and integration test suites (Phases 1-8).
- `frontend/`: React frontend application built with Vite (Phase 9).
- `data/`: Accessibility checklists, reference datasets, and WCAG/RGAA mapping tables (Phase 1).
- `docs/`: Architecture specifications, data schemas (SCHEMA.md), and project documentation.

