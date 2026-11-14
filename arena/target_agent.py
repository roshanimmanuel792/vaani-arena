from dotenv import load_dotenv
from livekit.agents import AgentServer, AgentSession, JobContext, cli, room_io
from livekit.plugins import google

from arena.agent_base import (
    TARGET_PARTICIPANT_KINDS,
    ArenaAgent,
    call_dir_from_metadata,
)
from arena.config import load_settings
from arena.events import EventLog, attach_session_logging

load_dotenv()  # AgentServer() reads LIVEKIT_* from os.environ when it is created
server = AgentServer()


@server.rtc_session(agent_name="vaani-target")
async def entrypoint(ctx: JobContext) -> None:
    settings = load_settings()
    call_dir = call_dir_from_metadata(ctx.job.metadata, "target", settings.runs_dir)
    log = EventLog(call_dir / "events.target.jsonl", "target")
    prompt_text = settings.target_prompt.read_text(encoding="utf-8")

    session = AgentSession(
        llm=google.realtime.RealtimeModel(model=settings.target_model, voice=settings.target_voice,
                                          api_key=settings.google_api_key),
        user_away_timeout=settings.user_away_timeout,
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
    )
    log.write("session_started")
    await session.generate_reply(instructions="Start the call now, following rules R1 and R2.")


if __name__ == "__main__":
    cli.run_app(server)
