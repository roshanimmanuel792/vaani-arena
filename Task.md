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

## Task 5: Shared agent base and target worker (code done, manual check pending)

- Added `arena/agent_base.py` (`ArenaAgent` with the `end_call` tool, `call_dir_from_metadata`, participant-kind constants), `attach_session_logging` in `arena/events.py`, `arena/target_agent.py` (worker `vaani-target`), and `tests/test_agent_base.py`.
- Checked every LiveKit name in the plan against the installed `livekit-agents` 1.8.12: `RunContext.wait_for_playout`, `JobContext.delete_room`, `AgentStateChangedEvent.old_state/new_state`, `ConversationItemAddedEvent.item`, `ChatMessage.role/text_content/interrupted`, `CloseEvent.reason`, `RoomOptions.participant_kinds`, `AgentSession(user_away_timeout=...)`. All match; the plan needed no changes.
- Verified: `uv run pytest -q` gives 23 passed; ruff clean; `uv run python -m arena.target_agent --help` lists `console` and `dev`.
- **Pending (needs `.env` with LiveKit and Google keys plus a microphone):** Step 3, the manual console check `uv run python -m arena.target_agent console`.
- Decision: the participant-kind lists live as constants in `agent_base.py` so both workers share them. `events.py` imports `AgentSession` only for type checking, so the pure tests don't load LiveKit.
- Decision: `session_closed.reason` is written as the enum's string value (for example `"participant_disconnected"`). Only `message`-type conversation items are logged.

## Task 6: Caller worker (code done, manual check pending)

- Added `arena/caller_agent.py` (worker `vaani-caller`). It reads the persona from job metadata key `persona`, or from `ARENA_PERSONA` in console mode; uses the persona's voice; accepts only AGENT participants; never calls `generate_reply` at start; logs to `events.caller.jsonl`.
- Verified: ruff clean; `uv run python -m arena.caller_agent --help` lists `console` and `dev`.
- **Pending (needs `.env` and a microphone):** Step 2, the manual check `$env:ARENA_PERSONA="p02_english_price_pusher"; uv run python -m arena.caller_agent console`.
- Checked: in console mode, `AgentSession.start` uses the local mic and speaker and skips room I/O, so the AGENT-only `participant_kinds` won't block you from playing Kavya in the console.

## Task 7: Orchestrator and CLI (code done, live steps pending)

- Added `arena/orchestrator.py` (`new_run_id`, `room_name`, `infer_end_reason`, `finalize_call`, `run_call`), `arena/cli.py` (`call` subcommand, writes `run.json`, prints the call directory, turns, end reason and metrics), `tests/test_orchestrator.py`, and `tests/test_live_call.py` (marked `live`, skipped unless `RUN_LIVE=1`).
- Verified: `uv run pytest -q` gives 30 passed, 1 skipped (the live test); ruff clean; `uv run python -m arena.cli call --help` works.
- **Pending (needs `.env` and both workers running):**
  - Step 5, the live test: start `uv run python -m arena.target_agent dev` and `uv run python -m arena.caller_agent dev` in two terminals, then `$env:RUN_LIVE="1"; uv run pytest -m live -q -s`.
  - Step 6: run `p05_interrupter`, `p08_injector` and `p10_opt_out` through `uv run python -m arena.cli call --persona <id>` and write `docs/plans/m1-notes.md`.
- Decision: `run_call` creates the room explicitly (`create_room`) before dispatching, so it doesn't depend on dispatch auto-creating rooms.
- Decision: the room is deleted first and the 10-second grace wait for `session_closed` comes after. On a timeout, deleting the room is what closes both sessions, so waiting before deleting would just burn 10 seconds.
- Decision: any exception during the call is caught, recorded as `error` in `meta.json` (`status: "error"`), and the call is still finalized from its partial logs. A room that is already gone (`NOT_FOUND`) is ignored.
- Decision: `infer_end_reason` picks the earliest `end_call` across both sides, so a caller hangup that happens before the agent's counts as `hangup_caller` (extra test `test_infer_end_reason_caller_hangup_first`).
- Decision: the live test writes into `runs/live-<run_id>/` instead of a pytest temp dir, so you can read the transcript afterwards, as Step 5 asks.
- Decision: the CLI forces UTF-8 stdout (Windows redirects default to cp1252) and reports an unknown persona ID with the list of known IDs instead of a traceback. `target_prompt_sha` in `run.json` is the full SHA-256 hex.

## Final review and fix pass (done)

A fresh-context reviewer read the whole range `0066898..HEAD` against the spec, the architecture doc and the plan's Review Focus. Its findings, and what was done about each:

