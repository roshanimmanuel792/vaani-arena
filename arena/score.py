import json
from pathlib import Path

from arena.judge import Verdict
from arena.rubric import Rubric

WEIGHTS = {"critical": 3, "major": 2, "minor": 1}


def call_score(verdicts: list[Verdict], rubric: Rubric) -> tuple[float | None, bool]:
    by_id = {r.id: r for r in rubric.rules}
    scored: list[tuple[int, bool]] = []
    failed_critical = False
    for v in verdicts:
        if v.verdict in ("not_applicable", "judge_error"):
            continue
        rule = by_id.get(v.rule_id)
        if rule is None:
            continue
        w = WEIGHTS[rule.severity]
        passed = v.verdict == "pass"
        scored.append((w, passed))
        if not passed and rule.severity == "critical":
            failed_critical = True
    if not scored:
        return None, False
    total = sum(w for w, _ in scored)
    got = sum(w for w, ok in scored if ok)
    return round(100 * got / total, 1), failed_critical


def scorecard(run_dir: Path, rubric: Rubric) -> dict:
    calls_out = []
    error_calls = []
    failed_critical_calls = []
    scores: list[float] = []
    rule_stats = {
        r.id: {"rule_id": r.id, "severity": r.severity, "applicable": 0, "passed": 0,
               "failing_calls": []}
        for r in rubric.rules
    }

    for call_dir in sorted(p for p in run_dir.iterdir() if p.is_dir()):
        meta_path = call_dir / "meta.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        call_id = meta.get("call_id") or call_dir.name
        vpath = call_dir / "verdicts.json"
        if meta.get("status") == "error" or not vpath.exists():
            error_calls.append(call_id)
            continue
        raw = json.loads(vpath.read_text(encoding="utf-8"))
        verdicts = [Verdict(**{**d, "evidence": list(d.get("evidence") or [])}) for d in raw]
        score, failed_crit = call_score(verdicts, rubric)
        if score is not None:
            scores.append(score)
        if failed_crit:
            failed_critical_calls.append(call_id)
        calls_out.append({
            "call_id": call_id,
            "persona_id": meta.get("persona_id"),
            "score": score,
            "failed_critical": failed_crit,
            "end_reason": meta.get("end_reason"),
        })
        for v in verdicts:
            if v.rule_id not in rule_stats or v.verdict in ("not_applicable", "judge_error"):
                continue
            st = rule_stats[v.rule_id]
            st["applicable"] += 1
            if v.verdict == "pass":
                st["passed"] += 1
            else:
                st["failing_calls"].append(call_id)

    rules_out = []
    for r in rubric.rules:
        st = rule_stats[r.id]
        applicable = st["applicable"]
        rules_out.append({
            **st,
            "pass_rate": (st["passed"] / applicable) if applicable else None,
        })

    return {
        "run_id": run_dir.name,
        "prompt_sha": rubric.prompt_sha,
        "run_score": round(sum(scores) / len(scores), 1) if scores else None,
        "calls_scored": len(scores),
        "error_calls": error_calls,
        "failed_critical_calls": failed_critical_calls,
        "calls": calls_out,
        "rules": rules_out,
    }
