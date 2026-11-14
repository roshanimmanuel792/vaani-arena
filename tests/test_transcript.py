from pathlib import Path

from arena.events import read_events
from arena.transcript import build_transcript

FIX = Path("tests/fixtures/call_basic")


def fixture_transcript():
    return build_transcript("c1", read_events(FIX / "events.target.jsonl"),
                            read_events(FIX / "events.caller.jsonl"), "hangup_agent")


def test_turn_order_speakers_and_text():
    t = fixture_transcript()
    assert [(x.i, x.speaker) for x in t.turns] == [(0, "agent"), (1, "caller"), (2, "agent")]
    assert t.turns[1].text == "Haan, sollunga."


def test_turn_timing():
    t = fixture_transcript()
    assert [(x.t_start, x.t_end) for x in t.turns] == [(100.5, 104.0), (104.6, 105.8), (106.9, 109.0)]


def test_user_role_messages_ignored():
    assert all(x.text != "haan sollunga" for x in fixture_transcript().turns)


def test_message_without_speaking_span_has_null_start():
    ev = [{"t": 5.0, "side": "target", "type": "message", "role": "assistant", "text": "hi", "interrupted": False}]
    [turn] = build_transcript("c", ev, [], "error").turns
    assert turn.t_start is None and turn.t_end == 5.0


def test_empty():
    assert build_transcript("c", [], [], "error").turns == []
