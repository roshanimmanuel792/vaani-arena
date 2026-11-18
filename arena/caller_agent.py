import asyncio
import json
import os
from pathlib import Path

from livekit.agents import (
    AgentSession,
    JobContext,
    RunContext,
    cli,
    function_tool,
    inference,
    room_io,
)
from livekit.plugins import google

from arena.agent_base import (
    CALLER_PARTICIPANT_KINDS,
    GEMINI_LIVE_API_VERSION,
    ArenaAgent,
    call_dir_from_metadata,
    new_server,
)
from arena.config import load_settings
from arena.events import EventLog, attach_session_logging
from arena.personas import Persona, caller_instructions, load_personas

server = new_server()
INTERRUPT_DELAY_S = 2.0
MAX_INTERRUPTS = 3


class CallerAgent(ArenaAgent):
    @function_tool
    async def stay_silent(self, context: RunContext) -> None:
        """Stay silent instead of answering. Use when you are distracted and should not reply."""
        self._log.write("tool", name="stay_silent", args={})


def _persona_from_metadata(metadata: str) -> Persona:
    meta = json.loads(metadata) if metadata else {}
    if "persona" in meta:
        return Persona.from_dict(meta["persona"])
    return load_personas(Path("personas/personas.toml"))[os.environ["ARENA_PERSONA"]]


def _arm_interruptions(session: AgentSession, log: EventLog) -> None:
    # Timer barge-in: Gemini realtime only replies after the other side finishes, so instructions alone can't interrupt.
    count = 0

    @session.on("user_state_changed")
    def _on_user(ev) -> None:
        nonlocal count
        if ev.new_state != "speaking" or count >= MAX_INTERRUPTS:
            return

        async def _check() -> None:
            nonlocal count
            await asyncio.sleep(INTERRUPT_DELAY_S)
            # user_state = the other person (target); interrupt only while they are still speaking
            if count >= MAX_INTERRUPTS or session.user_state != "speaking":
                return
            count += 1
            log.write("tool", name="interrupt", args={"n": count})
            session.generate_reply(
                instructions="Cut in now with a short impatient question; don't wait for them to finish."
            )

        asyncio.create_task(_check())


@server.rtc_session(agent_name="vaani-caller")
async def entrypoint(ctx: JobContext) -> None:
    settings = load_settings()
    persona = _persona_from_metadata(ctx.job.metadata)
    call_dir = call_dir_from_metadata(ctx.job.metadata, "caller", settings.runs_dir)
    log = EventLog(call_dir / "events.caller.jsonl", "caller")

    session = AgentSession(
        llm=google.realtime.RealtimeModel(model=settings.caller_model, voice=persona.voice,
                                          api_key=settings.google_api_key, api_version=GEMINI_LIVE_API_VERSION),
        vad=inference.VAD(model="silero"),
    )
    attach_session_logging(session, log)
    if "interrupts" in persona.behaviours:
        _arm_interruptions(session, log)
    # No generate_reply here: the target speaks first and the caller waits for the greeting.
    await session.start(
        agent=CallerAgent(caller_instructions(persona), log),
        room=ctx.room,
        room_options=room_io.RoomOptions(participant_kinds=CALLER_PARTICIPANT_KINDS),
        record=False,  # LiveKit Cloud session recording crashes livekit_ffi.dll on Windows
    )
    log.write("session_started")


if __name__ == "__main__":
    cli.run_app(server)
