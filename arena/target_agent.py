from livekit.agents import AgentSession, JobContext, cli, inference, room_io
from livekit.plugins import google

from arena.agent_base import (
    GEMINI_LIVE_API_VERSION,
    TARGET_PARTICIPANT_KINDS,
    ArenaAgent,
    call_dir_from_metadata,
    new_server,
)
from arena.config import load_settings
from arena.events import EventLog, attach_session_logging

server = new_server()


@server.rtc_session(agent_name="vaani-target")
async def entrypoint(ctx: JobContext) -> None:
    settings = load_settings()
    call_dir = call_dir_from_metadata(ctx.job.metadata, "target", settings.runs_dir)
    log = EventLog(call_dir / "events.target.jsonl", "target")
    prompt_text = settings.target_prompt.read_text(encoding="utf-8")

    session = AgentSession(
        llm=google.realtime.RealtimeModel(model=settings.target_model, voice=settings.target_voice,
                                          api_key=settings.google_api_key, api_version=GEMINI_LIVE_API_VERSION),
        user_away_timeout=settings.user_away_timeout,
        # Explicit, because the default VAD is dropped for realtime models; Gemini reports caller speech only
        # once the turn ends, so without a local VAD the away timer fires while the caller is still talking.
        vad=inference.VAD(model="silero"),
    )
    attach_session_logging(session, log)

    @session.on("user_state_changed")
    def _on_away(ev) -> None:
        if ev.new_state == "away":
            session.generate_reply(instructions="The caller has gone silent. Follow rule R10.")

    await session.start(
        agent=ArenaAgent(prompt_text, log),
        room=ctx.room,
        room_options=room_io.RoomOptions(participant_kinds=TARGET_PARTICIPANT_KINDS),
        record=False,  # LiveKit Cloud session recording crashes livekit_ffi.dll on Windows (resampler in encoder thread)
    )
    log.write("session_started")
    await session.generate_reply(instructions="Start the call now, following rules R1 and R2.")


if __name__ == "__main__":
    cli.run_app(server)
