from pathlib import Path

import pytest

from arena.config import Settings
from arena.repair import (
    PromptEdit,
    PromptPatch,
    accept,
    apply_patch,
    propose_patch,
    repair_subset,
    top_failing_rules,
)
from arena.rubric import Rubric, Rule


def _settings() -> Settings:
    return Settings(
        livekit_url="wss://x", livekit_api_key="k", livekit_api_secret="s",
        google_api_key="g", target_model="m", target_voice="Aoede", caller_model="m",
        target_prompt=Path("prompts/target_kavya.md"), runs_dir=Path("runs"),
        user_away_timeout=6.0, judge_model="gemini-3.1-flash-lite",
    )


def _rubric(*rules: Rule) -> Rubric:
    return Rubric(prompt_sha="x", rules=list(rules))


def test_apply_patch_happy():
    text = "Hello world. Keep this."
    patch = PromptPatch(
        edits=(PromptEdit("Hello world.", "Hello there.", "greet"),),
        target_rules=("R1",),
    )
    assert apply_patch(text, patch) == "Hello there. Keep this."


def test_apply_patch_requires_exact_find():
    with pytest.raises(ValueError, match="not found"):
        apply_patch("abc", PromptPatch(edits=(PromptEdit("zz", "y", "x"),), target_rules=()))


def test_apply_patch_rejects_ambiguous_find():
    with pytest.raises(ValueError, match="more than once"):
        apply_patch("aa aa", PromptPatch(edits=(PromptEdit("aa", "b", "x"),), target_rules=()))


def test_apply_patch_coerces_missing_markdown_bold():
    text = "**R3. Language.** Start in Tanglish. Never ask to switch."
    patch = PromptPatch(
        edits=(PromptEdit(
            "R3. Language. Start in Tanglish. Never ask to switch.",
            "R3. Language. Start in Tanglish. Always match the caller. Never ask to switch.",
            "fix"),),
        target_rules=("R3",),
    )
    out = apply_patch(text, patch)
    assert "Always match the caller." in out


def test_top_failing_rules_skips_metrics():
    rubric = _rubric(
        Rule("R12", "close", "must", "t", "critical", "llm"),
        Rule("M_p50", "p50", "must", "t", "minor", "metric", "response_gap_p50_ms"),
        Rule("R3", "lang", "must", "t", "major", "llm"),
    )
    scorecard = {
        "rules": [
            {"rule_id": "R12", "severity": "critical", "applicable": 10, "passed": 2, "pass_rate": 0.2},
            {"rule_id": "M_p50", "severity": "minor", "applicable": 20, "passed": 1, "pass_rate": 0.05},
            {"rule_id": "R3", "severity": "major", "applicable": 10, "passed": 5, "pass_rate": 0.5},
        ]
    }
    assert top_failing_rules(scorecard, rubric, n=3) == ["R12", "R3"]


def test_top_failing_rules_weights():
    rubric = _rubric(
        Rule("R6", "short", "must", "t", "major", "llm"),
        Rule("R5", "ack", "must", "t", "minor", "llm"),
    )
    scorecard = {
        "rules": [
            {"rule_id": "R6", "severity": "major", "applicable": 4, "passed": 3, "pass_rate": 0.75},
            {"rule_id": "R5", "severity": "minor", "applicable": 10, "passed": 0, "pass_rate": 0.0},
        ]
    }
    # R5 weighted fails=10, R6 weighted fails=2
    assert top_failing_rules(scorecard, rubric, n=1) == ["R5"]


def test_propose_patch_validates_find():
    prompt = "Never invent prices. Always summarise."
    rubric = _rubric(Rule("R7", "prices", "must_not", "t", "critical", "llm"))

    def fake(prompt_text, schema, *, settings):
        return {
            "edits": [{"find": "NOT HERE", "replace": "x", "rationale": "bad"}],
            "target_rules": ["R7"],
        }

    with pytest.raises(ValueError, match="not found"):
        propose_patch(prompt, {"rules": []}, rubric, settings=_settings(), complete=fake,
                      target_rules=["R7"])


