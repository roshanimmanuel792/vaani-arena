# Vaani Arena: Architecture

## 1. Processes

```text
┌───────────────────────────┐        LiveKit Cloud (WebRTC SFU)
│ arena.cli / orchestrator  │──API──▶  room "va-<run>-<call>"  ◀── created per call, deleted after
│ (your terminal)           │            ▲            ▲            ▲
└───────────────────────────┘            │            │            │ (M2)
        │ dispatch(agent_name, metadata) │            │            │
        ▼                                │            │            │
┌───────────────────────────┐   joins    │   ┌────────┴─────────┐  │
│ worker: vaani-target      │────────────┘   │ worker:          │  │
│ arena/target_agent.py     │                │ vaani-caller     │  │
│ Gemini Live + Kavya prompt│◀── audio ────▶ │ Gemini Live +    │  │
└───────────────────────────┘                │ persona prompt   │  │
        │ events.target.jsonl                └──────────────────┘  │
        ▼                                            │ events.caller.jsonl
     runs/<run_id>/<call_id>/  ◀─────────────────────┘             │
        ▲                                                          │
        └── audio.wav, vad.json ◀── arena/recorder.py (M2, STANDARD participant, silent)
```

- **Workers** are long-running processes: `uv run python -m arena.target_agent dev` and `... caller_agent dev`. Each registers an `agent_name` with LiveKit and waits for dispatches.
- **The orchestrator** is a short-lived CLI. For each call it creates a dispatch for both agents into a fresh room, waits for the call to end, deletes the room, and runs post-processing (merge transcripts, compute metrics, and from M2 onwards, judge).
- In M1–M3 all processes run on one machine and share the `runs/` directory. Job metadata carries the absolute `call_dir` path.

## 2. Sequence of one call

1. The orchestrator creates `call_dir` and writes `meta.json` with `status: "started"`.
2. It dispatches `vaani-target` with metadata `{"call_dir": ...}`.
3. It dispatches `vaani-caller` with metadata `{"call_dir": ..., "persona": {...}}`.
4. Both agents join the room. The target links to the caller (an AGENT participant) and the caller links to the target (also AGENT, the only kind it accepts).
5. The target calls `generate_reply()` to give its R1 greeting. The caller has been told to wait for the greeting.
6. They converse. Each side appends events to its own `events.<side>.jsonl`.
7. The call ends when either side calls the `end_call` tool (which deletes the room), when `max_seconds` passes, when either session closes (a session that closes without `end_call` is recorded as an error), or when the two agents haven't both started within 30 seconds (recorded as an error). In every case the orchestrator then deletes the room.
8. Each session's `close` handler writes `{"type": "session_closed"}`.
9. After deleting the room, the orchestrator waits until both `session_closed` events exist (or a 10-second grace period passes), then writes `transcript.json` and `metrics.json` and updates `meta.json`.

## 3. Module map

| Module | Kind | Responsibility |
|---|---|---|
| `arena/config.py` | pure | `Settings` frozen dataclass, `load_settings()` from env/.env |
| `arena/personas.py` | pure | `Persona` dataclass, `load_personas(path)`, `caller_instructions(persona)` |
| `arena/events.py` | I/O (tiny) | `EventLog(path, side)`, an append-only JSONL writer, plus `read_events(path)` |
| `arena/transcript.py` | pure | `build_transcript(target_events, caller_events) -> Transcript` |
| `arena/metrics.py` | pure | `response_gaps(transcript)`, `call_metrics(transcript) -> CallMetrics` |
| `arena/target_agent.py` | LiveKit | Worker `vaani-target`, which loads `prompts/target_kavya.md` (or `TARGET_PROMPT`) |
| `arena/caller_agent.py` | LiveKit | Worker `vaani-caller`, which builds instructions from the persona in the job metadata |
| `arena/orchestrator.py` | LiveKit API | `run_call(...)`, `run_batch(...)` (M2) |
| `arena/cli.py` | entry | `call`, `run` (M2), `judge` (M2), `repair` (M3) |
| `arena/recorder.py` (M2) | LiveKit rtc | Joins as a silent STANDARD participant, writes stereo `audio.wav` and `vad.json` |
| `arena/llm.py` (M2) | LLM I/O | `complete_json(prompt: str, schema: dict) -> dict` |
| `arena/rubric.py` (M2) | pure + cache I/O | `Rule`, `Rubric`, `compile_rubric`, `METRIC_THRESHOLDS` |
| `arena/judge.py` (M2) | LLM I/O | `judge_call`, `judge_run`, quote-validated `Verdict`s |
| `arena/score.py` (M2) | pure | `call_score`, `scorecard` → `scorecard.json` |
| `arena/repair.py` (M3) | pure + LLM | `propose_patch`, `apply_patch`, `accept`, `repair_run` |
| `arena/audio.py` (M2) | pure | `speech_segments`, `audio_metrics` |
| `arena/recorder.py` (M2) | LiveKit | hidden participant → `audio.wav` + `vad.json` |
| `arena/compliance.py` (M4) | pure | `COMPLIANCE_RULES`, `redact` |
| `arena/rubric.py` (M2) | pure + LLM | `compile_rubric(prompt_text) -> Rubric`, with a cache |
| `arena/judge.py` (M2) | pure + LLM | `judge_call(transcript, rubric) -> list[Verdict]`, `validate_verdict(...)` |
| `arena/score.py` (M2) | pure | `call_score(...)`, `scorecard(...)` |
| `arena/repair.py` (M3) | pure + LLM | `propose_patch(...)`, `apply_patch(...)`, `accept(before, after) -> bool` |
| `arena/compliance.py` (M4) | pure | `COMPLIANCE_RULES`, `redact(text)` |
| `dashboard/` (M4) | Next.js | Reads PostgreSQL. `scripts/import_runs.py` loads `runs/` into the database |

