import json
import os
from pathlib import Path

from livekit.agents import AgentSession, JobContext, cli, room_io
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


def _persona_from_metadata(metadata: str) -> Persona:
    meta = json.loads(metadata) if metadata else {}
    if "persona" in meta:
        return Persona.from_dict(meta["persona"])
    return load_personas(Path("personas/personas.toml"))[os.environ["ARENA_PERSONA"]]


@server.rtc_session(agent_name="vaani-caller")
async def entrypoint(ctx: JobContext) -> None:
    settings = load_settings()
    persona = _persona_from_metadata(ctx.job.metadata)
    call_dir = call_dir_from_metadata(ctx.job.metadata, "caller", settings.runs_dir)
    log = EventLog(call_dir / "events.caller.jsonl", "caller")

    session = AgentSession(
        llm=google.realtime.RealtimeModel(model=settings.caller_model, voice=persona.voice,
                                          api_key=settings.google_api_key, api_version=GEMINI_LIVE_API_VERSION),
    )
    attach_session_logging(session, log)
    # No generate_reply here: the target speaks first and the caller waits for the greeting.
    await session.start(
        agent=ArenaAgent(caller_instructions(persona), log),
        room=ctx.room,
        room_options=room_io.RoomOptions(participant_kinds=CALLER_PARTICIPANT_KINDS),
        record=False,  # LiveKit Cloud session recording crashes livekit_ffi.dll on Windows (resampler in encoder thread)
    )
    log.write("session_started")


if __name__ == "__main__":
    cli.run_app(server)
