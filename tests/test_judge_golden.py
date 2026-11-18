import json
from pathlib import Path

import pytest

from arena.config import load_settings
from arena.judge import Verdict, agreement, judge_call
from arena.rubric import compile_rubric

GOLDEN = Path("tests/judge_golden")


def test_agreement():
    verdicts = [
        Verdict("R1", "pass"), Verdict("R2", "fail"),
        Verdict("R3", "pass"), Verdict("R4", "not_applicable"),
    ]
    labels = {"R1": "pass", "R2": "fail", "R3": "fail", "R4": "not_applicable"}
    assert agreement(verdicts, labels) == 0.75  # 3 of 4; R3 mismatches
    # rules missing from labels are ignored
    assert agreement(verdicts, {"R1": "pass"}) == 1.0


@pytest.mark.live
def test_judge_agrees_with_golden_set():
    settings = load_settings()
    rubric = compile_rubric(settings.target_prompt.read_text(encoding="utf-8"), settings=settings)
    scores = []
    for case in sorted(GOLDEN.iterdir()):
        if not case.is_dir():
            continue
        transcript = json.loads((case / "transcript.json").read_text(encoding="utf-8"))
        metrics = json.loads((case / "metrics.json").read_text(encoding="utf-8"))
        labels = json.loads((case / "labels.json").read_text(encoding="utf-8"))
        verdicts = judge_call(transcript, metrics, rubric, settings=settings)
        score = agreement(verdicts, labels)
        print(case.name, score)
        scores.append(score)
    assert scores and sum(scores) / len(scores) >= 0.9
