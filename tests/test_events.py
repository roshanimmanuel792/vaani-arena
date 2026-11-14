from arena.events import EventLog, read_events


def test_eventlog_utf8_roundtrip(tmp_path):
    log = EventLog(tmp_path / "a" / "events.target.jsonl", "target")
    log.write("message", role="assistant", text="வணக்கம் नमस्ते", interrupted=False)
    [e] = read_events(tmp_path / "a" / "events.target.jsonl")
    assert e["text"] == "வணக்கம் नमस्ते" and e["side"] == "target" and isinstance(e["t"], float)


def test_read_events_skips_malformed_line(tmp_path):
    p = tmp_path / "e.jsonl"
    p.write_text('{"t": 1.0, "side": "caller", "type": "session_started"}\n{"t": 2.0, "si\n\n', encoding="utf-8")
    assert [e["type"] for e in read_events(p)] == ["session_started"]


def test_read_events_skips_line_cut_inside_a_tamil_character(tmp_path):
    p = tmp_path / "e.jsonl"
    good = b'{"t": 1.0, "side": "caller", "type": "session_started"}\n'
    torn = '{"t": 2.0, "side": "caller", "type": "message", "text": "வணக்கம்'.encode()[:-1]
    p.write_bytes(good + torn)
    assert [e["type"] for e in read_events(p)] == ["session_started"]


def test_read_events_missing_file(tmp_path):
    assert read_events(tmp_path / "nope.jsonl") == []
