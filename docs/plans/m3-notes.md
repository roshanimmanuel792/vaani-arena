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

## Follow-ups

- Optional second repair pass if you want to chase the demo ≥15 gain.
- Optional: restore `**Rn.**` markdown in the accepted prompt (new history version, no logic change).
- M2 Task 9 recorder still deferred.
