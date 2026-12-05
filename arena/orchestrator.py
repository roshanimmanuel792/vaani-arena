import asyncio
import json
import secrets
import time
from datetime import datetime
from pathlib import Path

from livekit import api

from arena.config import Settings
from arena.events import read_events
from arena.metrics import call_metrics
from arena.personas import Persona
from arena.transcript import build_transcript

POLL_SECONDS = 0.5
GRACE_SECONDS = 10.0
JOIN_SECONDS = 30.0


def new_run_id(now: datetime | None = None, suffix: str | None = None) -> str:
    return f"{(now or datetime.now()):%Y%m%d-%H%M%S}-{suffix or secrets.token_hex(2)}"


def room_name(run_id: str, call_id: str) -> str:
    return f"va-{run_id}-{call_id}"


def infer_end_reason(target_events: list[dict], caller_events: list[dict], timed_out: bool,
                     error: str | None) -> str:
    if error:
        return "error"
    hangups = [(e["t"], e["side"]) for e in target_events + caller_events
               if e["type"] == "tool" and e.get("name") == "end_call"]
    if hangups:
        return "hangup_agent" if min(hangups)[1] == "target" else "hangup_caller"
    return "timeout" if timed_out else "error"


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def finalize_call(call_dir: Path, call_id: str, started_at: float, ended_at: float, timed_out: bool,
                  error: str | None) -> None:
    from arena.audio import audio_metrics

    target = read_events(call_dir / "events.target.jsonl")
    caller = read_events(call_dir / "events.caller.jsonl")
    end_reason = infer_end_reason(target, caller, timed_out, error)
    transcript = build_transcript(call_id, target, caller, end_reason)
    write_json(call_dir / "transcript.json", transcript.to_dict())
    # Scorecard stays event-based until energy-VAD thresholds match event gaps (audio p50 was ~3× higher).
    # Still write metrics.audio.json when vad.json exists for replay/calibration.
    metrics = call_metrics(transcript, started_at, ended_at)
    vad_path = call_dir / "vad.json"
    if vad_path.exists():
        vad = json.loads(vad_path.read_text(encoding="utf-8"))
        write_json(call_dir / "metrics.audio.json", audio_metrics(
            [tuple(x) for x in vad.get("agent", [])],
            [tuple(x) for x in vad.get("caller", [])],
            started_at, ended_at,
        ).to_dict())
    write_json(call_dir / "metrics.json", metrics.to_dict())
    meta_path = call_dir / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {"call_id": call_id}
    meta.update(status="error" if error else "completed", ended_at=ended_at, end_reason=end_reason, error=error)
    write_json(meta_path, meta)


def _sides_with(call_dir: Path, event_type: str) -> int:
    return sum(any(e["type"] == event_type for e in read_events(call_dir / f"events.{side}.jsonl"))
               for side in ("target", "caller"))


def call_finished(call_dir: Path) -> bool:
    # Either side closing ends the call: if one session dies on an error, the other would wait in silence.
    return _sides_with(call_dir, "session_closed") > 0


def unexpected_close(target_events: list[dict], caller_events: list[dict]) -> str | None:
    events = sorted(target_events + caller_events, key=lambda e: e["t"])
    if any(e["type"] == "tool" and e.get("name") == "end_call" for e in events):
        return None
    closed = next((e for e in events if e["type"] == "session_closed"), None)
    return f"{closed['side']} session closed ({closed.get('reason')}) without end_call" if closed else None


async def run_call(settings: Settings, persona: Persona, run_dir: Path, index: int = 0) -> Path:
    call_id = f"{persona.id}-{index:02d}"
    call_dir = (run_dir / call_id).resolve()
    call_dir.mkdir(parents=True, exist_ok=True)
    room = room_name(run_dir.name, call_id)
    started_at = time.time()
    write_json(call_dir / "meta.json", {
        "call_id": call_id, "room": room, "persona_id": persona.id, "status": "started",
        "started_at": started_at, "ended_at": None, "end_reason": None, "error": None})

    timed_out, error = False, None
    stop_recorder = asyncio.Event()
    recorder_task: asyncio.Task | None = None
    lk = api.LiveKitAPI(settings.livekit_url, settings.livekit_api_key, settings.livekit_api_secret)
    try:
        await lk.room.create_room(api.CreateRoomRequest(name=room))
        from arena.recorder import record_call
        recorder_task = asyncio.create_task(record_call(settings, room, call_dir, stop_recorder))
        await lk.agent_dispatch.create_dispatch(api.CreateAgentDispatchRequest(
            agent_name="vaani-target", room=room,
            metadata=json.dumps({"call_dir": str(call_dir)}, ensure_ascii=False)))
        await lk.agent_dispatch.create_dispatch(api.CreateAgentDispatchRequest(
            agent_name="vaani-caller", room=room,
            metadata=json.dumps({"call_dir": str(call_dir), "persona": persona.to_dict()}, ensure_ascii=False)))
        deadline = started_at + persona.max_seconds
        join_deadline = started_at + JOIN_SECONDS
        while not call_finished(call_dir):
            now = time.time()
            if now >= deadline:
                timed_out = True
                break
            if now >= join_deadline and _sides_with(call_dir, "session_started") < 2:
                error = (f"agents did not start within {JOIN_SECONDS:.0f} s (worker not running or "
                         "session failed to start; check the worker logs)")
                break
            await asyncio.sleep(POLL_SECONDS)
        if not timed_out and error is None:
            error = unexpected_close(read_events(call_dir / "events.target.jsonl"),
                                     read_events(call_dir / "events.caller.jsonl"))
    except Exception as e:  # noqa: BLE001 - recorded in meta.json so a broken call still gets finalized
        error = f"{type(e).__name__}: {e}"
    finally:
        ended_at = time.time()
        stop_recorder.set()
        if recorder_task is not None:
            try:
                await asyncio.wait_for(recorder_task, timeout=15)
            except Exception:  # noqa: BLE001 - recording must not block finalize
                recorder_task.cancel()
        try:
            await lk.room.delete_room(api.DeleteRoomRequest(room=room))
        except Exception as e:  # noqa: BLE001 - a failed delete must not skip finalize_call
            if not (isinstance(e, api.TwirpError) and e.code == api.TwirpErrorCode.NOT_FOUND):
                error = error or f"delete_room failed: {e}"
        await lk.aclose()

    # Deleting the room is what closes the sessions after a timeout, so the grace wait comes after it.
    grace_deadline = time.time() + GRACE_SECONDS
    while _sides_with(call_dir, "session_closed") < 2 and time.time() < grace_deadline:
        await asyncio.sleep(POLL_SECONDS)

    finalize_call(call_dir, call_id, started_at, ended_at, timed_out, error)
    return call_dir


def pick_personas(pool: list[Persona], n: int) -> list[tuple[Persona, int]]:
    picks, counts = [], {}
    for i in range(n):
        p = pool[i % len(pool)]
        idx = counts.get(p.id, 0)
        counts[p.id] = idx + 1
        picks.append((p, idx))
    return picks


async def run_batch(settings: Settings, picks: list[tuple[Persona, int]], run_dir: Path,
                    concurrency: int = 2) -> list[Path]:
    sem = asyncio.Semaphore(concurrency)

    async def one(persona: Persona, index: int):
        async with sem:
            return await run_call(settings, persona, run_dir, index)

    results = await asyncio.gather(*(one(p, i) for p, i in picks), return_exceptions=True)
    paths = []
    for r in results:
        if isinstance(r, Exception):
            print(f"batch call failed: {type(r).__name__}: {r}")
        else:
            paths.append(r)
    return paths
