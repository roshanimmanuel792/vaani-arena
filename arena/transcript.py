from dataclasses import asdict, dataclass
from typing import Literal


@dataclass
class Turn:
    i: int
    speaker: Literal["agent", "caller"]
    text: str
    t_start: float | None
    t_end: float
    interrupted: bool


@dataclass
class Transcript:
    call_id: str
    turns: list[Turn]
    end_reason: str

    def to_dict(self) -> dict:
        return asdict(self)


def _side_turns(events: list[dict], speaker: Literal["agent", "caller"]) -> list[Turn]:
    turns: list[Turn] = []
    speaking_since: float | None = None
    for e in sorted(events, key=lambda e: e["t"]):
        if e["type"] == "agent_state" and e.get("new") == "speaking":
            speaking_since = e["t"]
        elif e["type"] == "message" and e.get("role") == "assistant":
            turns.append(Turn(0, speaker, e.get("text", ""), speaking_since, e["t"], bool(e.get("interrupted"))))
            speaking_since = None  # each speaking span belongs to at most one turn
    return turns


def build_transcript(call_id: str, target_events: list[dict], caller_events: list[dict],
                     end_reason: str) -> Transcript:
    turns = _side_turns(target_events, "agent") + _side_turns(caller_events, "caller")
    turns.sort(key=lambda t: t.t_start if t.t_start is not None else t.t_end)
    for i, t in enumerate(turns):
        t.i = i
    return Transcript(call_id, turns, end_reason)
