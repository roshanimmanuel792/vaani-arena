import json
from pathlib import Path

import pytest

from arena.config import Settings
from arena.rubric import METRIC_THRESHOLDS, Rubric, Rule, compile_rubric, prompt_sha


def _settings() -> Settings:
    return Settings(
        livekit_url="wss://x", livekit_api_key="k", livekit_api_secret="s",
        google_api_key="g", target_model="m", target_voice="Aoede", caller_model="m",
        target_prompt=Path("prompts/target_kavya.md"), runs_dir=Path("runs"),
        user_away_timeout=6.0, judge_model="gemini-3.6-flash",
    )


def test_prompt_sha_is_12_hex():
    h = prompt_sha("hello")
    assert len(h) == 12
    assert all(c in "0123456789abcdef" for c in h)


def test_compile_writes_cache(tmp_path):
    calls = []

    def fake_complete(prompt, schema, *, settings):
        calls.append(1)
        return {"rules": [{
            "id": "R1", "text": "Greet in Tanglish", "kind": "must",
            "trigger": "call start", "severity": "critical", "check": "llm", "metric": None,
        }, {
            "id": "M1", "text": "p50 gap", "kind": "must",
            "trigger": "always", "severity": "minor", "check": "metric",
            "metric": "response_gap_p50_ms",
        }]}

    r = compile_rubric("greet please", settings=_settings(), cache_dir=tmp_path, complete=fake_complete)
    assert len(calls) == 1
    assert (tmp_path / f"{r.prompt_sha}.json").exists()
    assert r.rules[0].id == "R1"
    compile_rubric("greet please", settings=_settings(), cache_dir=tmp_path, complete=fake_complete)
    assert len(calls) == 1


def test_edited_rubric_takes_precedence(tmp_path):
    sha = prompt_sha("edited prompt")
    edited = Rubric(prompt_sha=sha, rules=[Rule(
        id="HAND", text="hand edited", kind="must", trigger="always",
        severity="major", check="llm")]).to_dict()
    (tmp_path / f"{sha}.json").write_text(json.dumps(edited), encoding="utf-8")

    def boom(*a, **k):
        raise AssertionError("LLM must not be called when cache exists")

    r = compile_rubric("edited prompt", settings=_settings(), cache_dir=tmp_path, complete=boom)
    assert r.rules[0].id == "HAND"
    assert {x.id for x in r.rules} >= {"HAND", "C1", "C2", "C3", "C4", "C5"}


def test_rubric_rejects_unknown_metric(tmp_path):
    def fake_complete(prompt, schema, *, settings):
        return {"rules": [{
            "id": "M9", "text": "bad", "kind": "must", "trigger": "always",
            "severity": "minor", "check": "metric", "metric": "not_a_real_metric",
        }]}

    with pytest.raises(ValueError, match="not_a_real_metric"):
        compile_rubric("x", settings=_settings(), cache_dir=tmp_path, complete=fake_complete)


def test_metric_thresholds_keys():
    assert set(METRIC_THRESHOLDS) == {
        "response_gap_p50_ms", "response_gap_p95_ms", "talk_over_count", "talk_ratio"}
