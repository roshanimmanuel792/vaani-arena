import asyncio
import json
from dataclasses import replace
from pathlib import Path

from arena.config import load_settings
from arena.judge import judge_run
from arena.orchestrator import new_run_id, run_batch, write_json
from arena.personas import load_pool
from arena.repair import _picks_for_call_ids, _rules_before_after, accept, subset_scorecard
from arena.rubric import Rubric, compile_rubric
from arena.score import scorecard

BASELINE = Path("runs/20261118-145304-fdf4")
V1_AFTER = Path("runs/20261204-024138-6b8d")
HISTORY = Path("prompts/history/target_kavya.v6.md")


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
        "repair_attempt": 6, "target_prompt": HISTORY.as_posix(),
        "persona_ids": [p.id for p, _ in picks], "concurrency": 1,
    })
    print(f"running {len(picks)} calls -> {after_dir}", flush=True)
    paths = await run_batch(attempt_settings, picks, after_dir, concurrency=1)
    print(f"batch done {len(paths)}/{len(picks)}", flush=True)

    rubric = compile_rubric(patched, settings=settings)
    # Fair gate vs v1: same R*/T* family, no C* inflation
    rubric = Rubric(prompt_sha=rubric.prompt_sha, rules=[r for r in rubric.rules if not r.id.startswith("C")])
    print("rubric", [r.id for r in rubric.rules], flush=True)
    judge_run(after_dir, rubric, settings=settings)
    after = scorecard(after_dir, rubric)
    write_json(after_dir / "scorecard.json", after)

    before_orig = subset_scorecard(before_full, subset_ids)
    before_v1_s = subset_scorecard(before_v1, subset_ids)
    ok, reason = accept(before_v1_s, after, min_gain=5.0)
    cum = (after.get("run_score") or 0) - (before_orig.get("run_score") or 0)
    report = {
        "baseline_run_id": BASELINE.name,
        "attempt": 6,
        "accepted": ok,
        "reason": reason,
        "fair_hand_rubric": True,
        "demo_stretch_ok": cum >= 15,
        "cumulative_gain_from_m2_subset": round(cum, 1),
        "before_score_orig_subset": before_orig.get("run_score"),
        "before_score_v1_subset": before_v1_s.get("run_score"),
        "after_score": after.get("run_score"),
        "after_run_id": after_id,
        "history_path": HISTORY.as_posix(),
        "error_calls": after.get("error_calls"),
        "calls_scored": after.get("calls_scored"),
        "rules_before_after": _rules_before_after(before_v1, after),
    }
    write_json(BASELINE / "repair_report_v6.json", report)
    if ok:
        Path("prompts/target_kavya.md").write_text(patched, encoding="utf-8")
        print("ACCEPTED v6", flush=True)
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
