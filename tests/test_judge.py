from pathlib import Path

from arena.config import Settings
from arena.judge import (
    judge_call,
    metric_verdict,
    validate_verdict,
)
from arena.rubric import Rubric, Rule


def _settings() -> Settings:
    return Settings(
        livekit_url="wss://x", livekit_api_key="k", livekit_api_secret="s",
        google_api_key="g", target_model="m", target_voice="Aoede", caller_model="m",
        target_prompt=Path("prompts/target_kavya.md"), runs_dir=Path("runs"),
        user_away_timeout=6.0, judge_model="gemini-2.5-flash-lite",
    )


TRANSCRIPT = {
    "call_id": "x",
    "turns": [
        {"i": 0, "speaker": "agent", "text": "Vanakkam! Naan Kavya.", "t_start": 1.0, "t_end": 2.0, "interrupted": False},
        {"i": 1, "speaker": "caller", "text": "Haan sollunga", "t_start": 3.0, "t_end": 4.0, "interrupted": False},
        {"i": 2, "speaker": "agent", "text": "eppo call pannalam", "t_start": 5.0, "t_end": 6.0, "interrupted": False},
    ],
    "end_reason": "hangup_agent",
}


def test_validate_verdict_accepts_exact_quote():
    v = {"rule_id": "R1", "verdict": "pass",
         "evidence": [{"turn": 0, "quote": "Vanakkam! Naan Kavya."}], "reason": "ok"}
    assert validate_verdict(v, TRANSCRIPT) is None


def test_validate_verdict_rejects_non_substring():
    bad_tamil = {"rule_id": "R1", "verdict": "fail",
                 "evidence": [{"turn": 1, "quote": "ஆம்"}], "reason": "x"}
    assert validate_verdict(bad_tamil, TRANSCRIPT) is not None

    wrong_turn = {"rule_id": "R1", "verdict": "fail",
                  "evidence": [{"turn": 0, "quote": "Haan sollunga"}], "reason": "x"}
    assert validate_verdict(wrong_turn, TRANSCRIPT) is not None

    missing = {"rule_id": "R1", "verdict": "fail", "evidence": [], "reason": "x"}
    assert validate_verdict(missing, TRANSCRIPT) is not None


def test_metric_verdict_thresholds():
    rule = Rule("M_p50", "p50", "must", "always", "minor", "metric", "response_gap_p50_ms")
    assert metric_verdict(rule, {"response_gap_p50_ms": 1200}).verdict == "pass"
    assert metric_verdict(rule, {"response_gap_p50_ms": 1201}).verdict == "fail"
    ratio = Rule("M_ratio", "ratio", "must", "always", "minor", "metric", "talk_ratio")
    assert metric_verdict(ratio, {"talk_ratio": 0.34}).verdict == "fail"
    assert metric_verdict(rule, {"response_gap_p50_ms": None}).verdict == "not_applicable"


def test_judge_reasks_once_then_judge_error():
    calls = []

    def fake_complete(prompt, schema, *, settings):
        calls.append(prompt)
        return {"verdicts": [{
            "rule_id": "R1", "verdict": "fail",
            "evidence": [{"turn": 0, "quote": "NOT IN TRANSCRIPT"}],
            "reason": "bad",
        }]}

    rubric = Rubric(prompt_sha="x", rules=[
        Rule("R1", "greet", "must", "start", "critical", "llm"),
    ])
    out = judge_call(TRANSCRIPT, {}, rubric, settings=_settings(), complete=fake_complete)
    assert len(calls) == 2
    assert out[0].verdict == "judge_error"


def test_judge_call_merges_metric_rules():
    def fake_complete(prompt, schema, *, settings):
        return {"verdicts": [{
            "rule_id": "R1", "verdict": "pass",
            "evidence": [{"turn": 0, "quote": "Vanakkam! Naan Kavya."}],
            "reason": "greeted",
        }]}

    rubric = Rubric(prompt_sha="x", rules=[
        Rule("R1", "greet", "must", "start", "critical", "llm"),
        Rule("M_p50", "p50", "must", "always", "minor", "metric", "response_gap_p50_ms"),
    ])
    out = judge_call(TRANSCRIPT, {"response_gap_p50_ms": 800}, rubric,
                     settings=_settings(), complete=fake_complete)
    by_id = {v.rule_id: v for v in out}
    assert by_id["R1"].verdict == "pass"
    assert by_id["M_p50"].verdict == "pass"
