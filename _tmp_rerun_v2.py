"""Re-run the v1 repair subset with target_kavya.v2.md and accept vs v1 subset score."""
import asyncio
import json
from dataclasses import replace
from pathlib import Path

from arena.config import load_settings
from arena.judge import judge_run
from arena.orchestrator import new_run_id, run_batch, write_json
from arena.personas import load_pool
from arena.repair import (
    _picks_for_call_ids,
    _rules_before_after,
    accept,
    subset_scorecard,
)
from arena.rubric import compile_rubric
from arena.score import scorecard

BASELINE = Path("runs/20261118-145304-fdf4")  # original for cumulative demo
V1_AFTER = Path("runs/20261204-024138-6b8d")
HISTORY = Path("prompts/history/target_kavya.v2.md")


async def main() -> None:
    settings = load_settings()
    before_full = json.loads((BASELINE / "scorecard.json").read_text(encoding="utf-8"))
    before_v1 = json.loads((V1_AFTER / "scorecard.json").read_text(encoding="utf-8"))
    subset_ids = [p.name for p in sorted(V1_AFTER.iterdir()) if p.is_dir()]
    pool = {p.id: p for p in load_pool(Path("personas/personas.toml"), Path("personas/generated.json"))}
    picks = _picks_for_call_ids(V1_AFTER, subset_ids, pool)
    patched = HISTORY.read_text(encoding="utf-8")
    attempt_settings = replace(settings, target_prompt=HISTORY.resolve())
    after_id = new_run_id()
    after_dir = settings.runs_dir / after_id
    after_dir.mkdir(parents=True, exist_ok=True)
    write_json(after_dir / "run.json", {
        "run_id": after_id, "baseline_run_id": BASELINE.name,
        "repair_attempt": 2, "target_prompt": HISTORY.as_posix(),
        "persona_ids": [p.id for p, _ in picks], "concurrency": 2,
    })
    print(f"running {len(picks)} calls -> {after_dir}")
    await run_batch(attempt_settings, picks, after_dir, concurrency=2)
    rubric = compile_rubric(patched, settings=settings)
    judge_run(after_dir, rubric, settings=settings)
    after = scorecard(after_dir, rubric)
    write_json(after_dir / "scorecard.json", after)
    before_orig_subset = subset_scorecard(before_full, subset_ids)
    before_v1_subset = subset_scorecard(before_v1, subset_ids)
    ok_v1, reason_v1 = accept(before_v1_subset, after, min_gain=5.0)
    cum_gain = (after.get("run_score") or 0) - (before_orig_subset.get("run_score") or 0)
    demo_ok = cum_gain >= 15.0
    report = {
        "baseline_run_id": BASELINE.name,
        "v1_after_run_id": V1_AFTER.name,
        "attempt": 2,
        "accepted": ok_v1,
        "reason": reason_v1,
        "demo_stretch_ok": demo_ok,
        "cumulative_gain_from_m2_subset": round(cum_gain, 1),
        "target_rules": ["R12", "R3", "R4", "R6", "R14"],
        "before_score_orig_subset": before_orig_subset.get("run_score"),
        "before_score_v1_subset": before_v1_subset.get("run_score"),
        "after_score": after.get("run_score"),
        "after_run_id": after_id,
        "history_path": HISTORY.as_posix(),
        "subset_call_ids": subset_ids,
        "rules_before_after": _rules_before_after(before_v1, after),
    }
    write_json(BASELINE / "repair_report_v2.json", report)
    write_json(V1_AFTER / "repair_report_v2.json", report)
    if ok_v1:
        Path("prompts/target_kavya.md").write_text(patched, encoding="utf-8")
        print("ACCEPTED v2 into prompts/target_kavya.md")
    print(json.dumps({
        "accepted": ok_v1, "reason": reason_v1,
        "before_v1": before_v1_subset.get("run_score"),
        "before_orig": before_orig_subset.get("run_score"),
        "after": after.get("run_score"),
        "cumulative": round(cum_gain, 1),
        "demo_stretch_ok": demo_ok,
        "after_run_id": after_id,
    }, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
