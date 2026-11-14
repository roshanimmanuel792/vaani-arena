from pathlib import Path

from arena.agent_base import call_dir_from_metadata


def test_call_dir_from_metadata_uses_call_dir():
    assert call_dir_from_metadata('{"call_dir": "C:/x/y"}', "target", Path("runs")) == Path("C:/x/y")


def test_call_dir_from_metadata_falls_back_to_manual():
    p = call_dir_from_metadata("", "target", Path("runs"))
    assert p.parent == Path("runs") / "manual"
