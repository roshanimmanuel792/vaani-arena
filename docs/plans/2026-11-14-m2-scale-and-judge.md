# M2: Scale and Judge, Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `uv run python -m arena.cli run --n 24` runs 24 calls (two at a time), judges every call against a rubric compiled from Kavya's prompt, and writes `runs/<run_id>/scorecard.json`. The judge agrees with 6 hand-labelled transcripts on at least 90% of verdicts.

**Architecture:** The orchestrator gains `run_batch` (an `asyncio.Semaphore` around the existing `run_call`). One LLM function, `complete_json`, backs persona generation, rubric compilation and judging. The judge works on `transcript.json`. Scoring is pure. Audio-based timing comes from a hidden recorder participant plus an energy VAD, and it is the last task, because the done criterion doesn't depend on it.

**Tech Stack:** As in M1, plus `google-genai` (already installed as a dependency of `livekit-plugins-google`) for the judge, and stdlib `wave` with `numpy` (already installed) for audio. No new dependencies.

**Spec:** `docs/SPEC.md` §2, §6 (generated personas), §7, §8, §11 M2. `docs/ARCHITECTURE.md` §3 and §6. Input from M1: `docs/plans/m1-notes.md`.

## Global Constraints

- Everything from the M1 plan still applies: UTF-8 everywhere, `ensure_ascii=False`, PowerShell commands, live tests marked `live` and skipped unless `RUN_LIVE=1`, and no new dependencies without asking.
- The voice model stays `gemini-3.8-live`. `JUDGE_MODEL` must be a different model (SPEC §8). Suggested free-tier value: `gemini-3.8-flash`. It has no default: commands that need it raise `ConfigError("JUDGE_MODEL ...")`.
- Judge calls use temperature 0 and a JSON response schema (`types.GenerateContentConfig(response_mime_type="application/json", response_json_schema=schema, temperature=0)`, checked against the installed google-genai 3.3).
- Default concurrency is 2 (AGENTS.md gotcha 8, free-tier limits).
- Score weights are critical = 3, major = 2, minor = 1. `call_score = 100 × Σ(weight × passed) / Σ(weight over applicable rules)`.
- The metric thresholds come from SPEC §7: p50 ≤ 1200, p95 ≤ 2500, talk_over_count = 0, talk_ratio between 0.35 and 0.65.
- Every new file in `runs/` and `rubrics/` gets its schema added to ARCHITECTURE §6 in the same commit.

## Review Focus

1. **Judge quotes that aren't exact substrings.** Tamil script, extra whitespace, or quotes taken from the wrong turn must fail validation, be re-asked once, then be recorded as `judge_error`, never silently accepted. Covered by `test_validate_verdict_rejects_non_substring` and `test_judge_reasks_once_then_judge_error` in Task 6.
2. **Gemini free-tier 429 errors while judging 24 calls.** `complete_json` must back off and retry instead of failing the run. Covered by `test_complete_json_retries_on_429` in Task 3.
3. **One failed call in a batch.** It must not stop the run, and the scorecard must list it as an error call, not score it. Covered by `test_run_batch_survives_one_failed_call` (Task 2) and `test_scorecard_excludes_error_calls` (Task 7).
4. **A call where every rule is `not_applicable`.** `call_score` must be `None`, not a `ZeroDivisionError`. Covered by `test_call_score_no_applicable_rules` in Task 7.
5. **A hand-edited rubric file.** It must take precedence over recompiling (SPEC §8). Covered by `test_edited_rubric_takes_precedence` in Task 5.

---

### Task 1: Caller fixes from M1

**Files:**
- Modify: `arena/personas.py`, `arena/caller_agent.py`
- Test: `tests/test_personas.py`

**Interfaces:**
- Produces: the `caller_instructions` hang-up rule changes, a `stay_silent` tool on the caller for `goes_silent` personas, and a timer-driven interruption for `interrupts` personas.

Why: on `gemini-3.8-live` the caller hung up before Kavya's summary (R12 was never exercised), `interrupts` never caused a real barge-in, and `goes_silent` was only approximated with "hmm..." in M1.

