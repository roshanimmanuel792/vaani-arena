import json
import random
import re
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING

from arena.rubric import Rubric
from arena.score import WEIGHTS, scorecard

if TYPE_CHECKING:
    from arena.config import Settings

PATCH_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "edits": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "find": {"type": "string"},
                    "replace": {"type": "string"},
                    "rationale": {"type": "string"},
                },
                "required": ["find", "replace", "rationale"],
            },
        },
        "target_rules": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["edits", "target_rules"],
}


@dataclass(frozen=True)
class PromptEdit:
    find: str
    replace: str
    rationale: str


@dataclass(frozen=True)
class PromptPatch:
    edits: tuple[PromptEdit, ...]
    target_rules: tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "edits": [asdict(e) for e in self.edits],
            "target_rules": list(self.target_rules),
        }


def _strip_md_bold(text: str) -> str:
    return text.replace("**", "")


def _coerce_find(prompt_text: str, find: str) -> str:
    n = prompt_text.count(find)
    if n == 1:
        return find
    if n > 1:
        raise ValueError(f"find occurs more than once: {find!r}")
    target = _strip_md_bold(find)
    # Locate the unique prompt window that matches find ignoring ** markers.
    matches: list[str] = []
    i = 0
    while i < len(prompt_text):
        j, k = i, 0
        while k < len(target) and j < len(prompt_text):
            if prompt_text.startswith("**", j):
                j += 2
                continue
            if prompt_text[j] != target[k]:
                break
            j += 1
            k += 1
        if k == len(target):
            matches.append(prompt_text[i:j])
        i += 1
    uniq = list(dict.fromkeys(matches))
    if not uniq:
        raise ValueError(f"find not found: {find!r}")
    if len(uniq) == 1:
        return uniq[0]
    # Same span with/without leading ** — prefer the longest (keeps markdown).
    best = max(uniq, key=len)
    if sum(1 for u in uniq if len(u) == len(best)) == 1:
        return best
    raise ValueError(f"find occurs more than once: {find!r}")


def apply_patch(prompt_text: str, patch: PromptPatch) -> str:
    out = prompt_text
    for edit in patch.edits:
        find = _coerce_find(out, edit.find)
        if out.count(find) != 1:
            raise ValueError(f"find occurs more than once: {find!r}")
        out = out.replace(find, edit.replace, 1)
    return out


def top_failing_rules(scorecard: dict, rubric: Rubric, *, n: int = 3) -> list[str]:
    by_id = {r.id: r for r in rubric.rules}
    ranked: list[tuple[float, str]] = []
    for row in scorecard.get("rules", []):
        rid = row["rule_id"]
        rule = by_id.get(rid)
        if rule is None or rule.check != "llm":
            continue
        applicable = row.get("applicable") or 0
        if applicable <= 0:
            continue
        rate = row.get("pass_rate")
        if rate is None or rate >= 1.0:
            continue
        failed = applicable - (row.get("passed") or 0)
        weight = WEIGHTS[rule.severity]
        ranked.append((-weight * failed, rid))
    ranked.sort()
    return [rid for _, rid in ranked[:n]]


