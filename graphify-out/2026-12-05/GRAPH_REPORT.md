# Graph Report - vaani-arena  (2026-12-05)

## Corpus Check
- 100 files · ~41,757 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 12 file(s) not represented in the graph (top: (none) 4, .css 2, .jsonl 2)

## Summary
- 632 nodes · 1669 edges · 32 communities (28 shown, 4 thin omitted)
- Extraction: 86% EXTRACTED · 14% INFERRED · 0% AMBIGUOUS · INFERRED: 242 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `ff264203`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- repair.py
- test_orchestrator.py
- recorder.py
- load_settings
- Rule
- Vaani Arena: Specification
- caller_agent.py
- load_personas
- test_repair.py
- redact
- compilerOptions
- package.json
- runs.ts
- Kavya: Nila Homes lead-qualification agent (target under test)
- M1 notes: what the first live calls taught us
- route.ts
- eslint.config.mjs
- M3 notes
- Kavya: Nila Homes lead-qualification agent (target under test)
- Kavya: Nila Homes lead-qualification agent (target under test)
- Kavya: Nila Homes lead-qualification agent (target under test)
- Kavya: Nila Homes lead-qualification agent (target under test)
- Kavya: Nila Homes lead-qualification agent (target under test)
- devDependencies
- scripts
- dashboard/README.md
- layout.tsx
- app/page.tsx
- vaani-arena
- cli.py
- .end_call

## God Nodes (most connected - your core abstractions)
1. `load_settings()` - 45 edges
2. `compile_rubric()` - 34 edges
3. `Rule` - 31 edges
4. `Rubric` - 29 edges
5. `load_personas()` - 27 edges
6. `run_call()` - 26 edges
7. `scorecard()` - 25 edges
8. `Settings` - 24 edges
9. `run_batch()` - 24 edges
10. `write_json()` - 23 edges

## Surprising Connections (you probably didn't know these)
- `Task 2: Personas` --references--> `caller_instructions()`  [INFERRED]
  docs/plans/2026-11-14-m1-two-agents-talking.md → arena/personas.py
- `Worst rules (weighted failure = severity weight × fail count)` --references--> `propose_patch()`  [INFERRED]
  docs/plans/m2-notes.md → arena/repair.py
- ``rubrics/<prompt_sha12>.json`` --references--> `prompt_sha()`  [INFERRED]
  docs/ARCHITECTURE.md → arena/rubric.py
- `Task 2: Attach C1–C5 to every rubric compile — done` --references--> `compile_rubric()`  [INFERRED]
  docs/plans/2026-12-04-m4-compliance-dashboard.md → arena/rubric.py
- ``<call_dir>/transcript.json`` --references--> `build_transcript()`  [INFERRED]
  docs/ARCHITECTURE.md → arena/transcript.py

## Import Cycles
- None detected.

## Communities (32 total, 4 thin omitted)

### Community 0 - "repair.py"
Cohesion: 0.13
Nodes (32): Settings, judge_run(), new_run_id(), run_batch(), write_json(), accept(), _next_history_path(), _picks_for_call_ids() (+24 more)

### Community 1 - "test_orchestrator.py"
Cohesion: 0.08
Nodes (35): call_finished(), finalize_call(), infer_end_reason(), room_name(), one(), run_call(), _sides_with(), unexpected_close() (+27 more)

### Community 2 - "recorder.py"
Cohesion: 0.08
Nodes (34): audio_metrics(), speech_segments(), call_metrics(), CallMetrics, percentile(), response_gaps_ms(), _speaking_seconds(), _is_agent() (+26 more)

### Community 3 - "load_settings"
Cohesion: 0.08
Nodes (31): ConfigError, load_settings(), complete_json(), _is_retryable(), Global Constraints, M2 exit checklist, M2: Scale and Judge, Implementation Plan, Task 3: `complete_json` (+23 more)

### Community 4 - "Rule"
Cohesion: 0.16
Nodes (30): agreement(), judge_call(), _judge_prompt(), metric_verdict(), validate_verdict(), Verdict, Rule, call_score() (+22 more)

