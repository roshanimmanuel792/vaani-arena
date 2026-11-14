import math
from dataclasses import asdict, dataclass

from arena.transcript import Transcript

TALK_OVER_MS = -200


@dataclass
class CallMetrics:
    response_gaps_ms: list[int]
    response_gap_p50_ms: int | None
    response_gap_p95_ms: int | None
    talk_over_count: int
    agent_turns: int
    caller_turns: int
    call_seconds: float
    talk_ratio: float | None
    source: str = "events"

    def to_dict(self) -> dict:
        return asdict(self)


def response_gaps_ms(t: Transcript) -> list[int]:
    gaps = []
    for prev, turn in zip(t.turns, t.turns[1:]):
        if turn.speaker == "agent" and prev.speaker == "caller" and turn.t_start is not None:
            gaps.append(round((turn.t_start - prev.t_end) * 1000))
    return gaps


def percentile(values: list[int], p: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(math.ceil(p / 100 * len(ordered)) - 1, 0)]


def _speaking_seconds(t: Transcript, speaker: str) -> float:
    return sum(x.t_end - x.t_start for x in t.turns if x.speaker == speaker and x.t_start is not None)


def call_metrics(t: Transcript, started_at: float, ended_at: float) -> CallMetrics:
    gaps = response_gaps_ms(t)
    agent_s, caller_s = _speaking_seconds(t, "agent"), _speaking_seconds(t, "caller")
    return CallMetrics(
        response_gaps_ms=gaps,
        response_gap_p50_ms=percentile(gaps, 50),
        response_gap_p95_ms=percentile(gaps, 95),
        talk_over_count=sum(g < TALK_OVER_MS for g in gaps),
        agent_turns=sum(x.speaker == "agent" for x in t.turns),
        caller_turns=sum(x.speaker == "caller" for x in t.turns),
        call_seconds=round(ended_at - started_at, 2),
        talk_ratio=round(agent_s / (agent_s + caller_s), 2) if agent_s + caller_s > 0 else None,
    )