- [ ] **Step 1: Write the failing tests**

```python
def test_caller_hangs_up_only_after_goodbye():
    text = caller_instructions(load_personas(SEED)["p01_tanglish_investor"])
    assert "Only call the end_call tool after the agent has said goodbye" in text
    assert "when your goal is met" not in text

def test_goes_silent_line_uses_tool():
    assert "stay_silent" in BEHAVIOUR_LINES["goes_silent"]
```

- [ ] **Step 2: Run them and confirm they fail:** `uv run pytest tests/test_personas.py -q`

- [ ] **Step 3: Implement**

- The last rule becomes: "Only call the end_call tool after the agent has said goodbye, or after you asked them to stop calling or call later and they agreed. Say a short goodbye first."
- `BEHAVIOUR_LINES["goes_silent"]`: "Twice, right after the agent asks a question, do not answer: call the stay_silent tool instead, and say nothing until the agent speaks again."
- `caller_agent.py`:
  - Add a `CallerAgent(ArenaAgent)` with `@function_tool async def stay_silent(self, context) -> None` that logs `tool{name: "stay_silent"}`. Verify live that returning `None` produces no follow-up speech; if it does, return the string `"(silent)"` and ledger the ruling.
  - Pass `vad=inference.VAD(model="silero")` on the caller session too (same reason as the target in AGENTS.md gotcha 9).
  - For personas with `interrupts`: when `user_state_changed` goes to `"speaking"`, schedule a check after 2.0 s. If the target is still speaking and fewer than 3 interruptions have happened, call `session.generate_reply(instructions="Cut in now with a short impatient question; don't wait for them to finish.")` and log `tool{name: "interrupt"}`.

- [ ] **Step 4: Run the unit tests:** `uv run pytest -q`. Expected: all pass.
- [ ] **Step 5: Live check:** run `p04_tamil_elderly` and `p05_interrupter` through `arena.cli call`. Expected:
  - p04's caller log has 2 `stay_silent` tool events, and the target's log has `user_state` → `away` followed by an agent turn within 3 s.
  - p05's target transcript has at least one turn with `interrupted: true`.
  - p01 ends with `hangup_agent` after a summary turn.
- [ ] **Step 6: Commit:** `git add -A; git commit -m "feat: caller waits for goodbye, real silence and real interruptions (runs <ids>)"`

---

### Task 2: Batch runs

**Files:**
- Modify: `arena/orchestrator.py`, `arena/cli.py`, `arena/agent_base.py`
- Test: `tests/test_orchestrator.py`

**Interfaces:**
- Consumes: `run_call` (M1).
- Produces:
  - `pick_personas(pool: list[Persona], n: int) -> list[tuple[Persona, int]]`: cycles through the pool in order. The int is that persona's 0-based repeat index, used for `call_id = f"{persona.id}-{index:02d}"`.
  - `async run_batch(settings: Settings, picks: list[tuple[Persona, int]], run_dir: Path, concurrency: int = 2) -> list[Path]`.
  - CLI `run --n N [--concurrency 2] [--personas-file ...]`, which writes `run.json` with every persona ID and the concurrency, then prints one summary line per call.

- [ ] **Step 1: Write the failing tests**

```python
def test_pick_personas_cycles_with_indexes():
    a, b = persona(1), dataclasses.replace(persona(1), id="p98")
    assert [(p.id, i) for p, i in pick_personas([a, b], 5)] == \
        [("p99", 0), ("p98", 0), ("p99", 1), ("p98", 1), ("p99", 2)]

def test_run_batch_respects_concurrency(tmp_path, monkeypatch): ...
    # monkeypatch orchestrator.run_call with a fake that tracks max simultaneous calls; 5 picks, concurrency 2 -> max == 2

def test_run_batch_survives_one_failed_call(tmp_path, monkeypatch): ...
    # the fake raises for the 2nd pick; run_batch returns the other 4 dirs and does not raise
```

