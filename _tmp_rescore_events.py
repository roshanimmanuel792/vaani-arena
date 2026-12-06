"""Rebuild event metrics + metric verdicts for v4 after-run; rewrite repair_report_v4."""
import json
from pathlib import Path

from arena.config import load_settings
from arena.judge import Verdict, metric_verdict
from arena.metrics import call_metrics
from arena.orchestrator import write_json
from arena.repair import _rules_before_after, accept, subset_scorecard
from arena.rubric import compile_rubric
from arena.score import scorecard
from arena.transcript import Transcript, Turn

BASELINE = Path("runs/20261118-145304-fdf4")
V1_AFTER = Path("runs/20261204-024138-6b8d")
AFTER = Path("runs/20261205-000224-d71d")
HISTORY = Path("prompts/history/target_kavya.v4.md")


def main() -> None:
    settings = load_settings()
    rubric = compile_rubric(HISTORY.read_text(encoding="utf-8"), settings=settings)
    metric_rules = [r for r in rubric.rules if r.check == "metric"]
    for call_dir in sorted(p for p in AFTER.iterdir() if p.is_dir()):
        meta = json.loads((call_dir / "meta.json").read_text(encoding="utf-8"))
        if meta.get("status") == "error":
            continue
        tr = json.loads((call_dir / "transcript.json").read_text(encoding="utf-8"))
        fields = Turn.__dataclass_fields__
        turns = [Turn(**{k: u[k] for k in fields if k in u}) for u in tr["turns"]]
        t = Transcript(call_id=tr["call_id"], turns=turns, end_reason=tr.get("end_reason"))
        m = call_metrics(t, meta["started_at"], meta["ended_at"])
        write_json(call_dir / "metrics.json", m.to_dict())
        vpath = call_dir / "verdicts.json"
        raw = json.loads(vpath.read_text(encoding="utf-8"))
        by_id = {
            x["rule_id"]: Verdict(
                x["rule_id"], x["verdict"], x.get("evidence") or [], x.get("reason") or "")
            for x in raw
        }
        for r in metric_rules:
            by_id[r.id] = metric_verdict(r, m.to_dict())
        write_json(vpath, [v.to_dict() for v in by_id.values()])
    after = scorecard(AFTER, rubric)
    write_json(AFTER / "scorecard.json", after)
    before_full = json.loads((BASELINE / "scorecard.json").read_text(encoding="utf-8"))
    before_v1 = json.loads((V1_AFTER / "scorecard.json").read_text(encoding="utf-8"))
    subset_ids = [p.name for p in sorted(V1_AFTER.iterdir()) if p.is_dir()]
    before_orig = subset_scorecard(before_full, subset_ids)
    before_v1_s = subset_scorecard(before_v1, subset_ids)
    ok, reason = accept(before_v1_s, after, min_gain=5.0)
    cum = (after.get("run_score") or 0) - (before_orig.get("run_score") or 0)
    report = {
        "baseline_run_id": BASELINE.name,
        "attempt": 4,
        "accepted": ok,
        "reason": reason,
        "rescored_events": True,
        "demo_stretch_ok": cum >= 15,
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
    write_json(BASELINE / "repair_report_v4.json", report)
    print(json.dumps({k: report[k] for k in (
        "accepted", "reason", "demo_stretch_ok", "cumulative_gain_from_m2_subset",
        "before_score_v1_subset", "after_score", "calls_scored", "error_calls")}, indent=2))
    r12 = next(r for r in after["rules"] if r["rule_id"] == "R12")
    print("R12", r12.get("pass_rate"), "T1", next(r for r in after["rules"] if r["rule_id"] == "T1").get("pass_rate"))


if __name__ == "__main__":
    main()