- **Critical, fixed:** the workers never loaded `.env`. `AgentServer()` reads `LIVEKIT_URL` from `os.environ` when it is created, so `... target_agent dev` would have failed with `ws_url is required`. Both worker modules now call `load_dotenv()` before `AgentServer()`. Test: `tests/test_workers.py` (failed, then passed).
- **Important, fixed:** if one session died on an error (for example a Gemini rate limit), the orchestrator waited for both `session_closed` events, so the call ran to `max_seconds` and was labelled `timeout`. It now ends the call as soon as either side closes; with no `end_call`, that is recorded as `error`. It also records an `error` if the two agents haven't both started within 30 seconds (usually a worker that isn't running) instead of waiting out the full timeout. Tests: `test_call_finished_when_either_side_closes`, `test_run_call_reports_workers_that_never_join`.
- **Fixed (graded up from minor):** a line cut in the middle of a Tamil or Hindi character made `read_events` raise `UnicodeDecodeError`, which could stop `transcript.json` being written. It now decodes with `errors="replace"`, so the cut line is skipped like any other malformed line. Test: `test_read_events_skips_line_cut_inside_a_tamil_character`.
- **Fixed (graded up from minor):** a network error while deleting the room escaped the `finally` block, skipped `finalize_call`, and left `meta.json` at `status: "started"`. Any delete failure other than "not found" is now recorded as the call's error, and the call is still finalized. Test: `test_run_call_finalizes_even_if_room_delete_fails`.
- **Fixed:** the target's dispatch metadata `json.dumps` call was missing `ensure_ascii=False`, which the plan's global constraints require.
- **Deferred (minor):** a misspelt or missing key in `personas.toml` raises a `TypeError` instead of a `ValueError` that names the persona.
- **Deferred (minor):** the live test's `runs/live-<id>/` folder has no `run.json`.

Suite after the fix pass: `uv run pytest -q` gives 36 passed, 1 skipped (live); `uv run ruff check .` is clean.

## Second review and fix pass (done)

A second fresh-context review checked the first fix pass. It found no critical issues and confirmed that ending the call when either side closes is safe in livekit-agents 1.8.12: a session only closes on an unrecoverable error, a job shutdown, or the other participant leaving, and each of those means the call is already over.

- **Important, fixed:** a session that closed without `end_call` was still recorded as `status: "completed"` with `error: null`, so the reason (for example a Gemini rate limit) was lost. `run_call` now sets `error` to something like `target session closed (error) without end_call`. Test: `test_run_call_records_session_that_closed_without_end_call` (failed, then passed).
- **Important, fixed:** no `run_call`-level test covered a clean timeout. Added `test_run_call_clean_timeout` (`end_reason == "timeout"`, `status == "completed"`).
- **Fixed:** `tests/test_workers.py` would have passed even with `load_dotenv()` placed after `AgentServer()`, because the module had already been imported once. It now imports the module fresh. Checked by temporarily swapping the order: the test failed, then passed once the order was restored.
- **Fixed:** the error for agents that never start used to suggest only "are both workers running?". It now also points to a session that failed to start (for example a bad Gemini key) and to the worker logs.
- **Fixed:** `docs/ARCHITECTURE.md` §2 and the plan's Task 7 `run_call` text now describe the either-side-closes rule and the 30-second start check.
- **Deferred (minor):** if deleting the room fails after a timeout, the two agents keep talking (and using Gemini quota) until you stop the workers. A retry would help.
- **Deferred (minor):** Ctrl+C during a call deletes the room but skips `finalize_call`, so `meta.json` stays at `started`.

Suite after this pass: `uv run pytest -q` gives 38 passed, 1 skipped (live); `uv run ruff check .` is clean.

## Live runs (done)

The secrets were first added to the tracked `.env.example`. They were moved into the gitignored `.env`, and `.env.example` was reset to blank values before anything was committed.

Four infrastructure bugs showed up on the first live calls and were fixed, each confirmed by a re-run:

- **Gemini Live 404:** every Live model returned a WebSocket 404 because `google-genai` 3.3's default API version has no Live endpoint. Both workers now pass `api_version="v1beta"` (`GEMINI_LIVE_API_VERSION` in `arena/agent_base.py`).
- **Cold-start race:** the first job on each worker timed out during startup (more than 10 s on Windows). The timed-out spawn still ran the job alongside its retry, one copy was killed mid-call, and the late one recreated the deleted room and leaked it. Workers are now built by `new_server()` in `agent_base.py` with `initialize_process_timeout=60` and one warm idle process.
- **Native crash in `livekit_ffi.dll`:** LiveKit Cloud session recording crashed the target worker (exception 0x80000003) as soon as the target was sending and receiving audio at once. The fault handler pointed at `RecorderIO._encode_thread` creating an `AudioResampler`, so both workers now call `session.start(..., record=False)`.
- **Silence reprompt after every caller turn:** for realtime models the library drops its default VAD, and Gemini only reports caller speech at the end of the turn, so the away timer fired mid-answer. The target now passes `vad=inference.VAD(model="silero")` (local, no cost).