- [ ] **Step 2: Run them and confirm they fail.**
- [ ] **Step 3: Implement.** `run_batch` uses `asyncio.Semaphore(concurrency)` and `asyncio.gather(..., return_exceptions=True)`, logs each exception, and returns only the successful paths. Set `num_idle_processes=2` in `new_server()` so a second concurrent call doesn't cold-start.
- [ ] **Step 4: Run** `uv run pytest -q`. Expected: all pass.
- [ ] **Step 5: Live check:** `uv run python -m arena.cli run --n 4`. Expected: 4 call directories, each with `transcript.json`, and no `livekit_ffi` crash in either worker log.
- [ ] **Step 6: Commit.**

---

### Task 3: `complete_json`

**Files:**
- Create: `arena/llm.py`
- Modify: `arena/config.py` (add `judge_model: str | None` from `JUDGE_MODEL`, default `None`)
- Test: `tests/test_llm.py`, `tests/test_config.py`

**Interfaces:**
- Produces: `complete_json(prompt: str, schema: dict, *, settings: Settings, client=None, max_retries: int = 4) -> dict`. It raises `ConfigError` if `settings.judge_model` is `None`. `client` is an injectable `genai.Client` for tests.

- [ ] **Step 1: Write the failing tests:**
  - `test_complete_json_parses_response`: the fake client returns `.text = '{"a": 1}'`, and the result is `{"a": 1}`.
  - `test_complete_json_retries_on_429`: the fake raises `genai.errors.ClientError` with code 429 twice, then succeeds. Monkeypatch `time.sleep` to a no-op and assert 3 calls were made.
  - `test_complete_json_requires_judge_model`: raises `ConfigError` mentioning `JUDGE_MODEL`.
  - `test_judge_model_from_env`: covers `Settings.judge_model`.
- [ ] **Step 2: Run them and confirm they fail.**
- [ ] **Step 3: Implement** with `client.models.generate_content(model=settings.judge_model, contents=prompt, config=<Global Constraints config>)`. Back off exponentially (2, 4, 8, 16 s) on 429 and 503 only.
- [ ] **Step 4: Run** `uv run pytest -q`.
- [ ] **Step 5: Live check:** with `JUDGE_MODEL=gemini-3.8-flash` in `.env`, run `uv run python -c "from arena.llm import complete_json; from arena.config import load_settings; print(complete_json('Return {\"ok\": true}', {'type':'object','properties':{'ok':{'type':'boolean'}}}, settings=load_settings()))"`. Expected: `{'ok': True}`. If that model isn't on the free tier, choose another free text model and record the choice in `Task.md`.
- [ ] **Step 6: Commit.**

---

### Task 4: Generated personas

**Files:**
- Modify: `arena/personas.py`, `arena/cli.py`
- Create: `personas/generated.json` (committed, produced by the live step)
- Test: `tests/test_personas.py`

**Interfaces:**
- Consumes: `complete_json` (Task 3), `Persona`, `_validate`.
- Produces:
  - `generate_personas(seeds: list[Persona], n: int, *, settings: Settings, complete=complete_json) -> list[Persona]`: one variation per seed, cycling, with IDs `g<NN>_<seed id without its pNN_ prefix>` (for example `g01_tanglish_investor`). Same language and behaviours as the seed; new name, temperament wording and fictional facts; validated with the existing rules.
  - `load_pool(seed_path: Path, generated_path: Path) -> list[Persona]`: seeds, then generated personas if the file exists.
  - CLI `personas --generate N`, which writes `personas/generated.json` as a JSON list of `Persona.to_dict()`.
  - `run` uses `load_pool`.

- [ ] **Step 1: Write the failing tests**, with a fake `complete` returning canned dicts:
  - `test_generate_personas_ids_and_inheritance`: the IDs, and that `language` and `behaviours` match the seed.
  - `test_generate_personas_rejects_invalid`: the fake returns `voice="Aoede"`, so a `ValueError` is raised.
  - `test_load_pool_without_generated_file`: returns the 12 seeds.
- [ ] **Step 2: Run them and confirm they fail.** **Step 3: Implement.** **Step 4: Run** `uv run pytest -q`.
- [ ] **Step 5: Live:** `uv run python -m arena.cli personas --generate 12`, then read `personas/generated.json`. The facts must be fictional, and any Aadhaar number must be the fake one.
- [ ] **Step 6: Commit** (including `personas/generated.json`).

