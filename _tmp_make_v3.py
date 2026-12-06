import json
from pathlib import Path

from arena.rubric import Rubric, prompt_sha

text = Path("prompts/history/target_kavya.v1.md").read_text(encoding="utf-8")
old = (
    "R12. Closing. After question 5, provide a one-sentence summary of their requirements, "
    "confirm the consultant's callback time, thank them, and end the call."
)
new = (
    "R12. Closing. After you have purpose, area, budget, timeline and callback time, say one "
    "sentence that repeats those five facts exactly as the caller said them (never swap "
    "own-stay/investment), confirm the consultant will call at their chosen time, thank them, "
    "and end the call. Do not ask more questions once all five are known."
)
if old not in text:
    raise SystemExit("v1 R12 text not found")
v3 = text.replace(old, new)
Path("prompts/history/target_kavya.v3.md").write_text(v3, encoding="utf-8")
sha = prompt_sha(v3)
hand = Rubric.from_dict(json.loads(Path("rubrics/18002369ddb3.json").read_text(encoding="utf-8")))
out = Rubric(prompt_sha=sha, rules=hand.rules).to_dict()
Path("rubrics", f"{sha}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
print("wrote v3", sha)
