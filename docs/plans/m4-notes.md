# M4 notes

## Done

- `arena/compliance.py`: C1–C5 + `redact` / `normalize_number_words` (card-before-Aadhaar, Luhn).
- Rubric compile appends C1–C5 via `_with_compliance`.
- Tests: `tests/test_compliance.py`, rubric compile asserts C*.
- Golden labels: C* added (N/A default; clean_call C1/C2/C4 pass; r14 C3 mirrors R14).
- Dashboard under `dashboard/`: run list, `/runs/[id]`, call replay (redacted transcript + streamed audio), `/repair/[id]` (prefers `accepted` report).
- Plan: `docs/plans/2026-12-04-m4-compliance-dashboard.md`.

## Demo video

- **Path:** `docs/demo/vaani-arena-m4-demo.webm` (~15s, ≤60s criterion)
- **Script used:** `docs/demo/record_demo.py` (Playwright) against `next start` on `:3456`
- Walkthrough: run list → after-run scorecard `20261204-024138-6b8d` → call transcript → baseline repair before/after `20261118-145304-fdf4` (74.5 → 82.7 accepted)

## Smoke

- `npm run build` + `next start` :3456 returned real run IDs and repair page 200.
