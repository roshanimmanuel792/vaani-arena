
import pytest

from arena.config import ConfigError, load_settings
from arena.llm import complete_json

REQUIRED = {"LIVEKIT_URL": "wss://x.livekit.cloud", "LIVEKIT_API_KEY": "k",
            "LIVEKIT_API_SECRET": "s", "GOOGLE_API_KEY": "g"}
SCHEMA = {"type": "object", "properties": {"a": {"type": "integer"}}, "required": ["a"]}


class FakeResp:
    def __init__(self, text):
        self.text = text


class FakeModels:
    def __init__(self, texts=None, errors=None):
        self.texts = list(texts or [])
        self.errors = list(errors or [])
        self.calls = 0

    def generate_content(self, **kwargs):
        self.calls += 1
        if self.errors:
            raise self.errors.pop(0)
        return FakeResp(self.texts.pop(0) if self.texts else '{"a": 1}')


class FakeClient:
    def __init__(self, models):
        self.models = models


def test_complete_json_parses_response():
    settings = load_settings({**REQUIRED, "JUDGE_MODEL": "gemini-3.8-flash"})
    client = FakeClient(FakeModels(texts=['{"a": 1}']))
    assert complete_json("Return a", SCHEMA, settings=settings, client=client) == {"a": 1}


def test_complete_json_retries_on_429(monkeypatch):
    class ClientError(Exception):
        def __init__(self, code):
            self.code = code
            super().__init__(f"HTTP {code}")

    sleeps = []
    monkeypatch.setattr("arena.llm.time.sleep", lambda s: sleeps.append(s))
    settings = load_settings({**REQUIRED, "JUDGE_MODEL": "gemini-3.8-flash"})
    models = FakeModels(texts=['{"a": 1}'], errors=[ClientError(429), ClientError(429)])
    # Patch the isinstance check path by putting ClientError on genai.errors
    import arena.llm as llm_mod
    monkeypatch.setattr(llm_mod, "_is_retryable", lambda e: getattr(e, "code", None) in (429, 503))
    assert complete_json("x", SCHEMA, settings=settings, client=FakeClient(models)) == {"a": 1}
    assert models.calls == 3
    assert sleeps == [2, 4]


def test_complete_json_requires_judge_model():
    settings = load_settings(REQUIRED)
    with pytest.raises(ConfigError, match="JUDGE_MODEL"):
        complete_json("x", SCHEMA, settings=settings, client=FakeClient(FakeModels()))
