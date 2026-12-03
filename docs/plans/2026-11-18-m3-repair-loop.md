# M3: Repair Loop, Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `uv run python -m arena.cli repair 20261118-145304-fdf4` proposes up to 3 prompt patches, re-runs a focused call subset, and writes an accepted `repair_report.json` whose after-score beats the before-score by ≥ 5 with no ≥90% rule falling below 80%.

**Architecture:** Pure `arena/repair.py` owns patch propose/apply/accept. The CLI loads the baseline scorecard, picks the top 3 *promptable* failing rules (skip `check=="metric"`), asks `complete_json` for minimal find/replace edits, writes `prompts/history/target_kavya.vN.md`, re-runs failed-targeted + 30% random passers with a fixed seed via existing `run_batch`, then judges and scores. Accept/reject is pure.

**Tech Stack:** As in M1/M2. No new dependencies. Judge/repair model from `JUDGE_MODEL`.

**Spec:** `docs/SPEC.md` §2, §10, §11 M3. Input: `docs/plans/m2-notes.md`. Baseline run: `20261118-145304-fdf4`.

## Global Constraints

- Everything from M1/M2 still applies (UTF-8, `ensure_ascii=False`, PowerShell, live tests `@pytest.mark.live` + `RUN_LIVE=1`, no new deps without asking).
- Patch `find` strings must be exact substrings of the current prompt text; reject otherwise.
- Metric rules (M_*) are never patch targets; they may appear in the report as unchanged.
- Default re-run concurrency remains 2.
- Accept: `after.run_score - before.run_score >= 5` and every rule with `before.pass_rate >= 0.9` keeps `after.pass_rate >= 0.8` (treat `None` pass_rate as not in the guard set).
- At most 3 propose→re-run attempts per `repair` invocation.
- `TARGET_PROMPT` for re-runs points at the patched history file for that attempt; the live `prompts/target_kavya.md` is only replaced if a patch is accepted (copy accepted history → target, keep history file).

## Review Focus

1. **A `find` that is not an exact substring** must raise before any file write. Covered by `test_apply_patch_requires_exact_find`.
2. **Metric rules in the top-weighted list** must be skipped so the LLM is not asked to "fix latency". Covered by `test_top_failing_rules_skips_metrics`.
3. **Accept gate regressions.** A patch that gains 6 points but drops R1 from 1.0 to 0.7 must be rejected. Covered by `test_accept_rejects_regression`.
4. **Empty failure set.** If every promptable rule already passes, `repair` exits without calling the LLM. Covered by `test_repair_noop_when_no_promptable_fails`.
5. **Re-run subset size.** Failed-targeted ∪ 30% of passers, deterministic with seed. Covered by `test_repair_subset_is_deterministic`.

---

### Task 1: Patch types and apply

**Files:**
- Create: `arena/repair.py`, `tests/test_repair.py`
- Create: `prompts/history/.gitkeep`

**Interfaces:**
- `@dataclass(frozen=True) PromptEdit(find: str, replace: str, rationale: str)`
- `@dataclass(frozen=True) PromptPatch(edits: tuple[PromptEdit, ...], target_rules: tuple[str, ...])`
- `apply_patch(prompt_text: str, patch: PromptPatch) -> str`: apply edits in order; each `find` must occur exactly once; else `ValueError`.

- [ ] **Step 1: Write failing tests** `test_apply_patch_happy`, `test_apply_patch_requires_exact_find`, `test_apply_patch_rejects_ambiguous_find`.
- [ ] **Step 2: Run; confirm fail. Step 3: Implement. Step 4: pytest + ruff. Step 5: Commit.**

---

### Task 2: Rank failures and propose_patch

**Files:**
- Modify: `arena/repair.py`, `tests/test_repair.py`

**Interfaces:**
- `WEIGHTS` reuse from `arena.score` (critical=3, major=2, minor=1).
- `top_failing_rules(scorecard: dict, rubric: Rubric, *, n: int = 3) -> list[str]`: rank by `weight * (applicable - passed)` among rules with `check=="llm"` and `applicable > 0` and pass_rate < 1; return up to `n` rule ids.
- `propose_patch(prompt_text: str, scorecard: dict, rubric: Rubric, *, settings, complete=complete_json, target_rules: list[str] | None = None) -> PromptPatch`: LLM returns edits that only touch text supporting `target_rules` (default from `top_failing_rules`). Schema: `{edits: [{find, replace, rationale}], target_rules: [str]}`. Validate every `find` is an exact unique substring before returning.

