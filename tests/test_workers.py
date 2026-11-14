import importlib
import os
import sys

import dotenv.main
import pytest


@pytest.mark.parametrize("module", ["arena.target_agent", "arena.caller_agent"])
def test_worker_loads_dotenv_before_creating_server(module, tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("LIVEKIT_URL=wss://from-dotenv.livekit.cloud\n", encoding="utf-8")
    monkeypatch.setattr(dotenv.main, "find_dotenv", lambda *a, **k: str(env_file))
    saved = os.environ.pop("LIVEKIT_URL", None)
    sys.modules.pop(module, None)  # a fresh import runs the module body exactly once, in source order
    try:
        worker = importlib.import_module(module)
        assert worker.server._ws_url == "wss://from-dotenv.livekit.cloud"
    finally:
        os.environ.pop("LIVEKIT_URL", None)
        if saved is not None:
            os.environ["LIVEKIT_URL"] = saved
