import argparse
import asyncio
import hashlib
import json
import sys
import time
from pathlib import Path

from arena.config import load_settings
from arena.judge import judge_run
from arena.orchestrator import (
    new_run_id,
    pick_personas,
    run_batch,
    run_call,
    write_json,
)
from arena.personas import generate_personas, load_personas, load_pool
from arena.repair import repair_run
from arena.rubric import compile_rubric
from arena.score import scorecard

DEFAULT_CONCURRENCY = 2


def _write_run_json(run_dir: Path, run_id: str, settings, persona_ids: list[str], concurrency: int) -> None:
    write_json(run_dir / "run.json", {
        "run_id": run_id, "created_at": time.time(),
        "target_prompt": settings.target_prompt.as_posix(),
        "target_prompt_sha": hashlib.sha256(settings.target_prompt.read_bytes()).hexdigest(),
        "target_model": settings.target_model, "caller_model": settings.caller_model,
        "persona_ids": persona_ids, "concurrency": concurrency})


def _print_call(call_dir: Path) -> None:
    print(f"Call directory: {call_dir}")
    transcript = json.loads((call_dir / "transcript.json").read_text(encoding="utf-8"))
    for turn in transcript["turns"]:
        print(f"[{turn['speaker']}] {turn['text']}")
    print(f"End reason: {transcript['end_reason']}")
    print(json.dumps(json.loads((call_dir / "metrics.json").read_text(encoding="utf-8")), indent=2))


def cmd_call(args: argparse.Namespace) -> None:
    settings = load_settings()
    personas = load_personas(Path(args.personas_file))
    if args.persona not in personas:
        raise SystemExit(f"Unknown persona {args.persona!r}. Known: {', '.join(personas)}")
    persona = personas[args.persona]
    run_id = new_run_id()
    run_dir = settings.runs_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    _write_run_json(run_dir, run_id, settings, [persona.id], DEFAULT_CONCURRENCY)
    _print_call(asyncio.run(run_call(settings, persona, run_dir)))


def cmd_personas(args: argparse.Namespace) -> None:
    settings = load_settings()
    seeds = list(load_personas(Path(args.personas_file)).values())
    out = generate_personas(seeds, args.generate, settings=settings)
    path = Path(args.output)
    path.write_text(json.dumps([p.to_dict() for p in out], ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(out)} personas to {path}")


def cmd_judge(args: argparse.Namespace) -> None:
    settings = load_settings()
    prompt = settings.target_prompt.read_text(encoding="utf-8")
    rubric = compile_rubric(prompt, settings=settings)
    run_dir = settings.runs_dir / args.run_id
    if not run_dir.is_dir():
        raise SystemExit(f"unknown run {args.run_id!r}")
    judge_run(run_dir, rubric, settings=settings)
    print(f"Judged {run_dir}")


def cmd_rubric(args: argparse.Namespace) -> None:
    settings = load_settings()
    prompt = Path(args.prompt).read_text(encoding="utf-8")
    rubric = compile_rubric(prompt, settings=settings, cache_dir=Path(args.cache_dir))
    print(f"prompt_sha={rubric.prompt_sha} rules={len(rubric.rules)}")
    for r in rubric.rules:
        metric = f" metric={r.metric}" if r.metric else ""
        print(f"{r.id}\t{r.severity}\t{r.check}\t{r.kind}\t{r.text}{metric}")


def _print_scorecard(card: dict) -> None:
    print(f"run_score={card['run_score']} calls_scored={card['calls_scored']} "
          f"errors={len(card['error_calls'])} failed_critical={len(card['failed_critical_calls'])}")
    worst = sorted(
        (r for r in card["rules"] if r["pass_rate"] is not None),
        key=lambda r: r["pass_rate"],
    )[:3]
    for r in worst:
        print(f"worst {r['rule_id']} pass_rate={r['pass_rate']:.2f} failing={r['failing_calls']}")


def cmd_repair(args: argparse.Namespace) -> None:
    settings = load_settings()
    run_dir = settings.runs_dir / args.run_id
    if not (run_dir / "scorecard.json").is_file():
        raise SystemExit(f"run {args.run_id!r} needs scorecard.json")
    report = asyncio.run(repair_run(
        settings, run_dir, max_attempts=args.max_attempts, concurrency=args.concurrency))
    print(json.dumps(report, ensure_ascii=False, indent=2))


def cmd_run(args: argparse.Namespace) -> None:
    settings = load_settings()
    pool = load_pool(Path(args.personas_file), Path(args.generated_file))
    picks = pick_personas(pool, args.n)
    run_id = new_run_id()
    run_dir = settings.runs_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    _write_run_json(run_dir, run_id, settings, [p.id for p, _ in picks], args.concurrency)
    paths = asyncio.run(run_batch(settings, picks, run_dir, concurrency=args.concurrency))
    print(f"Run directory: {run_dir} ({len(paths)}/{args.n} calls ok)")
    for call_dir in paths:
        meta = json.loads((call_dir / "meta.json").read_text(encoding="utf-8"))
        print(f"{meta['call_id']}: {meta.get('end_reason')} status={meta.get('status')}")
    prompt = settings.target_prompt.read_text(encoding="utf-8")
    rubric = compile_rubric(prompt, settings=settings)
    judge_run(run_dir, rubric, settings=settings)
    card = scorecard(run_dir, rubric)
    write_json(run_dir / "scorecard.json", card)
    _print_scorecard(card)


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows redirects default to cp1252, which can't print Tamil
    parser = argparse.ArgumentParser(prog="arena")
    sub = parser.add_subparsers(dest="command", required=True)
    call = sub.add_parser("call", help="run one synthetic call against the target agent")
    call.add_argument("--persona", required=True)
    call.add_argument("--personas-file", default="personas/personas.toml")
    call.set_defaults(func=cmd_call)
    run = sub.add_parser("run", help="run N synthetic calls (two at a time by default)")
    run.add_argument("--n", type=int, required=True)
    run.add_argument("--concurrency", type=int, default=DEFAULT_CONCURRENCY)
    run.add_argument("--personas-file", default="personas/personas.toml")
    run.add_argument("--generated-file", default="personas/generated.json")
    run.set_defaults(func=cmd_run)
    personas = sub.add_parser("personas", help="generate persona variations with the judge model")
    personas.add_argument("--generate", type=int, required=True)
    personas.add_argument("--personas-file", default="personas/personas.toml")
    personas.add_argument("--output", default="personas/generated.json")
    personas.set_defaults(func=cmd_personas)
    rubric = sub.add_parser("rubric", help="compile or load the rubric from the target prompt")
    rubric.add_argument("--prompt", default="prompts/target_kavya.md")
    rubric.add_argument("--cache-dir", default="rubrics")
    rubric.set_defaults(func=cmd_rubric)
    judge = sub.add_parser("judge", help="judge every call in a run against the rubric")
    judge.add_argument("run_id")
    judge.set_defaults(func=cmd_judge)
    repair = sub.add_parser("repair", help="propose prompt patches and re-run a focused subset")
    repair.add_argument("run_id")
    repair.add_argument("--max-attempts", type=int, default=3)
    repair.add_argument("--concurrency", type=int, default=DEFAULT_CONCURRENCY)
    repair.set_defaults(func=cmd_repair)
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