---

### Task 5: Rubric compiler

**Files:**
- Create: `arena/rubric.py`, `rubrics/<sha12>.json` (committed after you review it)
- Modify: `arena/cli.py`, `docs/ARCHITECTURE.md` §6
- Test: `tests/test_rubric.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) Rule(id: str, text: str, kind: Literal["must","must_not","order","conditional"], trigger: str, severity: Literal["critical","major","minor"], check: Literal["llm","metric"], metric: str | None = None)`
  - `@dataclass Rubric(prompt_sha: str, rules: list[Rule])` with `to_dict()` and `from_dict()`.
  - `METRIC_THRESHOLDS: dict[str, Callable[[float], bool]]`, holding the four SPEC §7 checks (`response_gap_p50_ms` ≤ 1200, `response_gap_p95_ms` ≤ 2500, `talk_over_count` == 0, 0.35 ≤ `talk_ratio` ≤ 0.65).
  - `prompt_sha(text: str) -> str`: the first 12 hex characters of SHA-256 over the UTF-8 bytes.
  - `compile_rubric(prompt_text: str, *, settings: Settings, cache_dir: Path = Path("rubrics"), complete=complete_json) -> Rubric`: if `cache_dir / f"{sha}.json"` exists, load it without calling the LLM. Otherwise compile, validate and write it.
  - CLI `rubric`: compiles or loads the rubric and prints one line per rule.
- Validation (raise `ValueError`): unique IDs; each `kind`, `severity` and `check` in its allowed set; `check == "metric"` requires a `metric` in `METRIC_THRESHOLDS` (Task 6). Rule IDs keep the prompt's `R1`–`R14` where a rule maps to one.

- [ ] **Step 1: Write the failing tests:** `test_prompt_sha_is_12_hex`; `test_compile_writes_cache` (fake `complete`, file created, fake called once); `test_edited_rubric_takes_precedence` (pre-write a cache file with one rule; the fake must not be called and the result has that one rule); `test_rubric_rejects_unknown_metric`.
- [ ] **Step 2: Run them and confirm they fail.** **Step 3: Implement.** The compile prompt asks for every testable instruction in the prompt, plus four timing rules with `check: "metric"` (`response_gap_p50_ms`, `response_gap_p95_ms`, `talk_over_count`, `talk_ratio`), all severity `minor`. **Step 4: Run** `uv run pytest -q`.
- [ ] **Step 5: Live:** `uv run python -m arena.cli rubric`. **You review `rubrics/<sha>.json` by hand** (rule text, severities, triggers) and edit it if needed before committing. Add the rubric schema to ARCHITECTURE §6.
- [ ] **Step 6: Commit.**

---

### Task 6: Judge

**Files:**
- Create: `arena/judge.py`
- Modify: `arena/cli.py`, `docs/ARCHITECTURE.md` §6
- Test: `tests/test_judge.py`

**Interfaces:**
- Consumes: `Rubric`, `Rule`, `METRIC_THRESHOLDS` (Task 5); `complete_json` (Task 3); the `transcript.json` and `metrics.json` formats (M1).
- Produces:
  - `@dataclass Verdict(rule_id: str, verdict: Literal["pass","fail","not_applicable","judge_error"], evidence: list[dict], reason: str)`, where `evidence` items look like `{"turn": int, "quote": str}`.
  - `validate_verdict(v: dict, transcript: dict) -> str | None`: returns an error message or `None`. `pass` and `fail` need at least one evidence item, each `turn` must exist, and each `quote` must be an exact substring of that turn's `text`.
  - `metric_verdict(rule: Rule, metrics: dict) -> Verdict`: `not_applicable` when the metric value is `None`.
  - `judge_call(transcript: dict, metrics: dict, rubric: Rubric, *, settings: Settings, complete=complete_json) -> list[Verdict]`: one LLM request covering all `llm` rules. Any verdict that fails validation is re-asked once, in a single follow-up request listing the errors. If it still fails, it becomes `judge_error`.
  - `judge_run(run_dir: Path, rubric: Rubric, *, settings: Settings) -> None`: writes `verdicts.json` (a list of `Verdict`) into each call directory that has a `transcript.json`.
  - CLI `judge <run_id>`.
