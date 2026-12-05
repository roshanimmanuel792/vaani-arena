import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from arena.config import Settings

KINDS = frozenset({"must", "must_not", "order", "conditional"})
SEVERITIES = frozenset({"critical", "major", "minor"})
CHECKS = frozenset({"llm", "metric"})

METRIC_THRESHOLDS: dict[str, Callable[[float], bool]] = {
    "response_gap_p50_ms": lambda v: v <= 1200,
    "response_gap_p95_ms": lambda v: v <= 2500,
    "talk_over_count": lambda v: v == 0,
    "talk_ratio": lambda v: 0.35 <= v <= 0.65,
}

RUBRIC_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "rules": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "text": {"type": "string"},
                    "kind": {"type": "string"},
                    "trigger": {"type": "string"},
                    "severity": {"type": "string"},
                    "check": {"type": "string"},
                    "metric": {"type": ["string", "null"]},
                },
                "required": ["id", "text", "kind", "trigger", "severity", "check"],
            },
        },
    },
    "required": ["rules"],
}


@dataclass(frozen=True)
class Rule:
    id: str
    text: str
    kind: Literal["must", "must_not", "order", "conditional"]
    trigger: str
    severity: Literal["critical", "major", "minor"]
    check: Literal["llm", "metric"]
    metric: str | None = None


@dataclass
class Rubric:
    prompt_sha: str
    rules: list[Rule] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"prompt_sha": self.prompt_sha, "rules": [asdict(r) for r in self.rules]}

    @classmethod
    def from_dict(cls, d: dict) -> "Rubric":
        return cls(prompt_sha=d["prompt_sha"], rules=[Rule(**r) for r in d["rules"]])


def prompt_sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def _validate_rules(rules: list[Rule]) -> None:
    ids = [r.id for r in rules]
    if len(ids) != len(set(ids)):
        raise ValueError(f"duplicate rule ids: {ids}")
    for r in rules:
        if r.kind not in KINDS:
            raise ValueError(f"rule {r.id}: unknown kind {r.kind!r}")
        if r.severity not in SEVERITIES:
            raise ValueError(f"rule {r.id}: unknown severity {r.severity!r}")
        if r.check not in CHECKS:
            raise ValueError(f"rule {r.id}: unknown check {r.check!r}")
        if r.check == "metric" and r.metric not in METRIC_THRESHOLDS:
            raise ValueError(f"rule {r.id}: unknown metric {r.metric!r}")


def compile_rubric(prompt_text: str, *, settings: "Settings",
                   cache_dir: Path = Path("rubrics"), complete=None) -> Rubric:
    from arena.llm import complete_json
    complete = complete or complete_json
    sha = prompt_sha(prompt_text)
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{sha}.json"
    if path.exists():
        rubric = Rubric.from_dict(json.loads(path.read_text(encoding="utf-8")))
        return _with_compliance(rubric)
    ask = (
        "Extract every testable instruction from this voice-agent prompt into rubric rules. "
        "Keep prompt rule IDs R1–R14 when a rule maps to one. Also add four timing rules with "
        "check='metric', severity='minor', metrics response_gap_p50_ms, response_gap_p95_ms, "
        "talk_over_count, talk_ratio. Each rule needs id, text, kind "
        "(must|must_not|order|conditional), trigger, severity (critical|major|minor), "
        f"check (llm|metric), metric (null or one of {list(METRIC_THRESHOLDS)}).\n\n"
        f"PROMPT:\n{prompt_text}"
    )
    raw = complete(ask, RUBRIC_JSON_SCHEMA, settings=settings)
    rules = [Rule(**{**r, "metric": r.get("metric")}) for r in raw["rules"]]
    _validate_rules(rules)
    rubric = _with_compliance(Rubric(prompt_sha=sha, rules=rules))
    path.write_text(json.dumps(rubric.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return rubric


def _with_compliance(rubric: Rubric) -> Rubric:
    from arena.compliance import COMPLIANCE_RULES
    have = {r.id for r in rubric.rules}
    extra = [
        Rule(id=c.id, text=c.text, kind="must", trigger="always",
             severity="critical", check="llm")
        for c in COMPLIANCE_RULES if c.id not in have
    ]
    if not extra:
        return rubric
    return Rubric(prompt_sha=rubric.prompt_sha, rules=[*rubric.rules, *extra])
