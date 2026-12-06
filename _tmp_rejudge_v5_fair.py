"""Re-judge v5 after-run with hand rubric (T* not M*/C*) for fair accept vs v1."""
import json
from pathlib import Path

from arena.config import load_settings
from arena.judge import judge_run
from arena.orchestrator import write_json
from arena.repair import _rules_before_after, accept, subset_scorecard
from arena.rubric import Rubric, compile_rubric
from arena.score import scorecard

BASELINE = Path("runs/20261118-145304-fdf4")
V1_AFTER = Path("runs/20261204-024138-6b8d")
AFTER = Path("runs/20261205-002323-5fb1")
HISTORY = Path("prompts/history/target_kavya.v5.md")


def main() -> None:
    settings = load_settings()
    # compile_rubric loads hand cache then appends C*; strip C* for fair compare to v1 82.7
    rubric = compile_rubric(HISTORY.read_text(encoding="utf-8"), settings=settings)
    rubric = Rubric(prompt_sha=rubric.prompt_sha, rules=[r for r in rubric.rules if not r.id.startswith("C")])
    print("rules", [r.id for r in rubric.rules], flush=True)
    judge_run(AFTER, rubric, settings=settings)
    after = scorecard(AFTER, rubric)
    write_json(AFTER / "scorecard.json", after)
    before_full = json.loads((BASELINE / "scorecard.json").read_text(encoding="utf-8"))
    before_v1 = json.loads((V1_AFTER / "scorecard.json").read_text(encoding="utf-8"))
    subset_ids = [p.name for p in sorted(V1_AFTER.iterdir()) if p.is_dir()]
    before_orig = subset_scorecard(before_full, subset_ids)
    before_v1_s = subset_scorecard(before_v1, subset_ids)
    ok, reason = accept(before_v1_s, after, min_gain=5.0)
    cum = (after.get("run_score") or 0) - (before_orig.get("run_score") or 0)
    # also vs original M2 with ≥15 stretch on this fair score
    ok_demo = cum >= 15
    report = {
        "baseline_run_id": BASELINE.name,
        "attempt": 5,
        "accepted": ok,
        "reason": reason,
        "fair_hand_rubric": True,
        "demo_stretch_ok": ok_demo,
        "cumulative_gain_from_m2_subset": round(cum, 1),
        "before_score_orig_subset": before_orig.get("run_score"),
        "before_score_v1_subset": before_v1_s.get("run_score"),
        "after_score": after.get("run_score"),
        "after_run_id": AFTER.name,
        "history_path": HISTORY.as_posix(),
        "error_calls": after.get("error_calls"),
        "calls_scored": after.get("calls_scored"),
        "rules_before_after": _rules_before_after(before_v1, after),
    }
    write_json(BASELINE / "repair_report_v5.json", report)
    if ok:
        Path("prompts/target_kavya.md").write_text(HISTORY.read_text(encoding="utf-8"), encoding="utf-8")
        print("ACCEPTED v5 fair", flush=True)
    else:
        # revert target to v1 if we had written v5 under inflated score
        v1 = Path("prompts/history/target_kavya.v1.md").read_text(encoding="utf-8")
        Path("prompts/target_kavya.md").write_text(v1, encoding="utf-8")
        print("REJECTED v5 fair — restored target to v1", flush=True)
    print(json.dumps({k: report[k] for k in (
        "accepted", "reason", "demo_stretch_ok", "cumulative_gain_from_m2_subset",
        "before_score_v1_subset", "after_score", "calls_scored")}, indent=2), flush=True)
    for rid in ("R12", "R3", "T1", "T4"):
        row = next((r for r in after["rules"] if r["rule_id"] == rid), None)
        print(rid, None if row is None else row.get("pass_rate"), flush=True)


if __name__ == "__main__":
    main()