- [ ] **Step 1: Tests** `test_top_failing_rules_skips_metrics`, `test_top_failing_rules_weights`, `test_propose_patch_validates_find` (fake complete).
- [ ] **Step 2–4: TDD. Step 5: Commit.**

---

### Task 3: Accept gate and report shape

**Files:**
- Modify: `arena/repair.py`, `tests/test_repair.py`, `docs/ARCHITECTURE.md` §6

**Interfaces:**
- `accept(before: dict, after: dict, *, min_gain: float = 5.0) -> tuple[bool, str]`: returns `(ok, reason)`.
- `repair_report(...)` dict schema (written later by the CLI):

```json
{ "baseline_run_id": "...", "attempt": 1, "accepted": true, "reason": "...",
  "target_rules": ["R12","R3","R4"], "patch": {"edits": [...]},
  "before_score": 78.2, "after_score": 84.0, "after_run_id": "...",
  "history_path": "prompts/history/target_kavya.v1.md",
  "rules_before_after": [{"rule_id": "R12", "before": 0.17, "after": 0.6}] }
```

- [ ] **Step 1: Tests** `test_accept_requires_gain`, `test_accept_rejects_regression`, `test_accept_ignores_null_pass_rate`.
- [ ] **Step 2–4: TDD. Add schema to ARCHITECTURE. Step 5: Commit.**

---

### Task 4: repair_subset, repair_run, CLI

**Files:**
- Modify: `arena/repair.py`, `arena/cli.py`, `arena/orchestrator.py` (only if a tiny helper is needed), `tests/test_repair.py`
- Create: `prompts/history/` writes at runtime

**Interfaces:**
- `repair_subset(scorecard: dict, target_rules: list[str], *, seed: int = 42, pass_fraction: float = 0.3) -> list[str]`: call_ids that failed any target rule, plus a deterministic sample of call_ids that failed none of them (`random.Random(seed)`).
- `async repair_run(settings, baseline_run_dir: Path, *, max_attempts: int = 3) -> dict`: loop propose → write history `target_kavya.v{N}.md` → run subset with `Settings` copy pointing `target_prompt` at that file → judge → scorecard → accept? break : next. Write `baseline_run_dir / repair_report.json` (last attempt; if accepted, also note which history became the new target).
- CLI: `repair <run_id>`.

Re-run mechanics: load personas for the subset call_ids from each call's `meta.json` / persona id via `load_pool`; call existing `run_batch` into a new `runs/<new_run_id>/`.

- [ ] **Step 1: Tests** `test_repair_subset_is_deterministic`, `test_repair_noop_when_no_promptable_fails` (fake propose not called).
- [ ] **Step 2–4: Implement CLI. Step 5: Commit.**

---

### Task 5: Live repair on the M2 baseline

**Files:**
- Modify: `prompts/target_kavya.md` only if a patch is accepted; always keep `prompts/history/…`
- Create: `docs/plans/m3-notes.md`

- [ ] **Step 1:** Both workers running.
- [ ] **Step 2:** `$env:JUDGE_MODEL="gemini-3.1-flash-lite"; uv run python -m arena.cli repair 20261118-145304-fdf4`
- [ ] **Step 3:** Read `repair_report.json`. If rejected thrice, tighten the propose prompt once and retry manually; record outcomes in `m3-notes.md`.
- [ ] **Step 4:** Commit accepted history (and updated target prompt if accepted) plus notes. Do not commit `runs/`.

---

## M3 exit checklist

- [ ] `uv run pytest -q` green; `uv run ruff check .` clean
- [ ] `arena repair 20261118-145304-fdf4` produced `repair_report.json` (accepted preferred; if not, notes explain why)
- [ ] `docs/plans/m3-notes.md` written
- [ ] Recorder (M2 Task 9) still optional / defer to later unless time remains
