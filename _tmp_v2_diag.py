import json
from pathlib import Path

c = json.loads(Path("runs/20261204-122327-3349/scorecard.json").read_text(encoding="utf-8"))
print("score", c["run_score"], "scored", c["calls_scored"], "errors", c["error_calls"])
print("failed_critical", len(c.get("failed_critical_calls", [])))
for r in sorted(c["rules"], key=lambda x: (x["pass_rate"] is None, x["pass_rate"] if x["pass_rate"] is not None else 99)):
    if r.get("applicable"):
        print(f"{r['rule_id']:10} rate={r['pass_rate']} app={r['applicable']} fail={len(r.get('failing_calls') or [])}")

# sample one call verdicts
for name in ["p01_tanglish_investor-00", "g01_tanglish_investor-00"]:
    p = Path("runs/20261204-122327-3349") / name / "verdicts.json"
    if p.exists():
        vs = json.loads(p.read_text(encoding="utf-8"))
        bad = [v for v in vs if v["verdict"] in ("fail", "judge_error")]
        print(name, "bad", [(v["rule_id"], v["verdict"]) for v in bad[:8]])
