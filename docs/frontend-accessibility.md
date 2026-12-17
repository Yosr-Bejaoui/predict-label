# Frontend Accessibility & Internationalization Verification

Date: 2026-12-16  
Scope: `frontend/` (`en`, `fr`, `ar` / RTL)

## 1. Summary of Implemented Controls
- **Internationalization (`en`, `fr`, `ar`)**: All UI strings live in `frontend/src/i18n/{en,fr,ar}.json`, verified for exact key parity via `scripts/verify-i18n-keys.ts` (`npm run i18n:check`) and `frontend/src/i18n/i18n.test.ts`.
- **Language Selector & Persistence**: `?lang=` → `localStorage` (`predict-label-lang`) → `navigator.language` → `en`, syncing `<html lang>` and `<html dir>` (`rtl` for `ar`, `ltr` otherwise).
- **RTL & Typography**: Physical directional classes replaced with logical utilities (`text-start`, `ps-5`, `me-1`), directional icons mirrored (`rtl:rotate-180`), self-hosted `@fontsource/noto-sans-arabic` bundled, and mixed-direction content wrapped in `<bdi dir="ltr">` / `dir="auto"`.
- **Keyboard & Focus**: Skip link (`#main-content`), `:focus-visible` outline (`3px solid #1d4ed8`), focus moved to main `<h1>` on route load/navigation and to the `role="alert"` error summary on form failure.
- **Screen Reader Semantics**: `<header>`, `<main id="main-content">`, and `<footer>` landmarks (with `ReportView` using `<article>` to avoid nested `<main>`), sequential headings, `aria-describedby` / `aria-invalid`, table `<caption>` and `<th scope="col" | "row">`, and `aria-live="polite"` regions.
- **Visual Accessibility**: `.status-needs-review` darkened from `#9a6700` (4.48:1) to `#854d0e` (> 6:1 on white), status paired with non-color icons, `prefers-reduced-motion` respected, `overflow-x-auto` / `flex-wrap` for 320px reflow, and `min-h-[44px]` interactive targets.

## 2. Automated Test Coverage (`Vitest` + `jest-axe` + `user-event`)
- `frontend/src/test/a11y.test.tsx`: Runs `jest-axe` across `en`, `fr`, and `ar` for:
  - `SubmitPage`: initial, validation error, and API error states
  - `ProgressView`: `queued`, `crawling`, `scanning`, `generating_report`, `done`, `failed`, and `timedOut` states
  - `ReportView`: default, expanded row with Markdown, and empty-filter states
- `frontend/src/test/keyboard-flow.test.tsx`: End-to-end keyboard-only flow (heading focus, skip link, language selector, empty submission error summary focus, valid submission, report navigation, and `Enter` row expansion).
- `frontend/src/i18n/i18n.test.ts`: Asserts identical flattened keys across `en.json`, `fr.json`, and `ar.json`.

## 3. Built App Dogfooding (`vite preview` + Playwright + `axe-core`)
Served the production build (`npm run build` → `vite preview --port 4173`) and scanned with `axe-core` (`node_modules/axe-core/axe.min.js`) in Chromium:

| Language | `<html lang>` | `<html dir>` | Initial State Violations (Passes) | Error State Violations (Passes) | Horizontal Overflow at 320px |
| --- | --- | --- | --- | --- | --- |
| `en` | `en` | `ltr` | 0 (31) | 0 (42) | No (`false`) |
| `fr` | `fr` | `ltr` | 0 (31) | 0 (42) | No (`false`) |
| `ar` | `ar` | `rtl` | 0 (31) | 0 (42) | No (`false`) |

## 4. Phase 7 Pipeline Self-Audit
Ran the Predict-Label pipeline (`run_deterministic_scanners` + `run_agent_scanners` → `normalize` → `generate_report`) against the built frontend (`vite preview --port 4173`) in `en`, `fr`, and `ar` (note: `GEMINI_API_KEY` was not set locally, so `generate_report` used the deterministic fallback report, and `link_text_agent` was skipped because `bs4` is not installed in `.venv`):

| Language | Required `pass` | Required `fail` | Required `needs-review` | Required `not-applicable` | Required `not-checked` | Report Length (chars) |
| --- | --- | --- | --- | --- | --- | --- |
| `en` | 9 | 0 | 3 | 11 | 27 | 3252 |
| `fr` | 9 | 0 | 3 | 11 | 27 | 3327 |
| `ar` | 9 | 0 | 3 | 11 | 27 | 3212 |

**Result**: `0` required failures across all three languages.
