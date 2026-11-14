import json
import re
import shutil
from datetime import datetime
from pathlib import Path

from arena.orchestrator import finalize_call, infer_end_reason, new_run_id, room_name

FIX = Path("tests/fixtures/call_basic")


def test_run_id_format():
    assert new_run_id(datetime(2026, 11, 14, 15, 30, 12), "a1b2") == "20261114-153012-a1b2"
    assert re.fullmatch(r"\d{8}-\d{6}-[0-9a-f]{4}", new_run_id())


def test_room_name():
    assert room_name("20261114-153012-a1b2", "p01_tanglish_investor-00") == \
        "va-20261114-153012-a1b2-p01_tanglish_investor-00"


def test_infer_end_reason_agent_hangup():
    tgt = [{"t": 9.0, "side": "target", "type": "tool", "name": "end_call", "args": {}}]
    cal = [{"t": 9.5, "side": "caller", "type": "tool", "name": "end_call", "args": {}}]
    assert infer_end_reason(tgt, cal, timed_out=False, error=None) == "hangup_agent"


def test_infer_end_reason_caller_hangup_first():
    tgt = [{"t": 9.5, "side": "target", "type": "tool", "name": "end_call", "args": {}}]
    cal = [{"t": 9.0, "side": "caller", "type": "tool", "name": "end_call", "args": {}}]
    assert infer_end_reason(tgt, cal, timed_out=True, error=None) == "hangup_caller"


def test_infer_end_reason_timeout():
    assert infer_end_reason([], [], timed_out=True, error=None) == "timeout"


def test_infer_end_reason_error_wins():
    assert infer_end_reason([], [], timed_out=True, error="boom") == "error"


def test_finalize_call_writes_files(tmp_path):
    for f in FIX.glob("*.jsonl"):
        shutil.copy(f, tmp_path / f.name)
    (tmp_path / "meta.json").write_text(json.dumps({"call_id": "c1", "status": "started"}), encoding="utf-8")
    finalize_call(tmp_path, "c1", 100.0, 109.3, timed_out=False, error=None)
    meta = json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))
    assert meta["status"] == "completed" and meta["end_reason"] == "error"   # fixture has no end_call tool event
    assert len(json.loads((tmp_path / "transcript.json").read_text(encoding="utf-8"))["turns"]) == 3
    assert json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))["response_gaps_ms"] == [1100]