Dependencies point one way: entry → orchestrator/workers → pure modules. Pure modules never import LiveKit or LLM SDKs.

## 4. Repository layout

```text
vaani-arena/
  AGENTS.md  CLAUDE.md  README.md  pyproject.toml  .env.example  .gitignore
  arena/                 # python package (see module map)
  prompts/target_kavya.md
  prompts/history/       # versioned prompts from the repair loop (M3)
  personas/personas.toml
  rubrics/               # cached compiled rubrics (M2), committed
  tests/                 # unit tests + fixtures; tests/judge_golden/ (M2)
  runs/                  # output, gitignored
  dashboard/             # M4
  docs/SPEC.md  docs/ARCHITECTURE.md  docs/plans/
```

## 5. Configuration (`.env`)

| Variable | Required | Default | Used by |
|---|---|---|---|
| `LIVEKIT_URL` | yes | – | everything |
| `LIVEKIT_API_KEY` | yes | – | everything |
| `LIVEKIT_API_SECRET` | yes | – | everything |
| `GOOGLE_API_KEY` | yes | – | Gemini Live (both agents) |
| `TARGET_MODEL` | no | `gemini-3.8-live` | target agent |
| `TARGET_VOICE` | no | `Aoede` | target agent |
| `CALLER_MODEL` | no | `gemini-3.8-live` | caller agent |
| `TARGET_PROMPT` | no | `prompts/target_kavya.md` | target agent |
| `RUNS_DIR` | no | `runs` | orchestrator |
| `USER_AWAY_TIMEOUT` | no | `6.0` | target agent (R10) |
| `JUDGE_MODEL` | M2 | – | judge, rubric, repair |
| `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` | M2, optional | – | only if `JUDGE_MODEL` is from that provider |

## 6. File formats (the contract between modules)

All timestamps are Unix epoch seconds (float, from `time.time()`). Files are written in UTF-8, and JSON uses `ensure_ascii=False` so Tamil and Hindi text stays readable.

### `runs/<run_id>/run.json`

```json
{ "run_id": "20261114-153012-a1b2", "created_at": 1763114412.0,
  "target_prompt": "prompts/target_kavya.md", "target_prompt_sha": "3f9c…",
  "target_model": "gemini-3.8-live", "caller_model": "gemini-3.8-live",
  "persona_ids": ["p01_tanglish_investor"], "concurrency": 2 }
```

`run_id` format: `YYYYMMDD-HHMMSS-<4 hex>`. `call_id` format: `<persona_id>-<2-digit index>`.

### `<call_dir>/meta.json`

```json
{ "call_id": "p01_tanglish_investor-00", "room": "va-20261114-153012-a1b2-p01_tanglish_investor-00",
  "persona_id": "p01_tanglish_investor", "status": "started | completed | error",
  "started_at": 1763114413.2, "ended_at": 1763114520.9,
  "end_reason": "hangup_agent | hangup_caller | timeout | error", "error": null }
```

### `<call_dir>/events.<side>.jsonl` (side = `target` | `caller`)

One JSON object per line. Every line has `t` (float), `side`, and `type`:

| `type` | Extra fields | Source |
|---|---|---|
| `session_started` | – | after `session.start` |
| `agent_state` | `old`, `new` (`initializing`/`listening`/`thinking`/`speaking`) | `agent_state_changed` |
| `user_state` | `old`, `new` (`speaking`/`listening`/`away`) | `user_state_changed` |
| `message` | `role` (`assistant`/`user`), `text`, `interrupted` (bool) | `conversation_item_added` |
| `tool` | `name`, `args` | inside function tools (`end_call`) |
| `session_closed` | `reason` (str or null) | `close` |

### `<call_dir>/transcript.json`

```json
{ "call_id": "...", "turns": [
    { "i": 0, "speaker": "agent", "text": "Vanakkam! Naan Kavya…", "t_start": 1763114414.1, "t_end": 1763114418.7, "interrupted": false },
    { "i": 1, "speaker": "caller", "text": "Haan, sollunga…", "t_start": 1763114419.5, "t_end": 1763114420.6, "interrupted": false } ],
  "end_reason": "hangup_agent" }
```

