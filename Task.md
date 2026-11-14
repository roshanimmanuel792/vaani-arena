# Task log: M1, two agents talking

Plan: `docs/plans/2026-11-14-m1-two-agents-talking.md`

Each entry records what was built, how it was verified, and any decision that deviates from the plan.

## Task 1: Project skeleton and config (done)

- Added `pyproject.toml` (virtual project, pytest `pythonpath` and `live` marker), `uv.lock`, `.python-version`, `.env.example`, `.gitignore`, `arena/__init__.py`, `arena/config.py`, `tests/test_config.py`.
- Runtime deps: `livekit-agents[google]~=1.8` (resolved 1.8.12), `python-dotenv` 1.2.4. Dev deps: `pytest` 9.2.0, `ruff` 0.17.5.
- Verified: `uv run pytest -q` gives 3 passed; `uv run ruff check .` is clean.
- Decision: pinned Python to 3.12 with `.python-version`, because uv picked 3.14 by default and AGENTS.md specifies 3.12.
- Decision: empty env values (as in a copied `.env.example`) count as unset, so defaults still apply.
- Decision: skipped `git init`; the repo already existed with the docs commit. Work is committed on `master` as the plan expects.

## Task 2: Personas (done)

- Added `personas/personas.toml` with all 12 SPEC §6 seeds (fictional facts; voices from Puck, Charon, Kore, Fenrir, Leda, Orus, Zephyr; none use Aoede) and `arena/personas.py` (`Persona`, `load_personas`, `caller_instructions`, `LANGUAGE_STYLE`, `BEHAVIOUR_LINES`).
- Verified: `uv run pytest -q` gives 10 passed; ruff clean. Printed the p01 instructions and checked they match the plan's template.
- Decision: `p09_busy`, `p10_opt_out` and `p12_wrong_person` use `max_seconds = 120`, since those calls should end quickly. `p10_opt_out` has only a `purpose` fact; `p12_wrong_person` has none.

## Task 3: Event log and transcript (done)

- Added `arena/events.py` (`EventLog`, `read_events`), `arena/transcript.py` (`Turn`, `Transcript`, `build_transcript`), the `tests/fixtures/call_basic/` event logs, and their tests.
- Verified: `uv run pytest -q` gives 18 passed (includes the Tamil/Hindi UTF-8 round trip and the malformed-line case); ruff clean.
- Decision: `EventLog.write` opens the file in append mode for each write, so every line is flushed and closed immediately. `read_events` also drops lines that parse but are not event objects (no `t` or `type`), so a stray value can't crash the transcript builder.

## Task 4: Call metrics (done)

- Added `arena/metrics.py` (`response_gaps_ms`, `percentile`, `CallMetrics`, `call_metrics`) and `tests/test_metrics.py`.
- Verified: `uv run pytest -q` gives 21 passed; ruff clean.
- Decision: `call_seconds` is rounded to 2 decimals so `metrics.json` doesn't show float noise like `9.300000000000011`. Speaking time only counts turns that have a `t_start`.
