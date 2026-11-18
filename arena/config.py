import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

REQUIRED = ("LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET", "GOOGLE_API_KEY")


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Settings:
    livekit_url: str
    livekit_api_key: str
    livekit_api_secret: str
    google_api_key: str
    target_model: str
    target_voice: str
    caller_model: str
    target_prompt: Path
    runs_dir: Path
    user_away_timeout: float
    judge_model: str | None


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    if env is None:
        load_dotenv()
        env = os.environ
    missing = [name for name in REQUIRED if not env.get(name)]
    if missing:
        raise ConfigError(f"Missing required environment variables: {', '.join(missing)}")
    return Settings(
        livekit_url=env["LIVEKIT_URL"],
        livekit_api_key=env["LIVEKIT_API_KEY"],
        livekit_api_secret=env["LIVEKIT_API_SECRET"],
        google_api_key=env["GOOGLE_API_KEY"],
        target_model=env.get("TARGET_MODEL") or "gemini-3.8-live",
        target_voice=env.get("TARGET_VOICE") or "Aoede",
        caller_model=env.get("CALLER_MODEL") or "gemini-3.8-live",
        target_prompt=Path(env.get("TARGET_PROMPT") or "prompts/target_kavya.md"),
        runs_dir=Path(env.get("RUNS_DIR") or "runs"),
        user_away_timeout=float(env.get("USER_AWAY_TIMEOUT") or 6.0),
        judge_model=env.get("JUDGE_MODEL") or None,
    )
