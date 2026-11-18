import asyncio
import dataclasses
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

import aiohttp

from arena import orchestrator
from arena.config import load_settings
from arena.events import EventLog
from arena.orchestrator import (
    call_finished,
    finalize_call,
    infer_end_reason,
    new_run_id,
    pick_personas,
    room_name,
)
from arena.personas import Persona

FIX = Path("tests/fixtures/call_basic")
SETTINGS = load_settings({"LIVEKIT_URL": "wss://x.livekit.cloud", "LIVEKIT_API_KEY": "k",
                          "LIVEKIT_API_SECRET": "s", "GOOGLE_API_KEY": "g"})


def fake_livekit(delete_error: Exception | None = None):
    class Room:
        async def create_room(self, req): ...

        async def delete_room(self, req):
            if delete_error:
                raise delete_error

    class Dispatch:
        async def create_dispatch(self, req): ...

    class FakeLiveKitAPI:
        def __init__(self, *args, **kwargs):
            self.room, self.agent_dispatch = Room(), Dispatch()

        async def aclose(self): ...

    return FakeLiveKitAPI


def persona(max_seconds: int) -> Persona:
    return Persona("p99", "Test", "english_in", "calm", "test", "Puck", max_seconds=max_seconds)


def read_meta(call_dir: Path) -> dict:
    return json.loads((call_dir / "meta.json").read_text(encoding="utf-8"))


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


def test_call_finished_when_either_side_closes(tmp_path):
    assert not call_finished(tmp_path)
    EventLog(tmp_path / "events.target.jsonl", "target").write("session_closed", reason="error")
    assert call_finished(tmp_path)


def test_run_call_finalizes_even_if_room_delete_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(orchestrator.api, "LiveKitAPI", fake_livekit(aiohttp.ClientError("network down")))
    monkeypatch.setattr(orchestrator, "GRACE_SECONDS", 0)
    call_dir = asyncio.run(orchestrator.run_call(SETTINGS, persona(max_seconds=0), tmp_path))
    meta = read_meta(call_dir)
    assert meta["status"] == "error" and "network down" in meta["error"]
    assert (call_dir / "transcript.json").exists()


def test_run_call_clean_timeout(tmp_path, monkeypatch):
    monkeypatch.setattr(orchestrator.api, "LiveKitAPI", fake_livekit())
    monkeypatch.setattr(orchestrator, "GRACE_SECONDS", 0)
    meta = read_meta(asyncio.run(orchestrator.run_call(SETTINGS, persona(max_seconds=0), tmp_path)))
    assert meta["end_reason"] == "timeout" and meta["status"] == "completed" and meta["error"] is None


def test_run_call_records_session_that_closed_without_end_call(tmp_path, monkeypatch):
    monkeypatch.setattr(orchestrator.api, "LiveKitAPI", fake_livekit())
    monkeypatch.setattr(orchestrator, "GRACE_SECONDS", 0)
    call_dir = tmp_path / "p99-00"
    target, caller = EventLog(call_dir / "events.target.jsonl", "target"), EventLog(call_dir / "events.caller.jsonl", "caller")
    target.write("session_started")
    caller.write("session_started")
    target.write("session_closed", reason="error")
    meta = read_meta(asyncio.run(orchestrator.run_call(SETTINGS, persona(max_seconds=30), tmp_path)))
    assert meta["status"] == "error" and meta["end_reason"] == "error"
    assert "target session closed (error)" in meta["error"]


def test_run_call_reports_workers_that_never_join(tmp_path, monkeypatch):
    monkeypatch.setattr(orchestrator.api, "LiveKitAPI", fake_livekit())
    monkeypatch.setattr(orchestrator, "GRACE_SECONDS", 0)
    monkeypatch.setattr(orchestrator, "JOIN_SECONDS", 0)
    call_dir = asyncio.run(orchestrator.run_call(SETTINGS, persona(max_seconds=30), tmp_path))
    meta = read_meta(call_dir)
    assert meta["end_reason"] == "error" and "did not start" in meta["error"]


def test_pick_personas_cycles_with_indexes():
    a, b = persona(1), dataclasses.replace(persona(1), id="p98")
    assert [(p.id, i) for p, i in pick_personas([a, b], 5)] == \
        [("p99", 0), ("p98", 0), ("p99", 1), ("p98", 1), ("p99", 2)]


def test_run_batch_respects_concurrency(tmp_path, monkeypatch):
    current = max_seen = 0

    async def fake_run_call(settings, persona, run_dir, index=0):
        nonlocal current, max_seen
        current += 1
        max_seen = max(max_seen, current)
        await asyncio.sleep(0.05)
        current -= 1
        d = run_dir / f"{persona.id}-{index:02d}"
        d.mkdir(parents=True, exist_ok=True)
        return d

    monkeypatch.setattr(orchestrator, "run_call", fake_run_call)
    picks = pick_personas([persona(1), dataclasses.replace(persona(1), id="p98")], 5)
    paths = asyncio.run(orchestrator.run_batch(SETTINGS, picks, tmp_path, concurrency=2))
    assert len(paths) == 5 and max_seen == 2


def test_run_batch_survives_one_failed_call(tmp_path, monkeypatch):
    async def fake_run_call(settings, persona, run_dir, index=0):
        if persona.id == "p98" and index == 0:
            raise RuntimeError("boom")
        d = run_dir / f"{persona.id}-{index:02d}"
        d.mkdir(parents=True, exist_ok=True)
        return d

    monkeypatch.setattr(orchestrator, "run_call", fake_run_call)
    picks = pick_personas([persona(1), dataclasses.replace(persona(1), id="p98")], 5)
    paths = asyncio.run(orchestrator.run_batch(SETTINGS, picks, tmp_path, concurrency=2))
    assert len(paths) == 4 and all(p.exists() for p in paths)
