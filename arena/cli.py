import argparse
import asyncio
import hashlib
import json
import sys
import time
from pathlib import Path

from arena.config import load_settings
from arena.orchestrator import new_run_id, run_call, write_json
from arena.personas import load_personas

DEFAULT_CONCURRENCY = 2


def cmd_call(args: argparse.Namespace) -> None:
    settings = load_settings()
    personas = load_personas(Path(args.personas_file))
    if args.persona not in personas:
        raise SystemExit(f"Unknown persona {args.persona!r}. Known: {', '.join(personas)}")
    persona = personas[args.persona]
    run_id = new_run_id()
    run_dir = settings.runs_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    write_json(run_dir / "run.json", {
        "run_id": run_id, "created_at": time.time(),
        "target_prompt": settings.target_prompt.as_posix(),
        "target_prompt_sha": hashlib.sha256(settings.target_prompt.read_bytes()).hexdigest(),
        "target_model": settings.target_model, "caller_model": settings.caller_model,
        "persona_ids": [persona.id], "concurrency": DEFAULT_CONCURRENCY})

    call_dir = asyncio.run(run_call(settings, persona, run_dir))
    print(f"Call directory: {call_dir}")
    transcript = json.loads((call_dir / "transcript.json").read_text(encoding="utf-8"))
    for turn in transcript["turns"]:
        print(f"[{turn['speaker']}] {turn['text']}")
    print(f"End reason: {transcript['end_reason']}")
    print(json.dumps(json.loads((call_dir / "metrics.json").read_text(encoding="utf-8")), indent=2))


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows redirects default to cp1252, which can't print Tamil
    parser = argparse.ArgumentParser(prog="arena")
    sub = parser.add_subparsers(dest="command", required=True)
    call = sub.add_parser("call", help="run one synthetic call against the target agent")
    call.add_argument("--persona", required=True)
    call.add_argument("--personas-file", default="personas/personas.toml")
    call.set_defaults(func=cmd_call)
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
