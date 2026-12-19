# Predict-Label Frontend

Predict-Label is a React interface where users paste a website URL and view
the generated accessibility report.

## Requirements

- Node.js 22
- Backend running at `http://localhost:8000`

## Run locally

Start the API and PostgreSQL from the repository root:

```sh
docker compose up --build
```

To enable Gemini or WAVE, copy the root `.env.example` to `.env` and set
`GEMINI_API_KEY` and/or `WAVE_API_KEY`. Both integrations are optional; the
report generator provides a deterministic fallback when Gemini is unavailable.

Then start the frontend from this directory:

```sh
npm ci
npm run dev
```

Vite proxies `/api` to `http://localhost:8000`, removing `/api` before
forwarding. `.env.example` sets `VITE_API_URL=/api`; set it to a full API origin
if proxying is not used.

The standalone crawler utility is not needed by the API. To run it manually:
`docker compose --profile tools run --rm crawler python -m app.crawler https://example.com`.

## Mock mode

Development only: add `?mock=<scenario>` using `progress`, `failed`, `nopdf`,
`mixed`, `clean`, or `stuck`.

## Scripts

- `npm run lint` - ESLint
- `npm test` - Vitest
- `npm run build` - typecheck and build
- `npm run types` - generate TypeScript types

`src/api/schema.json` and `src/api/types.ts` are generated from
`api/app/schemas.py`. Run `npm run types` after a schema change.

`src/data/rules.json` is generated from `../data/checklist.csv`. After changing
the checklist, run `python ../scripts/generate_rules.py` from this directory.