def propose_patch(prompt_text: str, scorecard: dict, rubric: Rubric, *, settings: "Settings",
                  complete=None, target_rules: list[str] | None = None) -> PromptPatch:
    from arena.llm import complete_json
    complete = complete or complete_json
    targets = target_rules if target_rules is not None else top_failing_rules(scorecard, rubric)
    if not targets:
        raise ValueError("no promptable failing rules to patch")
    rule_rows = {r["rule_id"]: r for r in scorecard.get("rules", [])}
    focus = []
    for rid in targets:
        rule = next((r for r in rubric.rules if r.id == rid), None)
        row = rule_rows.get(rid, {})
        focus.append({
            "rule_id": rid,
            "text": rule.text if rule else "",
            "pass_rate": row.get("pass_rate"),
            "failing_calls": row.get("failing_calls", [])[:5],
        })
    ask = (
        "Propose a MINIMAL prompt patch as exact find/replace edits. "
        "Each find must be copied CHARACTER FOR CHARACTER from the prompt below "
        "(keep markdown ** markers and punctuation). "
        "Each find must occur exactly once. "
        "Only strengthen the listed target rules; do not remove other rules. "
        "Prefer short clarifications over rewrites.\n\n"
        f"TARGET_RULES:\n{json.dumps(focus, ensure_ascii=False, indent=2)}\n\n"
        f"PROMPT:\n{prompt_text}"
    )
    raw = complete(ask, PATCH_JSON_SCHEMA, settings=settings)
    last_err: Exception | None = None
    for round_i in range(2):
        edits = tuple(PromptEdit(**e) for e in raw["edits"])
        patch = PromptPatch(edits=edits, target_rules=tuple(raw.get("target_rules") or targets))
        try:
            apply_patch(prompt_text, patch)
            return patch
        except ValueError as e:
            last_err = e
            if round_i == 1:
                break
            raw = complete(
                ask + f"\n\nPrevious edits failed validation: {e}. "
                "Copy find strings exactly from the PROMPT.",
                PATCH_JSON_SCHEMA, settings=settings)
    raise last_err  # type: ignore[misc]


def subset_scorecard(card: dict, call_ids: list[str]) -> dict:
    """Mean score over a call_id subset; rule rates unchanged (full-card)."""
    wanted = set(call_ids)
    scores = [c["score"] for c in card.get("calls", [])
              if c["call_id"] in wanted and c.get("score") is not None]
    out = dict(card)
    out["run_score"] = round(sum(scores) / len(scores), 1) if scores else None
    out["calls_scored"] = len(scores)
    out["calls"] = [c for c in card.get("calls", []) if c["call_id"] in wanted]
    return out


def accept(before: dict, after: dict, *, min_gain: float = 5.0) -> tuple[bool, str]:
    b = before.get("run_score")
    a = after.get("run_score")
    if b is None or a is None:
        return False, "missing run_score"
    gain = a - b
    if gain < min_gain:
        return False, f"gain {gain:.1f} < {min_gain}"
    before_rates = {r["rule_id"]: r.get("pass_rate") for r in before.get("rules", [])}
    after_rates = {r["rule_id"]: r.get("pass_rate") for r in after.get("rules", [])}
    for rid, rate in before_rates.items():
        if rate is None or rate < 0.9:
            continue
        after_rate = after_rates.get(rid)
        if after_rate is None:
            continue  # not applicable in the re-run subset
        if after_rate < 0.8:
            return False, f"{rid} regressed {rate:.2f} -> {after_rate:.2f}"
    return True, f"gain {gain:.1f}"


def repair_subset(card: dict, target_rules: list[str], *, seed: int = 42,
                  pass_fraction: float = 0.3) -> list[str]:
    failing: set[str] = set()
    for row in card.get("rules", []):
        if row["rule_id"] in target_rules:
            failing.update(row.get("failing_calls") or [])
    all_ids = [c["call_id"] for c in card.get("calls", [])]
    passers = [cid for cid in all_ids if cid not in failing]
    rng = random.Random(seed)
    n = max(1, int(len(passers) * pass_fraction + 0.999)) if passers else 0  # ceil
    if passers and n > 0:
        sample = rng.sample(passers, min(n, len(passers)))
    else:
        sample = []
    return sorted(failing) + sorted(sample)


def _next_history_path(history_dir: Path) -> Path:
    history_dir.mkdir(parents=True, exist_ok=True)
    nums = [
        int(m.group(1))
        for p in history_dir.glob("target_kavya.v*.md")
        if (m := re.fullmatch(r"target_kavya\.v(\d+)\.md", p.name))
    ]
    return history_dir / f"target_kavya.v{(max(nums) if nums else 0) + 1}.md"


def _picks_for_call_ids(baseline_run_dir: Path, call_ids: list[str], pool_by_id: dict) -> list:
    picks = []
    for call_id in call_ids:
        meta_path = baseline_run_dir / call_id / "meta.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        persona_id = meta.get("persona_id") or call_id.rsplit("-", 1)[0]
        index = int(call_id.rsplit("-", 1)[-1]) if "-" in call_id else 0
        persona = pool_by_id.get(persona_id)
        if persona is None:
            raise ValueError(f"persona {persona_id!r} for call {call_id} not in pool")
        picks.append((persona, index))
    return picks