- The judge prompt must say:
  - Caller lines may appear in Tamil or Devanagari script even when spoken as Tanglish or Hinglish, so judge the language rules on vocabulary, not on script.
  - Quotes must be copied character for character from the turn's text.
  - Use `not_applicable` when the rule's trigger never happened.
  - Judge only the agent's turns against the rules.

- [ ] **Step 1: Write the failing tests:** `test_validate_verdict_accepts_exact_quote`; `test_validate_verdict_rejects_non_substring` (cases: Tamil-script quote not in the text, a quote from the wrong turn, missing evidence on a `fail`); `test_metric_verdict_thresholds` (p50 = 1200 passes, 1201 fails; talk_ratio 0.34 fails; `None` gives `not_applicable`); `test_judge_reasks_once_then_judge_error` (the fake `complete` returns a bad quote twice: assert 2 calls and `judge_error`); `test_judge_call_merges_metric_rules`.
- [ ] **Step 2: Run them and confirm they fail.** **Step 3: Implement.** **Step 4: Run** `uv run pytest -q`.
- [ ] **Step 5: Live:** `uv run python -m arena.cli judge 20261114-141400-3e27` (the p10 run on 3.8). Expected: R14 is `fail`, quoting Kavya's "eppo call pannalam" turn. Add the `verdicts.json` schema to ARCHITECTURE §6.
- [ ] **Step 6: Commit.**

---

### Task 7: Score and scorecard

**Files:**
- Create: `arena/score.py`
- Modify: `arena/cli.py` (`run` runs judge and scorecard after the batch), `docs/ARCHITECTURE.md` §6
- Test: `tests/test_score.py`

**Interfaces:**
- Consumes: `Verdict`, `Rubric`.
- Produces:
  - `WEIGHTS = {"critical": 3, "major": 2, "minor": 1}`
  - `call_score(verdicts: list[Verdict], rubric: Rubric) -> tuple[float | None, bool]`: returns `(score, failed_critical)`. `not_applicable` and `judge_error` are excluded from the denominator. The score is rounded to 1 decimal place.
  - `scorecard(run_dir: Path, rubric: Rubric) -> dict`, written as `scorecard.json`:

```json
{ "run_id": "...", "prompt_sha": "...", "run_score": 71.4, "calls_scored": 23, "error_calls": ["p07_pii_sharer-01"],
  "failed_critical_calls": ["..."],
  "calls": [{"call_id": "...", "persona_id": "...", "score": 80.0, "failed_critical": false, "end_reason": "hangup_agent"}],
  "rules": [{"rule_id": "R14", "severity": "critical", "applicable": 4, "passed": 2, "pass_rate": 0.5, "failing_calls": ["..."]}] }
```

  - An error call is one whose `meta.status == "error"` or that has no `verdicts.json`. `run_score` is the mean over scored calls, or `None` if there are none.

- [ ] **Step 1: Write the failing tests:** `test_call_score_weights` (critical pass plus minor fail gives `75.0`); `test_call_score_no_applicable_rules` gives `(None, False)`; `test_failed_critical_flag`; `test_scorecard_excludes_error_calls`; `test_rule_pass_rates`.
- [ ] **Step 2: Run them and confirm they fail.** **Step 3: Implement.** **Step 4: Run** `uv run pytest -q`.
- [ ] **Step 5: Live, the M2 done criterion:** start both workers, then `uv run python -m arena.cli run --n 24`. Expected: `scorecard.json` with 24 calls (any error calls listed), and the run score and the worst 3 rules printed. Add the scorecard schema to ARCHITECTURE §6.
- [ ] **Step 6: Commit** with the run ID.

---

### Task 8: Judge golden set

**Files:**
- Create: `tests/judge_golden/<name>/transcript.json`, `metrics.json`, `labels.json` (6 cases), `tests/test_judge_golden.py`
- Modify: `arena/judge.py` (add `agreement`)

