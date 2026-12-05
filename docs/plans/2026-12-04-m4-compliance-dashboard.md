# M4: Compliance + Dashboard + Demo, Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Compliance rules C1–C5 and `redact()` ship; a Next.js dashboard lists runs, shows call replay (transcript + optional audio), and a before/after repair view; a ≤60s demo video is recorded.

**Architecture:** Pure `arena/compliance.py` feeds the judge/rubric and dashboard export. Dashboard reads `runs/` JSON directly in M4 (no Postgres required unless time remains — SPEC allows reading files). Import script optional.

**Tech Stack:** Existing Python arena; Next.js 15 App Router + TypeScript for `dashboard/`; Node 24.

**Spec:** `docs/SPEC.md` §2 demo criterion, §9, §11 M4. Inputs: M2/M3 notes, accepted repair history.

## Global Constraints

- M1–M3 rules still apply. No new Python deps without asking. Dashboard may use `create-next-app` defaults sparingly.
- Never commit secrets, `runs/`, or `*.wav`.
- Redaction runs before any dashboard display of transcript text.

## Tasks

### Task 1: Compliance + redact (Python) — done
- `COMPLIANCE_RULES`, `redact`, `normalize_number_words`
- Wire into judge prompt / scorecard export as needed
- Tests in `tests/test_compliance.py`

### Task 2: Attach C1–C5 to every rubric compile — done
- `compile_rubric` appends compliance rules (ids C1–C5, check=llm, severity=critical) if missing
- Golden labels: C* added (N/A default; clean_call C1/C2/C4 pass; r14 C3 mirrors R14)

### Task 3: Dashboard scaffold — done
- `dashboard/` Next.js app reading `../runs` via a thin Node API or server components
- Pages: `/` run list, `/runs/[id]` scorecard + calls, `/runs/[id]/calls/[callId]` transcript (redacted) + audio if present, `/repair/[id]` before/after

### Task 4: Demo video — done
- Script: run list → scorecard → one call → repair before/after
- Record ≤60s: `docs/demo/vaani-arena-m4-demo.webm` via `docs/demo/record_demo.py`

## Exit checklist
- [x] Compliance tests green; redaction covers Aadhaar/PAN/card/mobile/OTP
- [x] Dashboard shows at least one real run from `runs/` (`npm run build` + `next start` smoke on :3456)
- [x] Demo video path noted in `docs/plans/m4-notes.md`
