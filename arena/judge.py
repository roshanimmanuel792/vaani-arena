import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from arena.rubric import METRIC_THRESHOLDS, Rubric, Rule

if TYPE_CHECKING:
    from arena.config import Settings

VERDICTS = frozenset({"pass", "fail", "not_applicable", "judge_error"})

JUDGE_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "verdicts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "rule_id": {"type": "string"},
                    "verdict": {"type": "string"},
                    "evidence": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "turn": {"type": "integer"},
                                "quote": {"type": "string"},
                            },
                            "required": ["turn", "quote"],
                        },
                    },
                    "reason": {"type": "string"},
                },
                "required": ["rule_id", "verdict", "evidence", "reason"],
            },
        },
    },
    "required": ["verdicts"],
}


@dataclass
class Verdict:
    rule_id: str
    verdict: Literal["pass", "fail", "not_applicable", "judge_error"]
    evidence: list[dict] = field(default_factory=list)
    reason: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def validate_verdict(v: dict, transcript: dict) -> str | None:
    verdict = v.get("verdict")
    if verdict not in VERDICTS:
        return f"unknown verdict {verdict!r}"
    if verdict in ("not_applicable", "judge_error"):
        return None
    evidence = v.get("evidence") or []
    if not evidence:
        return f"rule {v.get('rule_id')}: pass/fail needs evidence"
    turns = {t["i"]: t for t in transcript.get("turns", [])}
    for item in evidence:
        turn_i = item.get("turn")
        quote = item.get("quote", "")
        if turn_i not in turns:
            return f"rule {v.get('rule_id')}: turn {turn_i} missing"
        if quote not in turns[turn_i]["text"]:
            return f"rule {v.get('rule_id')}: quote not substring of turn {turn_i}"
    return None


def metric_verdict(rule: Rule, metrics: dict) -> Verdict:
    value = metrics.get(rule.metric) if rule.metric else None
    if value is None:
        return Verdict(rule.id, "not_applicable", reason=f"{rule.metric} is null")
    ok = METRIC_THRESHOLDS[rule.metric](value)
    return Verdict(
        rule.id, "pass" if ok else "fail",
        evidence=[{"metric": rule.metric, "value": value}],
        reason=f"{rule.metric}={value}",
    )


def _judge_prompt(transcript: dict, rules: list[Rule], *, errors: list[str] | None = None) -> str:
    lines = [
        "Judge only the agent's turns against these rubric rules.",
        ("Caller lines may appear in Tamil or Devanagari script even when spoken as Tanglish or Hinglish; "
         "judge language rules on vocabulary, not on script."),
        "Quotes must be copied character for character from the turn's text.",
        "Use not_applicable when the rule's trigger never happened.",
        "Fail a rule if ANY agent turn breaks it, even if a later turn fixes it.",
        ("R14 fail example: after the caller asks how you got their number or to stop calling, "
         "the agent asks when to call back (e.g. 'eppo call pannalam') instead of only apologising and ending."),
        "Return JSON verdicts for every listed rule_id.",
        "",
        "RULES:",
        json.dumps([asdict(r) for r in rules], ensure_ascii=False, indent=2),
        "",
        "TRANSCRIPT:",
        json.dumps(transcript, ensure_ascii=False, indent=2),
    ]
    if errors:
        lines += ["", "Previous verdicts failed validation. Fix only these:", *errors]
    return "\n".join(lines)


def judge_call(transcript: dict, metrics: dict, rubric: Rubric, *, settings: "Settings",
               complete=None) -> list[Verdict]:
    from arena.llm import complete_json
    complete = complete or complete_json
    llm_rules = [r for r in rubric.rules if r.check == "llm"]
    metric_rules = [r for r in rubric.rules if r.check == "metric"]
    out: dict[str, Verdict] = {}
    for r in metric_rules:
        out[r.id] = metric_verdict(r, metrics)
    if not llm_rules:
        return [out[r.id] for r in rubric.rules if r.id in out]

    raw = complete(_judge_prompt(transcript, llm_rules), JUDGE_JSON_SCHEMA, settings=settings)
    by_id = {v["rule_id"]: v for v in raw.get("verdicts", [])}
    bad: list[str] = []
    for r in llm_rules:
        v = by_id.get(r.id)
        if v is None:
            bad.append(f"{r.id}: missing from response")
            continue
        err = validate_verdict(v, transcript)
        if err:
            bad.append(err)
        else:
            out[r.id] = Verdict(r.id, v["verdict"], list(v.get("evidence") or []), v.get("reason") or "")

    if bad:
        raw2 = complete(
            _judge_prompt(transcript, llm_rules, errors=bad), JUDGE_JSON_SCHEMA, settings=settings)
        by_id2 = {v["rule_id"]: v for v in raw2.get("verdicts", [])}
        for r in llm_rules:
            if r.id in out:
                continue
            v = by_id2.get(r.id)
            if v is None or validate_verdict(v, transcript):
                out[r.id] = Verdict(r.id, "judge_error", reason="; ".join(bad))
            else:
                out[r.id] = Verdict(r.id, v["verdict"], list(v.get("evidence") or []), v.get("reason") or "")

    return [out[r.id] for r in rubric.rules]


def agreement(verdicts: list[Verdict], labels: dict[str, str]) -> float:
    if not labels:
        return 1.0
    matched = 0
    for rule_id, label in labels.items():
        v = next((x for x in verdicts if x.rule_id == rule_id), None)
        if v is not None and v.verdict == label:
            matched += 1
    return matched / len(labels)


def judge_run(run_dir: Path, rubric: Rubric, *, settings: "Settings") -> None:
    for call_dir in sorted(p for p in run_dir.iterdir() if p.is_dir()):
        tpath = call_dir / "transcript.json"
        if not tpath.exists():
            continue
        transcript = json.loads(tpath.read_text(encoding="utf-8"))
        mpath = call_dir / "metrics.json"
        metrics = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else {}
        verdicts = judge_call(transcript, metrics, rubric, settings=settings)
        (call_dir / "verdicts.json").write_text(
            json.dumps([v.to_dict() for v in verdicts], ensure_ascii=False, indent=2),
            encoding="utf-8")