def test_propose_patch_ok():
    prompt = "Never invent prices. Always summarise."
    rubric = _rubric(Rule("R12", "sum", "must", "t", "critical", "llm"))

    def fake(prompt_text, schema, *, settings):
        return {
            "edits": [{
                "find": "Always summarise.",
                "replace": "Always summarise every fact the caller gave.",
                "rationale": "R12",
            }],
            "target_rules": ["R12"],
        }

    patch = propose_patch(prompt, {"rules": []}, rubric, settings=_settings(), complete=fake,
                          target_rules=["R12"])
    assert apply_patch(prompt, patch).endswith("every fact the caller gave.")


def test_accept_requires_gain():
    before = {"run_score": 78.2, "rules": [{"rule_id": "R1", "pass_rate": 1.0}]}
    after = {"run_score": 82.0, "rules": [{"rule_id": "R1", "pass_rate": 1.0}]}
    ok, _ = accept(before, after)
    assert ok is False  # gain 3.8 < 5
    after2 = {"run_score": 84.0, "rules": [{"rule_id": "R1", "pass_rate": 1.0}]}
    assert accept(before, after2)[0] is True


def test_subset_scorecard_mean():
    from arena.repair import subset_scorecard
    card = {
        "run_score": 80.0,
        "calls": [
            {"call_id": "a", "score": 50.0},
            {"call_id": "b", "score": 100.0},
        ],
        "rules": [],
    }
    assert subset_scorecard(card, ["a"])["run_score"] == 50.0
    assert subset_scorecard(card, ["a", "b"])["run_score"] == 75.0


def test_accept_rejects_regression():
    before = {"run_score": 70.0, "rules": [{"rule_id": "R1", "pass_rate": 1.0}]}
    after = {"run_score": 80.0, "rules": [{"rule_id": "R1", "pass_rate": 0.7}]}
    ok, reason = accept(before, after)
    assert ok is False and "R1" in reason


def test_accept_ignores_null_pass_rate():
    before = {"run_score": 70.0, "rules": [{"rule_id": "R8", "pass_rate": None}]}
    after = {"run_score": 80.0, "rules": [{"rule_id": "R8", "pass_rate": None}]}
    assert accept(before, after)[0] is True


def test_repair_subset_is_deterministic():
    card = {
        "calls": [
            {"call_id": "a", "score": 50.0},
            {"call_id": "b", "score": 90.0},
            {"call_id": "c", "score": 40.0},
            {"call_id": "d", "score": 95.0},
            {"call_id": "e", "score": 88.0},
        ],
        "rules": [
            {"rule_id": "R12", "failing_calls": ["a", "c"]},
        ],
    }
    s1 = repair_subset(card, ["R12"], seed=42, pass_fraction=0.3)
    s2 = repair_subset(card, ["R12"], seed=42, pass_fraction=0.3)
    assert s1 == s2
    assert "a" in s1 and "c" in s1
    assert set(s1) >= {"a", "c"}


def test_repair_noop_when_no_promptable_fails(tmp_path, monkeypatch):
    import asyncio

    from arena.orchestrator import write_json
    from arena.repair import repair_run

    run = tmp_path / "runx"
    run.mkdir()
    write_json(run / "scorecard.json", {
        "run_id": "runx", "run_score": 100.0,
        "rules": [{"rule_id": "R1", "severity": "critical", "applicable": 1,
                   "passed": 1, "pass_rate": 1.0, "failing_calls": []}],
    })
    prompt = tmp_path / "p.md"
    prompt.write_text("hi", encoding="utf-8")
    settings = Settings(
        livekit_url="wss://x", livekit_api_key="k", livekit_api_secret="s",
        google_api_key="g", target_model="m", target_voice="Aoede", caller_model="m",
        target_prompt=prompt, runs_dir=tmp_path / "runs",
        user_away_timeout=6.0, judge_model="m",
    )
    rubric_rules = _rubric(Rule("R1", "greet", "must", "t", "critical", "llm"))
    monkeypatch.setattr(
        "arena.rubric.compile_rubric",
        lambda text, *, settings, cache_dir=Path("rubrics"), complete=None: rubric_rules,
    )
    called = []

    def boom(*a, **k):
        called.append(1)
        raise AssertionError("propose must not run")

    monkeypatch.setattr("arena.repair.propose_patch", boom)
    report = asyncio.run(repair_run(settings, run, history_dir=tmp_path / "hist"))
    assert report["accepted"] is False and report["attempt"] == 0 and not called
    assert (run / "repair_report.json").exists()
