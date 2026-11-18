from pathlib import Path

import pytest

from arena.config import ConfigError, load_settings

REQUIRED = {"LIVEKIT_URL": "wss://x.livekit.cloud", "LIVEKIT_API_KEY": "k",
            "LIVEKIT_API_SECRET": "s", "GOOGLE_API_KEY": "g"}


def test_missing_required_vars_are_all_listed():
    with pytest.raises(ConfigError) as e:
        load_settings({})
    for name in REQUIRED:
        assert name in str(e.value)


def test_defaults():
    s = load_settings(REQUIRED)
    assert s.target_model == "gemini-3.8-live"
    assert s.caller_model == "gemini-3.8-live"
    assert s.target_voice == "Aoede"
    assert s.target_prompt == Path("prompts/target_kavya.md")
    assert s.runs_dir == Path("runs")
    assert s.user_away_timeout == 6.0


def test_override():
    s = load_settings({**REQUIRED, "USER_AWAY_TIMEOUT": "4.5", "TARGET_MODEL": "gemini-3.8-live"})
    assert s.user_away_timeout == 4.5 and s.target_model == "gemini-3.8-live"


def test_judge_model_from_env():
    assert load_settings(REQUIRED).judge_model is None
    assert load_settings({**REQUIRED, "JUDGE_MODEL": "gemini-3.8-flash"}).judge_model == "gemini-3.8-flash"
