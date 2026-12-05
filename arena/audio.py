import numpy as np

from arena.metrics import TALK_OVER_MS, CallMetrics, percentile


def speech_segments(
    samples: np.ndarray,
    sample_rate: int,
    frame_ms: int = 20,
    threshold_db: float = -40.0,
    min_speech_ms: int = 200,
    hangover_ms: int = 300,
) -> list[tuple[float, float]]:
    if samples.size == 0:
        return []
    frame = max(1, int(sample_rate * frame_ms / 1000))
    min_frames = max(1, int(min_speech_ms / frame_ms))
    hang_frames = max(0, int(hangover_ms / frame_ms))
    thresh = 10 ** (threshold_db / 20)
    # energy per frame
    n = len(samples) // frame
    if n == 0:
        return []
    frames = samples[: n * frame].reshape(n, frame)
    rms = np.sqrt(np.mean(frames.astype(np.float64) ** 2, axis=1))
    active = rms >= thresh
    segs: list[tuple[float, float]] = []
    i = 0
    while i < n:
        if not active[i]:
            i += 1
            continue
        start = i
        end = i
        silent = 0
        while end < n:
            if active[end]:
                silent = 0
            else:
                silent += 1
                if silent > hang_frames:
                    end -= silent
                    break
            end += 1
        if end - start + 1 >= min_frames:
            segs.append((start * frame_ms / 1000, (end + 1) * frame_ms / 1000))
        i = max(end + 1, start + 1)
    return segs


def audio_metrics(
    agent_segs: list[tuple[float, float]],
    caller_segs: list[tuple[float, float]],
    started_at: float,
    ended_at: float,
) -> CallMetrics:
    gaps: list[int] = []
    for a_start, _a_end in agent_segs:
        prior = [c_end for _c_start, c_end in caller_segs if c_end <= a_start]
        if not prior:
            continue
        gaps.append(round((a_start - max(prior)) * 1000))
    agent_s = sum(e - s for s, e in agent_segs)
    caller_s = sum(e - s for s, e in caller_segs)
    return CallMetrics(
        response_gaps_ms=gaps,
        response_gap_p50_ms=percentile(gaps, 50),
        response_gap_p95_ms=percentile(gaps, 95),
        talk_over_count=sum(g < TALK_OVER_MS for g in gaps),
        agent_turns=len(agent_segs),
        caller_turns=len(caller_segs),
        call_seconds=round(ended_at - started_at, 2),
        talk_ratio=round(agent_s / (agent_s + caller_s), 2) if agent_s + caller_s > 0 else None,
        source="audio",
    )
