# Vaani Arena

**A QA and red-teaming lab for multilingual Indian voice agents.**

Vaani Arena sends synthetic Indian callers (Tanglish, Hinglish, Tamil, Indian English, Kannada-English) to a real-time voice agent, scores every call against the agent's *own* prompt rules, and proposes prompt fixes that are verified by re-running the calls that failed.

> Today, testing a voice agent means someone phoning it by hand. Vaani Arena turns that into a repeatable test suite.

## What it does

| Stage | What happens |
|---|---|
| **Simulate** | AI callers with personas (rushed, angry, elderly, an interrupter, a prompt-injector, someone who code-switches mid-call) call the agent over LiveKit WebRTC, several at a time. |
| **Measure** | Response gap, barge-in stop time, silence handling, talk ratio, language match, all from timestamps. |
| **Judge** | The agent's prompt is compiled into a checklist of rules. A stronger LLM grades each rule per call, quoting the transcript as evidence. |
| **Comply** | Checks for AI disclosure, consent, opt-out handling, PII refusal (Aadhaar, PAN, OTP, card numbers), and redacts PII from stored transcripts. |
| **Repair** | Groups failures by rule, proposes a minimal prompt patch, re-runs the failing calls plus a sample of passing ones, and keeps the patch only if nothing regresses. |

## Stack

- **Voice:** LiveKit Agents (Python, `livekit-agents` ~1.8) and the Gemini Live API
- **Judge and repair:** a premium LLM, configurable through `JUDGE_MODEL`
- **Storage:** JSON files under `runs/`, with PostgreSQL added in the dashboard milestone
- **Dashboard:** Next.js (milestone 4)

## Quick start (Windows / PowerShell)

```powershell
uv sync
Copy-Item .env.example .env   # then fill in your keys
# terminal 1: the agent under test
uv run python -m arena.target_agent dev
# terminal 2: the synthetic caller
uv run python -m arena.caller_agent dev
# terminal 3: place one call
uv run python -m arena.cli call --persona p01_tanglish_investor
```

Each call writes its output to `runs/<run_id>/<call_id>/`.

## Docs

- [`docs/SPEC.md`](docs/SPEC.md): what we're building and how it's scored
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): components, data flow, file formats
- [`docs/plans/`](docs/plans/): step-by-step implementation plans, one per milestone
- [`AGENTS.md`](AGENTS.md): rules for AI coding assistants working in this repo

## Ethics

Vaani Arena only tests agents you own or have written permission to test. It never calls real phone numbers or third-party production agents.
