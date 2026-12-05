import numpy as np

from arena.audio import audio_metrics, speech_segments
from arena.metrics import CallMetrics


def _tone(sr: int, seconds: float, freq: float = 440.0) -> np.ndarray:
    t = np.arange(int(sr * seconds)) / sr
    return (0.2 * np.sin(2 * np.pi * freq * t)).astype(np.float32)


def test_speech_segments_finds_tone_bursts():
    sr = 16000
    samples = np.concatenate([
        np.zeros(sr, dtype=np.float32),
        _tone(sr, 0.5),
        np.zeros(sr, dtype=np.float32),
    ])
    segs = speech_segments(samples, sr)
    assert len(segs) == 1
    start, end = segs[0]
    assert abs(start - 1.0) < 0.05
    assert abs(end - 1.5) < 0.05


def test_speech_segments_ignores_short_clicks():
    sr = 16000
    samples = np.concatenate([
        np.zeros(sr, dtype=np.float32),
        _tone(sr, 0.05),
        np.zeros(sr, dtype=np.float32),
    ])
    assert speech_segments(samples, sr) == []


def test_audio_metrics_gap():
    # caller speaks 0-1s, agent responds 1.5-2.5s → gap 500ms
    agent = [(1.5, 2.5)]
    caller = [(0.0, 1.0)]
    m = audio_metrics(agent, caller, started_at=100.0, ended_at=105.0)
    assert isinstance(m, CallMetrics)
    assert m.source == "audio"
    assert m.response_gaps_ms == [500]
    assert m.talk_over_count == 0
    assert m.talk_ratio == 0.5
