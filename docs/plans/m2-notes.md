# M2 notes (input for M3)

**Baseline run:** `20261118-145304-fdf4`  
**Score:** `run_score=78.2` · 24/24 scored · 0 error calls · 10 failed-critical  
**Judge model:** `gemini-3.1-flash-lite` (3.8-flash / 3.6-flash hit 503 / free-tier daily quota during M2)  
**Rubric:** `rubrics/18002369ddb3.json` (hand-authored; prompt_sha of `prompts/target_kavya.md`)

## Worst rules (weighted failure = severity weight × fail count)

| Rank | Rule | Sev | App | Pass rate | Weighted fails | Notes for repair |
|---|---|---|---|---|---|---|
| 1 | **R12** Closing / summary | critical | 12 | 0.17 | 30 | Wrong or missing summary; often hangup before close. Highest-value prompt fix. |
| 2 | **M_p50** gap ≤ 1200 ms | minor | 23 | 0.09 | 21 | Metric — prompt patch cannot fix latency. Exclude from `propose_patch` targets; report only. |
| 3 | **R3** Language match | major | 23 | 0.57 | 20 | Switches to English while caller stays Tanglish/Tamil. |
| 4 | M_ratio | minor | 24 | 0.50 | 12 | Metric — exclude from patch targets. |
| 5 | R4 | major | 15 | 0.60 | 12 | Question order / one-per-turn slips under pressure. |

**Top 3 promptable targets for M3:** R12, R3, R4.

## Rules already ≥ 90% (must not regress below 80%)

R1, R2, R7, R10, R11, R13, R14, M_talkover (all 100% where applicable). R8 never applicable in this run.

## Other M2 findings

- Caller hang-up-before-goodbye was fixed in M2 Task 1; R12 still fails on content (wrong purpose in summary, incomplete close).
- Golden-set mean agreement ≈ 0.93 with hand labels (`tests/judge_golden/`).
- Task 9 recorder shipped: hidden `arena-recorder` writes stereo `audio.wav` + `vad.json` (verified 18/18 on `20261204-233555-6c96`). Scorecard still uses **event** metrics; when vad exists, `metrics.audio.json` is written for calibration (raw energy VAD p50 was ~3× event p50 and unfairly tanked T1/T2 vs the M2 baseline).
- Free-tier `complete_json` needs `api_version=v1beta` for JSON schema mode.

## M3 accept bar (SPEC §10 / §2)

Accept a patch only if re-run score improves by ≥ 5 points (demo stretch: ≥ 15) and no rule that was ≥ 90% pass rate drops below 80%.
