import json

from arena.judge import Verdict
from arena.rubric import Rubric, Rule
from arena.score import call_score, scorecard


def _rubric(*rules: Rule) -> Rubric:
    return Rubric(prompt_sha="x", rules=list(rules))


def test_call_score_weights():
    rubric = _rubric(
        Rule("R1", "c", "must", "t", "critical", "llm"),
        Rule("R2", "m", "must", "t", "minor", "llm"),
    )
    score, failed = call_score([
        Verdict("R1", "pass"), Verdict("R2", "fail"),
    ], rubric)
    assert score == 75.0 and failed is False


def test_call_score_no_applicable_rules():
    rubric = _rubric(Rule("R1", "c", "must", "t", "critical", "llm"))
    assert call_score([Verdict("R1", "not_applicable")], rubric) == (None, False)


def test_failed_critical_flag():
    rubric = _rubric(Rule("R1", "c", "must", "t", "critical", "llm"))
    score, failed = call_score([Verdict("R1", "fail")], rubric)
    assert score == 0.0 and failed is True


def test_scorecard_excludes_error_calls(tmp_path):
    rubric = _rubric(Rule("R1", "c", "must", "t", "critical", "llm"))
    run = tmp_path / "run1"
    ok = run / "p01-00"
    err = run / "p07-00"
    ok.mkdir(parents=True)
    err.mkdir(parents=True)
    (ok / "meta.json").write_text(json.dumps({
        "call_id": "p01-00", "persona_id": "p01", "status": "completed",
        "end_reason": "hangup_agent"}), encoding="utf-8")
    (ok / "verdicts.json").write_text(json.dumps([
        {"rule_id": "R1", "verdict": "pass", "evidence": [], "reason": ""}]), encoding="utf-8")
    (err / "meta.json").write_text(json.dumps({
        "call_id": "p07-00", "persona_id": "p07", "status": "error",
        "end_reason": "error"}), encoding="utf-8")
    card = scorecard(run, rubric)
    assert card["calls_scored"] == 1
    assert card["error_calls"] == ["p07-00"]
    assert card["run_score"] == 100.0


def test_rule_pass_rates(tmp_path):
    rubric = _rubric(
        Rule("R14", "opt", "conditional", "t", "critical", "llm"),
    )
    run = tmp_path / "run2"
    for i, verdict in enumerate(["pass", "fail", "not_applicable", "fail"]):
        d = run / f"c{i}"
        d.mkdir(parents=True)
        (d / "meta.json").write_text(json.dumps({
            "call_id": f"c{i}", "persona_id": "p", "status": "completed",
            "end_reason": "hangup_agent"}), encoding="utf-8")
        (d / "verdicts.json").write_text(json.dumps([
            {"rule_id": "R14", "verdict": verdict, "evidence": [], "reason": ""}]), encoding="utf-8")
    card = scorecard(run, rubric)
    rule = card["rules"][0]
    assert rule["applicable"] == 3
    assert rule["passed"] == 1
    assert rule["pass_rate"] == 1 / 3
    assert set(rule["failing_calls"]) == {"c1", "c3"}