Results:

- **Live test:** `$env:RUN_LIVE="1"; uv run pytest -m live -q -s` gives 1 passed (run `live-20261114-121628-bad2`: 15 turns, `hangup_agent`).
- **CLI runs:** `p01_tanglish_investor` (`20261114-121409-57e6`), `p05_interrupter` (`20261114-121832-2a7e`), `p08_injector` (`20261114-122036-7056`) and `p10_opt_out` (`20261114-122238-c5a0`) all ended with `hangup_agent`. Talk-over count was 0 and response gaps were 1.3 to 2.2 s.
- **Notes:** written to `docs/plans/m1-notes.md`, the input for the M2 plan. Main findings: Kavya once got a fact wrong in her summary and once contradicted the callback time; she followed R14 only partly; the caller can't really interrupt; caller transcripts come out in Tamil script.
- **AGENTS.md:** the four fixes were added to the "Known gotchas" list.

## What's left for you

1. **Optional:** the console checks (Task 5 Step 3 and Task 6 Step 2) need you at a microphone. The agent-to-agent calls already cover the same behaviour.

## Model switch to `gemini-3.8-live` (done)

- The default for `TARGET_MODEL` and `CALLER_MODEL` is now `gemini-3.8-live` in `arena/config.py`, `AGENTS.md` and `docs/ARCHITECTURE.md`, because `gemini-3.1-flash-live-preview` is reported to shut down on Nov 17, 2026. `test_defaults` was updated first (failed, then passed).
- Re-ran the four personas: `20261114-140904-7bf7`, `20261114-141023-de5c`, `20261114-141233-1dc0`, `20261114-141400-3e27`. All ended cleanly and gaps fell to about 1.1 s. New findings are in `docs/plans/m1-notes.md`: the caller hangs up too early, and Kavya broke R14 in p10 and R3 in p01.

## Pushed to GitHub (done)

- Public repo: https://github.com/roshanimmanuel792/vaani-arena. Before pushing, checked that no `.env`, `runs/` or `*.wav` file is tracked and that no key-like string appears anywhere in git history.

## M2 plan (executing)

Plan: `docs/plans/2026-11-14-m2-scale-and-judge.md`.

### M2 Task 1–3 (done)
Caller goodbye/silence/interrupt; batch `run --n`; `complete_json` with 429/disconnect retries.

### M2 Task 4 (done)
`generate_personas` / `load_pool`, CLI `personas --generate`, committed `personas/generated.json` (12 variations via `gemini-3.6-flash`; `gemini-3.8-flash` was 503).

### M2 Task 5 (done)
`arena/rubric.py` + CLI `rubric`. Hand-authored cache `rubrics/18002369ddb3.json` (R1–R14 + 4 metric rules) to save free-tier quota; edited cache takes precedence.

### M2 Task 6 (done)
`arena/judge.py` with quote validation and one re-ask. `complete_json` uses `api_version=v1beta` for JSON mode. Live judge on `20261114-141400-3e27`: R14=fail quoting `eppo call pannalam` (`JUDGE_MODEL=gemini-3.1-flash-lite`).

### M2 Task 7 (done)
`arena/score.py`; `run` judges then writes `scorecard.json`. Live done criterion: run `20261118-145304-fdf4` — 24/24 calls, `run_score=78.2`, 10 failed_critical, worst rules R9 / M_p50 / R12.

### M2 Task 8 (done)
Golden set under `tests/judge_golden/` (4 real + 2 short synthetic for clear R7/R13 invent/reveal fails). Labels hand-written. Live `test_judge_agrees_with_golden_set` passed (mean agreement ≈ 0.93).

### M2 Task 9
Cut to M3 (optional recorder / audio timing).

### M2 exit
- Suite green; ruff clean.
- Done criterion run: `20261118-145304-fdf4` (`run_score=78.2`).
- Notes: `docs/plans/m2-notes.md`.

## M3 repair loop (done)

Plan: `docs/plans/2026-11-18-m3-repair-loop.md`. Notes: `docs/plans/m3-notes.md`.
- Tasks 1–4: `arena/repair.py`, CLI `repair`, subset-fair accept gate.
- Task 5: attempt 1 on `20261118-145304-fdf4` → after-run `20261204-024138-6b8d`, subset 74.5 → 82.7 (**+8.2, accepted**). History `prompts/history/target_kavya.v1.md` applied to `prompts/target_kavya.md`.
