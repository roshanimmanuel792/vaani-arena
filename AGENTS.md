# AGENTS.md: instructions for AI coding assistants

Read this file, then `docs/SPEC.md` and `docs/ARCHITECTURE.md`, before writing code. The active implementation plan is the newest file in `docs/plans/`. Work through it task by task and tick the checkboxes as you go.

## Project in one line

Synthetic multilingual callers test a real-time voice agent over LiveKit. Calls are scored against rules compiled from the agent's own prompt, and prompt fixes are verified by re-running calls.

## Environment

- OS: Windows 11, PowerShell. Use PowerShell syntax in commands (`;` not `&&`, `Copy-Item` not `cp`).
- Python 3.12, managed with **uv**. Use `uv add <pkg>` and `uv run ...`. Never run `pip install` directly.
- Node 24 is available, but only for the dashboard milestone.
- Secrets live in `.env` (gitignored). `.env.example` lists every variable with no values.

## Stack decisions (don't change without asking)

| Concern | Choice |
|---|---|
| Voice runtime | `livekit-agents[google]~=1.8`: `AgentServer`, `@server.rtc_session(agent_name=...)`, `AgentSession`, `room_io.RoomOptions` |
| Realtime model | `google.realtime.RealtimeModel(model=settings.target_model, voice=...)`, default model `gemini-3.1-flash-live-preview` |
| Dispatch | Explicit dispatch: `api.LiveKitAPI().agent_dispatch.create_dispatch(api.CreateAgentDispatchRequest(agent_name=..., room=..., metadata=json))` |
| Judge / repair LLM | One function, `arena/llm.py::complete_json(prompt, schema)`. Model from `JUDGE_MODEL`. Must be a different, stronger model than the voice agent. |
| Config | `python-dotenv` plus a frozen dataclass. No pydantic-settings. |
| Persona files | TOML, read with stdlib `tomllib`. No PyYAML. |
| Storage (milestones 1–3) | Plain files in `runs/` (JSON and JSONL). No database until milestone 4. |
| Tests | `pytest`. Live tests (real LiveKit/Gemini calls) are marked `@pytest.mark.live` and skipped unless `RUN_LIVE=1`. |

## Known gotchas (verified against the LiveKit docs, Nov 2026)

1. **Agents can't hear other agents by default.** `RoomOptions.participant_kinds` defaults to SIP, STANDARD and CONNECTOR. Both of our agents must pass `participant_kinds=[rtc.ParticipantKind.PARTICIPANT_KIND_AGENT, rtc.ParticipantKind.PARTICIPANT_KIND_STANDARD, rtc.ParticipantKind.PARTICIPANT_KIND_SIP]`. Without this the call stays silent.
2. **The caller agent must accept only AGENT participants** (`participant_kinds=[...AGENT]`), so it links to the target agent and never to a human observer or the recorder.
3. **Who speaks first:** the target speaks first, by calling `session.generate_reply(...)` right after `session.start`. The caller's instructions say to wait for a greeting. If both speak first, they talk over each other.
4. **Silence detection:** the realtime model doesn't notice time passing. Use `AgentSession(user_away_timeout=...)` and react to `user_state_changed` when `new_state == "away"`.
5. **Gemini 3.1 Live:** no affective dialog, no proactivity, no asynchronous function calls (tool calls block). `thinking_config` uses `thinking_level` (default `"minimal"`); don't set `thinking_budget`.
6. **Use one unique room per call** (`va-<run_id>-<call_id>`) and delete it when the call ends. Reused rooms leak old agents.
7. **Timestamps:** both workers run on the same machine in milestones 1–3, so `time.time()` from both sides is comparable. Don't rely on this once workers run on different hosts; the milestone 2 recorder provides audio-based timing.
8. **Free-tier Gemini keys are rate-limited.** Keep the default concurrency at 2.
9. **Found in the M1 live runs (livekit-agents 1.8.12, google-genai 3.3, Windows):**
   - Pass `api_version="v1beta"` to `google.realtime.RealtimeModel`. The SDK default gets a WebSocket 404 for every Live model.
   - Pass `record=False` to `session.start`. LiveKit Cloud session recording crashes `livekit_ffi.dll` natively (0x80000003) once an agent has both incoming and outgoing audio.
   - Create workers with `AgentServer(initialize_process_timeout=60, num_idle_processes=1)`. A cold job start can exceed the 10-second default, and the timed-out spawn then runs the job anyway next to its retry.
   - The target needs an explicit `vad=inference.VAD(model="silero")`. With a realtime model the default VAD is dropped, Gemini reports caller speech only at the end of the turn, and the away timer fires mid-answer.
   - Debug native crashes with `$env:PYTHONFAULTHANDLER="1"` and the Windows Application event log.
10. If a LiveKit API name in the plan doesn't match the installed version, check `uv run python -c "import livekit.agents, inspect; ..."` or the docs at `https://docs.livekit.io/agents/`. Don't guess, and don't silently swap libraries.

## Coding rules

- Keep the smallest change that fully solves the task. No speculative options, plugin systems, or abstract base classes with a single implementation.
- Keep pure logic (persona instructions, transcript merging, metrics, rubric scoring, PII redaction) in plain functions with unit tests. Keep LiveKit and LLM I/O in thin modules around them.
- Type-hint public functions. Use dataclasses for records that are written to disk.
- Every file written to `runs/` must match the schemas in `docs/ARCHITECTURE.md`. If you change a schema, update that doc in the same commit.
- Comments should only explain *why*, and only when the code can't show it.
- Commit after every task with a conventional message (`feat:`, `fix:`, `test:`, `docs:`).

## Hard rules (ethics and safety)

- **Only test agents defined in this repo** (`prompts/`) or agents whose owner has given written permission. Never point the arena at a third-party production agent, phone number, or API.
- **Never place calls to real phone numbers.** There's no SIP or telephony in milestones 1–4.
- **Never copy third-party prompts, tokens, or code** into this repo. All prompts in `prompts/` are original.
- **Never commit secrets,** `.env`, audio recordings, or `runs/` output.
- Persona hidden facts are fictional. Use obviously fake PII in persona scripts (for example Aadhaar `1234 5678 9012`).

## Definition of done for any task

1. Tests for the task pass: `uv run pytest -q`.
2. Lint is clean: `uv run ruff check .` (add ruff as a dev dependency in task 1).
3. Any live behaviour the task claims was observed at least once. Note the run ID in the commit message.
4. Docs are updated if an interface or schema changed.
