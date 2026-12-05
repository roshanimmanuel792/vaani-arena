# M3 notes

**Baseline:** `20261118-145304-fdf4` (full-run score 78.2)  
**Repair attempt 1 after-run:** `20261204-024138-6b8d` (18-call subset)  
**History:** `prompts/history/target_kavya.v1.md` → **accepted** into `prompts/target_kavya.md`

## Accept gate

| | Score |
|---|---|
| Before (same 18 call_ids) | 74.5 |
| After | 82.7 |
| Gain | **+8.2** (≥ 5 required; demo stretch ≥ 15 not hit) |

`accepted: true`, reason `gain 8.2`. No ≥90% rule fell below 80% on the after subset.

## What changed

Targets were promptable worst rules **R12, R3, R4** (metrics skipped). The LLM patch:

- **R3** — shorter “match caller language within one turn” wording.
- **R4** — compressed the five questions onto one line; kept skip-already-answered.
- **R12** — “one-sentence summary of their requirements” + confirm callback time.

Side effect: the model dropped markdown `**` bold around those rule headers. Behavioural text is what matters for the voice agent; cosmetic bold can be restored later without changing meaning.

## Process notes

- First live `arena repair` was interrupted after `run_batch` (all 18 transcripts present, no verdicts). Resumed by judging/scoring that after-run and writing `repair_report.json`.
- Patch `find` validation needed coerce-ignore-`**` because Gemini often omits markdown bold in find strings.
- Accept compares **subset-fair** scores (`subset_scorecard`), not full-run 24 vs subset 18.

## Attempt 3 (rejected)

**After-run:** `20261204-233555-6c96` · history `target_kavya.v3.md` (R12-only hand patch)  
**Gate vs v1 subset 82.7:** after **70.9** · gain **−11.8** · `accepted: false`  
**Cumulative vs M2 subset 74.5:** **−3.6** · `demo_stretch_ok: false`  
3 error calls (`g04`, `g08`, `g09` — session/DNS flakiness). R12 pass rate worsened (0.5 → 0.33). Prompt left at v1.

## Attempt 4 (rejected)

**After-run:** `20261205-000224-d71d` · `target_kavya.v4.md`  
7 join-timeout errors; raw audio metrics first scored 76.4; **event-rescored 80.7** vs v1 82.7 (−2.0). R12 fell to 0.1 (patch too strict). Prompt still v1.

## Attempt 5 (rejected — fair hand rubric)

**After-run:** `20261205-002323-5fb1` · `target_kavya.v5.md` · 18/18 scored · 0 errors  
First score used a freshly LLM-compiled rubric (M*/C*, R12 critical) and falsely looked like 89.5 / +15. **Fair re-judge** with hand rubric (T1–T4, same severities as v1, C* stripped):

| | Score |
|---|---|
| Before (v1 subset) | 82.7 |
| After (fair) | **85.1** |
| Gain vs v1 | **+2.4** (< 5 → rejected) |
| Cumulative vs M2 subset 74.5 | **+10.6** (`demo_stretch_ok: false`) |

R12 still 0.5. `prompts/target_kavya.md` remains **v1**. Hand cache `rubrics/b8cf1a2fc266.json` kept for the v5 prompt sha.

## Demo stretch status

Accepted repair is still attempt 1 only (**+8.2**). Best fair cumulative after attempt 5 is **+10.6**, short of ≥15.
