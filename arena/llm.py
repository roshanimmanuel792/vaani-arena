import json
import time

from google import genai
from google.genai import types

from arena.config import ConfigError, Settings


def _is_retryable(e: Exception) -> bool:
    code = getattr(e, "code", None) or getattr(getattr(e, "response", None), "status_code", None)
    if code in (429, 503):
        return True
    name = type(e).__name__
    return name in ("RemoteProtocolError", "ConnectError", "ReadTimeout", "WriteTimeout", "ConnectTimeout")


def complete_json(prompt: str, schema: dict, *, settings: Settings, client=None, max_retries: int = 4) -> dict:
    if not settings.judge_model:
        raise ConfigError("JUDGE_MODEL is required for LLM calls (set it in .env)")
    client = client or genai.Client(
        api_key=settings.google_api_key,
        http_options=types.HttpOptions(api_version="v1beta"),
    )
    config = types.GenerateContentConfig(
        temperature=0,
        response_mime_type="application/json",
        response_json_schema=schema,
    )
    last: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            resp = client.models.generate_content(
                model=settings.judge_model, contents=prompt, config=config)
            return json.loads(resp.text)
        except Exception as e:
            last = e
            if not _is_retryable(e) or attempt == max_retries:
                raise
            time.sleep(2 ** (attempt + 1))  # 2, 4, 8, 16 s
    raise last  # pragma: no cover
