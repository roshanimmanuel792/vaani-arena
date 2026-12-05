"""Hidden LiveKit participant that records stereo PCM and writes vad.json."""
from __future__ import annotations

import asyncio
import json
import time
import wave
from pathlib import Path

import numpy as np
from livekit import api, rtc

from arena.audio import speech_segments
from arena.config import Settings

SAMPLE_RATE = 48000


def _token(settings: Settings, room: str, identity: str) -> str:
    return (
        api.AccessToken(settings.livekit_api_key, settings.livekit_api_secret)
        .with_identity(identity)
        .with_name("arena-recorder")
        .with_grants(api.VideoGrants(
            room_join=True, room=room, hidden=True,
            can_publish=False, can_subscribe=True, can_publish_data=False))
        .to_jwt()
    )


def _is_agent(p: rtc.RemoteParticipant) -> bool:
    return p.kind == rtc.ParticipantKind.PARTICIPANT_KIND_AGENT


async def record_call(settings: Settings, room: str, call_dir: Path, stop: asyncio.Event) -> None:
    """Join hidden, capture target (left) + caller (right) at native rate, write wav+vad."""
    call_dir.mkdir(parents=True, exist_ok=True)
    identity = f"recorder-{call_dir.name}"
    room_client = rtc.Room()
    left: list[np.ndarray] = []
    right: list[np.ndarray] = []
    left_name: str | None = None
    right_name: str | None = None
    streams: list[rtc.AudioStream] = []

    def _assign(p: rtc.RemoteParticipant) -> str | None:
        nonlocal left_name, right_name
        name = p.identity
        attrs = dict(p.attributes or {})
        # LiveKit agents often carry lk.agent_name
        agent_name = attrs.get("lk.agent_name") or attrs.get("agent_name") or ""
        if "target" in agent_name or name.startswith("agent-") and left_name is None and right_name != name:
            if "caller" in agent_name:
                right_name = name
                return "right"
            left_name = left_name or name
            return "left"
        if "caller" in agent_name:
            right_name = name
            return "right"
        # join-order fallback: first agent = target (left), second = caller (right)
        if left_name is None:
            left_name = name
            return "left"
        if right_name is None and name != left_name:
            right_name = name
            return "right"
        if name == left_name:
            return "left"
        if name == right_name:
            return "right"
        return None

    async def _consume(stream: rtc.AudioStream, side: str) -> None:
        buf = left if side == "left" else right
        async for event in stream:
            frame: rtc.AudioFrame = event.frame
            # Prefer int16 PCM; avoid AudioResampler (crashed livekit_ffi on Windows).
            data = np.frombuffer(frame.data, dtype=np.int16).astype(np.float32) / 32768.0
            if frame.num_channels > 1:
                data = data.reshape(-1, frame.num_channels).mean(axis=1)
            # shortcut: native rate kept; pad/trim later assuming ~48k
            if frame.sample_rate != SAMPLE_RATE and frame.sample_rate > 0:
                # naive linear resample without AudioResampler
                ratio = SAMPLE_RATE / frame.sample_rate
                idx = (np.arange(int(len(data) * ratio)) / ratio).astype(np.int64)
                idx = np.clip(idx, 0, len(data) - 1)
                data = data[idx]
            buf.append(data)

    @room_client.on("track_subscribed")
    def _on_track(track: rtc.Track, pub: rtc.TrackPublication, participant: rtc.RemoteParticipant):
        if track.kind != rtc.TrackKind.KIND_AUDIO or not _is_agent(participant):
            return
        side = _assign(participant)
        if side is None:
            return
        stream = rtc.AudioStream(track)
        streams.append(stream)
        asyncio.create_task(_consume(stream, side))

    await room_client.connect(settings.livekit_url, _token(settings, room, identity))
    try:
        await stop.wait()
    finally:
        for s in streams:
            await s.aclose()
        await room_client.disconnect()

    def _cat(chunks: list[np.ndarray]) -> np.ndarray:
        return np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)

    L, R = _cat(left), _cat(right)
    n = max(len(L), len(R), 1)
    if len(L) < n:
        L = np.pad(L, (0, n - len(L)))
    if len(R) < n:
        R = np.pad(R, (0, n - len(R)))
    stereo = np.stack([L, R], axis=1)
    pcm = np.clip(stereo * 32767, -32768, 32767).astype(np.int16)
    wav_path = call_dir / "audio.wav"
    with wave.open(str(wav_path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm.tobytes())
    agent_segs = speech_segments(L, SAMPLE_RATE)
    caller_segs = speech_segments(R, SAMPLE_RATE)
    (call_dir / "vad.json").write_text(
        json.dumps({"agent": agent_segs, "caller": caller_segs, "recorded_at": time.time()},
                   ensure_ascii=False, indent=2),
        encoding="utf-8")
