import json
import time
from pathlib import Path
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from livekit.agents import AgentSession


class EventLog:
    def __init__(self, path: Path, side: Literal["target", "caller"]) -> None:
        self.path = Path(path)
        self.side = side
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, type: str, **fields) -> None:
        line = json.dumps({"t": time.time(), "side": self.side, "type": type, **fields}, ensure_ascii=False)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def read_events(path: Path) -> list[dict]:
    if not Path(path).exists():
        return []
    events = []
    # errors="replace": a line cut mid-character must fail JSON parsing, not crash the whole read.
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue  # blank line, or a partial line left by a crashed worker
        if isinstance(event, dict) and "t" in event and "type" in event:
            events.append(event)
    return events


def attach_session_logging(session: "AgentSession", log: EventLog) -> None:
    @session.on("agent_state_changed")
    def _agent_state(ev) -> None:
        log.write("agent_state", old=ev.old_state, new=ev.new_state)

    @session.on("user_state_changed")
    def _user_state(ev) -> None:
        log.write("user_state", old=ev.old_state, new=ev.new_state)

    @session.on("conversation_item_added")
    def _item(ev) -> None:
        if getattr(ev.item, "type", None) == "message":
            log.write("message", role=ev.item.role, text=ev.item.text_content or "",
                      interrupted=ev.item.interrupted)

    @session.on("close")
    def _close(ev) -> None:
        log.write("session_closed", reason=ev.reason.value if ev.reason else None)
