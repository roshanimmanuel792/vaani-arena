import asyncio
import json
import os
from pathlib import Path

import pytest

from arena.config import load_settings
from arena.orchestrator import new_run_id, run_call
from arena.personas import load_personas

SEED = Path("personas/personas.toml")

pytestmark = pytest.mark.skipif(os.environ.get("RUN_LIVE") != "1", reason="set RUN_LIVE=1 to run live calls")


@pytest.mark.live
def test_one_real_call():
    settings = load_settings()
    tmp_run_dir = settings.runs_dir / f"live-{new_run_id()}"
    call_dir = asyncio.run(run_call(settings, load_personas(SEED)["p01_tanglish_investor"], tmp_run_dir))
    t = json.loads((call_dir / "transcript.json").read_text(encoding="utf-8"))
    assert len(t["turns"]) >= 4 and t["turns"][0]["speaker"] == "agent"
    assert t["end_reason"] in {"hangup_agent", "hangup_caller"}
    assert json.loads((call_dir / "metrics.json").read_text(encoding="utf-8"))["response_gaps_ms"]