**Interfaces:**
- Produces: `agreement(verdicts: list[Verdict], labels: dict[str, str]) -> float`, the fraction of labelled rule IDs where `verdict == label`. `labels.json` maps `{rule_id: "pass" | "fail" | "not_applicable"}`.

- [ ] **Step 1: Pick 6 transcripts** from the M1 and M2 runs so the set includes at least one clear fail each of R3, R7, R12, R13 and R14, plus one clean call (M1 notes list candidates). Copy `transcript.json` and `metrics.json`.
- [ ] **Step 2: Draft `labels.json`** for every rule in the reviewed rubric. **You review and correct every label by hand**: the golden set is only as good as these labels. The implementer must not use judge output as labels.
- [ ] **Step 3: Unit test** `test_agreement`: 3 of 4 labels match gives `0.75`, and rules missing from labels are ignored.
- [ ] **Step 4: Live test** `test_judge_agrees_with_golden_set` (`@pytest.mark.live`): judges all 6 cases and asserts mean agreement ≥ 0.9. Run it with `$env:RUN_LIVE="1"; uv run pytest -m live -q -s tests/test_judge_golden.py`. If it's below 0.9, improve the judge prompt (not the labels) and record what changed.
- [ ] **Step 5: Commit.**

---

### Task 9: Recorder and audio timing (cut to M3 if time runs short)

**Files:**
- Create: `arena/audio.py` (pure), `arena/recorder.py` (LiveKit)
- Modify: `arena/orchestrator.py` (start the recorder per call; recompute metrics from audio when `vad.json` exists), `docs/ARCHITECTURE.md` §6
- Test: `tests/test_audio.py`

**Interfaces:**
- Produces:
  - `speech_segments(samples: np.ndarray, sample_rate: int, frame_ms: int = 20, threshold_db: float = -40.0, min_speech_ms: int = 200, hangover_ms: int = 300) -> list[tuple[float, float]]`, returning segment start and end in seconds.
  - `audio_metrics(agent_segs, caller_segs, started_at: float, ended_at: float) -> CallMetrics` with `source="audio"`. It uses the same gap and talk-over definitions as `metrics.py`, where an agent segment that starts while or after a caller segment ends counts as the response.
  - `async record_call(settings, room: str, call_dir: Path, stop: asyncio.Event) -> None`: joins with a token granting `room_join`, `hidden=True` and `can_publish=False`. The hidden grant is required because the target accepts STANDARD participants and would otherwise link to the recorder. It writes 48 kHz stereo `audio.wav` (left = target, right = caller, matched by agent dispatch name in participant attributes or join order) and `vad.json` (`{"agent": [[s,e],...], "caller": [[s,e],...]}`).
- `audio.wav` stays gitignored. Avoid `rtc.AudioResampler` (it crashed `livekit_ffi.dll` in M1); keep frames at their native rate.

- [ ] **Step 1: Write the failing tests:** `test_speech_segments_finds_tone_bursts` (synthetic: 1 s silence, 0.5 s tone, 1 s silence gives one segment of about (1.0, 1.5) within 0.05 s); `test_speech_segments_ignores_short_clicks` (a 50 ms burst gives none); `test_audio_metrics_gap`.
- [ ] **Step 2: Run them and confirm they fail.** **Step 3: Implement.** **Step 4: Run** `uv run pytest -q`.
- [ ] **Step 5: Live:** one `arena.cli call`. Expected: `audio.wav` plays both voices, `metrics.json` has `source: "audio"`, and you note how its gaps compare with the event-based ones in `docs/plans/m2-notes.md`.
- [ ] **Step 6: Commit.**

---

## M2 exit checklist

- [ ] `uv run pytest -q` is green and `uv run ruff check .` is clean
- [ ] `arena run --n 24` produces `scorecard.json` (note the run ID)
- [ ] The golden-set live test passes (≥ 90% agreement)
- [ ] `rubrics/<sha>.json` and the golden labels have been reviewed by you
- [ ] `docs/plans/m2-notes.md` lists the worst-scoring rules: the input for the M3 repair loop
