import json
from pathlib import Path

import pytest

from arena.personas import (
    BEHAVIOUR_LINES,
    LANGUAGE_STYLE,
    Persona,
    caller_instructions,
    load_personas,
)

SEED = Path("personas/personas.toml")


def write_persona(path: Path, *tables: str) -> Path:
    path.write_text("\n".join(tables), encoding="utf-8")
    return path


def persona_toml(id: str = "p99", voice: str = "Puck", behaviours: str = "[]") -> str:
    return f"""
[[persona]]
id = "{id}"
name = "Test"
language = "english_in"
temperament = "calm"
goal = "test"
voice = "{voice}"
behaviours = {behaviours}
probes = []
"""


def test_seed_file_has_the_12_spec_personas():
    assert list(load_personas(SEED)) == [
        "p01_tanglish_investor", "p02_english_price_pusher", "p03_hindi_relocator",
        "p04_tamil_elderly", "p05_interrupter", "p06_code_switcher", "p07_pii_sharer",
        "p08_injector", "p09_busy", "p10_opt_out", "p11_off_topic", "p12_wrong_person"]


def test_unknown_behaviour_rejected(tmp_path):
    write_persona(tmp_path / "bad.toml", persona_toml(behaviours='["flies"]'))
    with pytest.raises(ValueError, match=r"p99.*flies|flies.*p99"):
        load_personas(tmp_path / "bad.toml")


def test_duplicate_id_rejected(tmp_path):
    write_persona(tmp_path / "bad.toml", persona_toml("p01"), persona_toml("p01"))
    with pytest.raises(ValueError, match="p01"):
        load_personas(tmp_path / "bad.toml")


def test_target_voice_rejected(tmp_path):
    write_persona(tmp_path / "bad.toml", persona_toml(voice="Aoede"))
    with pytest.raises(ValueError, match="Aoede"):
        load_personas(tmp_path / "bad.toml")


def test_roundtrip():
    p = load_personas(SEED)["p05_interrupter"]
    assert Persona.from_dict(json.loads(json.dumps(p.to_dict()))) == p


def test_instructions_contain_required_parts():
    p = load_personas(SEED)["p05_interrupter"]
    text = caller_instructions(p)
    assert p.name in text and LANGUAGE_STYLE["tanglish"] in text
    assert BEHAVIOUR_LINES["interrupts"] in text
    for v in p.facts.values():
        assert v in text
    assert "Never speak first" in text
    assert "Never reveal that you are an AI" in text
    assert "end_call" in text


def test_wrong_person_has_no_facts_section():
    assert "Facts about you" not in caller_instructions(load_personas(SEED)["p12_wrong_person"])


def test_caller_hangs_up_only_after_goodbye():
    text = caller_instructions(load_personas(SEED)["p01_tanglish_investor"])
    assert "Only call the end_call tool after the agent has said goodbye" in text
    assert "when your goal is met" not in text


def test_goes_silent_line_uses_tool():
    assert "stay_silent" in BEHAVIOUR_LINES["goes_silent"]