def _rules_before_after(before: dict, after: dict) -> list[dict]:
    after_rates = {r["rule_id"]: r.get("pass_rate") for r in after.get("rules", [])}
    return [
        {"rule_id": r["rule_id"], "before": r.get("pass_rate"), "after": after_rates.get(r["rule_id"])}
        for r in before.get("rules", [])
    ]


async def repair_run(settings: "Settings", baseline_run_dir: Path, *, max_attempts: int = 3,
                     history_dir: Path = Path("prompts/history"),
                     personas_file: Path = Path("personas/personas.toml"),
                     generated_file: Path = Path("personas/generated.json"),
                     concurrency: int = 2, seed: int = 42) -> dict:
    from arena.judge import judge_run
    from arena.orchestrator import new_run_id, run_batch, write_json
    from arena.personas import load_pool
    from arena.rubric import compile_rubric

    before = json.loads((baseline_run_dir / "scorecard.json").read_text(encoding="utf-8"))
    prompt_path = settings.target_prompt
    prompt_text = prompt_path.read_text(encoding="utf-8")
    rubric = compile_rubric(prompt_text, settings=settings)
    targets = top_failing_rules(before, rubric)
    report = {
        "baseline_run_id": baseline_run_dir.name,
        "attempt": 0,
        "accepted": False,
        "reason": "no promptable failing rules",
        "target_rules": targets,
        "patch": None,
        "before_score": before.get("run_score"),
        "after_score": None,
        "after_run_id": None,
        "history_path": None,
        "rules_before_after": [],
    }
    if not targets:
        write_json(baseline_run_dir / "repair_report.json", report)
        return report

    pool = load_pool(personas_file, generated_file)
    pool_by_id = {p.id: p for p in pool}
    subset_ids = repair_subset(before, targets, seed=seed)
    picks = _picks_for_call_ids(baseline_run_dir, subset_ids, pool_by_id)
    current_text = prompt_text

    for attempt in range(1, max_attempts + 1):
        patch = propose_patch(current_text, before, rubric, settings=settings, target_rules=targets)
        patched = apply_patch(current_text, patch)
        history_path = _next_history_path(history_dir)
        history_path.write_text(patched, encoding="utf-8")
        attempt_settings = replace(settings, target_prompt=history_path)
        after_id = new_run_id()
        after_dir = settings.runs_dir / after_id
        after_dir.mkdir(parents=True, exist_ok=True)
        write_json(after_dir / "run.json", {
            "run_id": after_id, "baseline_run_id": baseline_run_dir.name,
            "repair_attempt": attempt, "target_prompt": history_path.as_posix(),
            "persona_ids": [p.id for p, _ in picks], "concurrency": concurrency,
        })
        await run_batch(attempt_settings, picks, after_dir, concurrency=concurrency)
        after_rubric = compile_rubric(patched, settings=settings)
        judge_run(after_dir, after_rubric, settings=settings)
        after = scorecard(after_dir, after_rubric)
        write_json(after_dir / "scorecard.json", after)
        before_subset = subset_scorecard(before, subset_ids)
        ok, reason = accept(before_subset, after)
        report = {
            "baseline_run_id": baseline_run_dir.name,
            "attempt": attempt,
            "accepted": ok,
            "reason": reason,
            "target_rules": list(patch.target_rules),
            "patch": patch.to_dict(),
            "before_score": before_subset.get("run_score"),
            "after_score": after.get("run_score"),
            "after_run_id": after_id,
            "history_path": history_path.as_posix(),
            "subset_call_ids": subset_ids,
            "rules_before_after": _rules_before_after(before, after),
        }
        write_json(baseline_run_dir / "repair_report.json", report)
        if ok:
            prompt_path.write_text(patched, encoding="utf-8")
            return report
        current_text = patched  # stack attempts on the last rejected patch
    return report