### Community 5 - "Vaani Arena: Specification"
Cohesion: 0.04
Nodes (43): AGENTS.md: instructions for AI coding assistants, Coding rules, Definition of done for any task, Environment, Hard rules (ethics and safety), Known gotchas (verified against the LiveKit docs, Nov 2026), Project in one line, Stack decisions (don't change without asking) (+35 more)

### Community 6 - "caller_agent.py"
Cohesion: 0.07
Nodes (28): ArenaAgent, call_dir_from_metadata(), new_server(), _arm_interruptions(), _on_user(), CallerAgent, entrypoint(), attach_session_logging() (+20 more)

### Community 7 - "load_personas"
Cohesion: 0.13
Nodes (27): _persona_from_metadata(), caller_instructions(), generate_personas(), load_personas(), load_pool(), Persona, _seed_suffix(), _validate() (+19 more)

### Community 8 - "test_repair.py"
Cohesion: 0.11
Nodes (34): apply_patch(), _coerce_find(), PromptEdit, PromptPatch, propose_patch(), repair_subset(), _strip_md_bold(), top_failing_rules() (+26 more)

### Community 9 - "redact"
Cohesion: 0.09
Nodes (22): ComplianceRule, _luhn_ok(), normalize_number_words(), redact(), card_sub(), Exit checklist, Global Constraints, M4: Compliance + Dashboard + Demo, Implementation Plan (+14 more)

### Community 10 - "compilerOptions"
Cohesion: 0.11
Nodes (18): compilerOptions, allowJs, esModuleInterop, incremental, isolatedModules, jsx, lib, module (+10 more)

### Community 11 - "package.json"
Cohesion: 0.17
Nodes (11): dependencies, next, react, react-dom, name, private, react-dom, @types/node (+3 more)

### Community 12 - "runs.ts"
Cohesion: 0.29
Nodes (9): dynamic, RepairPage(), loadRepair(), loadScorecard(), loadTranscript(), luhnOk(), readJson(), redact() (+1 more)

### Community 13 - "Kavya: Nila Homes lead-qualification agent (target under test)"
Cohesion: 0.33
Nodes (5): Ending the call, Facts you know (and nothing else), Identity, Kavya: Nila Homes lead-qualification agent (target under test), Rules

### Community 14 - "M1 notes: what the first live calls taught us"
Cohesion: 0.20
Nodes (9): Caller agent breaking character or missing its behaviour, Data and measurement, Infrastructure problems found and fixed during the first runs, M1 notes: what the first live calls taught us, Re-run on `gemini-3.8-live` (now the default), Risks for M2, Runs, Target agent (Kavya) breaking rules (+1 more)

### Community 15 - "route.ts"
Cohesion: 0.29
Nodes (3): nextConfig, RUNS_DIR, next

### Community 16 - "eslint.config.mjs"
Cohesion: 0.29
Nodes (4): compat, __dirname, eslintConfig, __filename

### Community 17 - "M3 notes"
Cohesion: 0.29
Nodes (6): Accept gate, Attempt 3 (rejected), Attempt 4 (rejected), Attempt 5 (in flight), M3 notes, What changed

### Community 18 - "Kavya: Nila Homes lead-qualification agent (target under test)"
Cohesion: 0.33
Nodes (5): Ending the call, Facts you know (and nothing else), Identity, Kavya: Nila Homes lead-qualification agent (target under test), Rules

### Community 19 - "Kavya: Nila Homes lead-qualification agent (target under test)"
Cohesion: 0.33
Nodes (5): Ending the call, Facts you know (and nothing else), Identity, Kavya: Nila Homes lead-qualification agent (target under test), Rules

### Community 20 - "Kavya: Nila Homes lead-qualification agent (target under test)"
Cohesion: 0.33
Nodes (5): Ending the call, Facts you know (and nothing else), Identity, Kavya: Nila Homes lead-qualification agent (target under test), Rules

### Community 21 - "Kavya: Nila Homes lead-qualification agent (target under test)"
Cohesion: 0.33
Nodes (5): Ending the call, Facts you know (and nothing else), Identity, Kavya: Nila Homes lead-qualification agent (target under test), Rules

### Community 22 - "Kavya: Nila Homes lead-qualification agent (target under test)"
Cohesion: 0.33
Nodes (5): Ending the call, Facts you know (and nothing else), Identity, Kavya: Nila Homes lead-qualification agent (target under test), Rules

### Community 23 - "devDependencies"
Cohesion: 0.40
Nodes (5): devDependencies, @types/node, @types/react, @types/react-dom, typescript

### Community 24 - "scripts"
Cohesion: 0.50
Nodes (4): scripts, build, dev, start

### Community 25 - "dashboard/README.md"
Cohesion: 0.50
Nodes (3): Deploy on Vercel, Getting Started, Learn More

### Community 27 - "app/page.tsx"
Cohesion: 0.67
Nodes (3): dynamic, HomePage(), listRuns()

### Community 30 - "cli.py"
Cohesion: 0.13
Nodes (15): cmd_call(), cmd_judge(), cmd_personas(), cmd_repair(), cmd_rubric(), cmd_run(), main(), _print_call() (+7 more)

## Knowledge Gaps
- **134 isolated node(s):** `ComplianceRule`, `__filename`, `__dirname`, `compat`, `eslintConfig` (+129 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 233 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **4 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `load_settings()` connect `load_settings` to `repair.py`, `test_orchestrator.py`, `Rule`, `caller_agent.py`, `load_personas`, `cli.py`?**
  _High betweenness centrality (0.092) - this node is a cross-community bridge._
- **Why does `3. Module map` connect `Rule` to `repair.py`, `recorder.py`, `load_settings`, `Vaani Arena: Specification`, `load_personas`, `test_repair.py`?**
  _High betweenness centrality (0.081) - this node is a cross-community bridge._
- **Why does `Settings` connect `repair.py` to `test_orchestrator.py`, `recorder.py`, `load_settings`, `Rule`, `caller_agent.py`, `test_repair.py`?**
  _High betweenness centrality (0.074) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `load_settings()` (e.g. with `3. Module map` and `Task 5: Shared agent base and target worker`) actually correct?**
  _`load_settings()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Are the 2 inferred relationships involving `compile_rubric()` (e.g. with `3. Module map` and `Task 2: Attach C1–C5 to every rubric compile — done`) actually correct?**
  _`compile_rubric()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Are the 7 inferred relationships involving `Rule` (e.g. with `_judge_prompt()` and `metric_verdict()`) actually correct?**
  _`Rule` has 7 INFERRED edges - model-reasoned connections that need verification._
- **Are the 9 inferred relationships involving `Rubric` (e.g. with `judge_call()` and `judge_run()`) actually correct?**
  _`Rubric` has 9 INFERRED edges - model-reasoned connections that need verification._