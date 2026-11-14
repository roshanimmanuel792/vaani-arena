import json
from datetime import datetime
from pathlib import Path

from livekit import rtc
from livekit.agents import Agent, RunContext, function_tool, get_job_context

from arena.events import EventLog

# Both agents are AGENT participants; without AGENT here they can't hear each other.
TARGET_PARTICIPANT_KINDS = [
    rtc.ParticipantKind.PARTICIPANT_KIND_AGENT,
    rtc.ParticipantKind.PARTICIPANT_KIND_STANDARD,
    rtc.ParticipantKind.PARTICIPANT_KIND_SIP,
]
# The caller links only to the target, never to a human observer or the recorder.
CALLER_PARTICIPANT_KINDS = [rtc.ParticipantKind.PARTICIPANT_KIND_AGENT]


class ArenaAgent(Agent):
    def __init__(self, instructions: str, log: EventLog) -> None:
        super().__init__(instructions=instructions)
        self._log = log

    @function_tool
    async def end_call(self, context: RunContext) -> None:
        """End the phone call. Call this only after you have said your final sentence."""
        self._log.write("tool", name="end_call", args={})
        await context.wait_for_playout()
        await get_job_context().delete_room()


def call_dir_from_metadata(metadata: str, side: str, runs_dir: Path) -> Path:
    meta = json.loads(metadata) if metadata else {}
    if meta.get("call_dir"):
        return Path(meta["call_dir"])
    return runs_dir / "manual" / datetime.now().strftime("%Y%m%d-%H%M%S")