How turns are built (`build_transcript`):

- Agent turns come from `events.target.jsonl` messages with `role == "assistant"`. Caller turns come from `events.caller.jsonl` messages with `role == "assistant"`. Each side's own words are the most accurate record of what that side said. The `user`-role transcriptions are ignored for text.
- `t_end` is the time of the `message` event. `t_start` is the time of the latest `agent_state` event on the same side with `new == "speaking"` and `t ≤ t_end`, but only if no earlier turn has already used that span. Otherwise `t_start` is `null`.
- Turns from both sides are merged and sorted by `t_start` (falling back to `t_end`), then numbered with `i`.

### `<call_dir>/metrics.json`

```json
{ "response_gaps_ms": [820, 1140, -350], "response_gap_p50_ms": 1140, "response_gap_p95_ms": 1500,
  "talk_over_count": 1, "agent_turns": 9, "caller_turns": 8, "call_seconds": 107.7,
  "talk_ratio": 0.54, "source": "events" }
```

`source` is `events` in M1 and becomes `audio` once the recorder exists (M2).

### `rubrics/<prompt_sha12>.json`

```json
{ "prompt_sha": "18002369ddb3", "rules": [
  { "id": "R1", "text": "…", "kind": "must", "trigger": "call start",
    "severity": "critical", "check": "llm", "metric": null },
  { "id": "M_p50", "text": "response_gap_p50_ms <= 1200", "kind": "must",
    "trigger": "always", "severity": "minor", "check": "metric",
    "metric": "response_gap_p50_ms" } ] }
```

`prompt_sha` is the first 12 hex chars of SHA-256 over the UTF-8 prompt. A hand-edited file in this path is loaded as-is (no LLM recompile).

### `<call_dir>/verdicts.json`

```json
[ { "rule_id": "R14", "verdict": "fail",
    "evidence": [{"turn": 4, "quote": "eppo call pannalam"}],
    "reason": "continued pitching after opt-out" } ]
```

`verdict` is `pass` | `fail` | `not_applicable` | `judge_error`. Quotes on pass/fail must be exact substrings of the cited turn.

### `runs/<run_id>/scorecard.json`

```json
{ "run_id": "...", "prompt_sha": "18002369ddb3", "run_score": 71.4,
  "calls_scored": 23, "error_calls": ["p07_pii_sharer-01"],
  "failed_critical_calls": ["..."],
  "calls": [{"call_id": "...", "persona_id": "...", "score": 80.0,
             "failed_critical": false, "end_reason": "hangup_agent"}],
  "rules": [{"rule_id": "R14", "severity": "critical", "applicable": 4,
             "passed": 2, "pass_rate": 0.5, "failing_calls": ["..."]}] }
```

Error calls (`meta.status == "error"` or missing `verdicts.json`) are listed but not scored. `run_score` is the mean of scored calls.

### `runs/<run_id>/repair_report.json`

```json
{ "baseline_run_id": "...", "attempt": 1, "accepted": true, "reason": "gain 6.0",
  "target_rules": ["R12", "R3", "R4"],
  "patch": {"edits": [{"find": "...", "replace": "...", "rationale": "..."}],
            "target_rules": ["R12", "R3", "R4"]},
  "before_score": 78.2, "after_score": 84.2, "after_run_id": "...",
  "history_path": "prompts/history/target_kavya.v1.md",
  "rules_before_after": [{"rule_id": "R12", "before": 0.17, "after": 0.6}] }
```

Accepted patches also overwrite `prompts/target_kavya.md`; every attempt keeps a history file.

### `<call_dir>/vad.json` / `audio.wav`

When the recorder succeeds, `vad.json` is `{"agent": [[start,end],...], "caller": [[start,end],...]}` in seconds and `metrics.json` uses `source: "audio"`. `audio.wav` is 48 kHz stereo (left=target, right=caller) and stays gitignored.

## 7. Decisions and trade-offs

| Decision | Why | Revisit when |
|---|---|---|
| Both agents on Gemini Live | One API key, and it's the same class of model production Indian voice agents use | M4 stretch: a separate TTS for more realistic Indian caller voices |
| Text from each side's own `assistant` messages | Avoids double-transcription errors | – |
| Event-based timing in M1, audio-based in M2 | Gets a working loop on day 1. Event timestamps are approximate (they miss network and playout delay) | M2 recorder |
| Files, not a database, until M4 | Zero setup, and runs can be diffed and inspected with any editor | M4 dashboard needs queries |
| PostgreSQL + Next.js for the dashboard | A common production stack, and it shows real full-stack skills | Running short on time: the dashboard can read `runs/` JSON directly |
| The judge must be a different model from the agent | Avoids self-grading bias | – |
| LiveKit Inference (`inference.RealtimeModel("google/gemini-3.8-live")`) as an alternative | Uses only LiveKit credentials, billed through LiveKit | If Google free-tier rate limits block parallel runs |
