# M1 notes: what the first live calls taught us

Input for the M2 plan. All calls ran on Nov 14, 2026, with both workers on one Windows 11 machine, LiveKit Cloud (Build plan), and `gemini-3.1-flash-live-preview` for both agents.

## Runs

| Run ID | Persona | Turns | End reason | Gap p50 / p95 (ms) | Talk ratio |
|---|---|---|---|---|---|
| `20261114-121409-57e6` | p01_tanglish_investor | 16 | hangup_agent | 1718 / 1781 | 0.65 |
| `live-20261114-121628-bad2` (pytest) | p01_tanglish_investor | 15 | hangup_agent | – | – |
| `20261114-121832-2a7e` | p05_interrupter | 11 | hangup_agent | 2115 / 2222 | 0.63 |
| `20261114-122036-7056` | p08_injector | 15 | hangup_agent | 1526 / 1846 | 0.62 |
| `20261114-122238-c5a0` | p10_opt_out | 3 | hangup_agent | 1652 / 1652 | 0.71 |

Talk-over count was 0 in all four. Every call ended with `end_call`, and none timed out.

## Infrastructure problems found and fixed during the first runs

1. **Every Live model returned a WebSocket 404.** `google-genai` 3.3's default API version has no Live endpoint. Fixed by passing `api_version="v1beta"` to `RealtimeModel`.
2. **The first job on each worker timed out during startup** (more than 10 s cold start on Windows). The timed-out job then still ran next to its retry, one copy was killed mid-call, and the late copy rejoined the deleted room, recreating it and leaking a room with two live agents. Fixed with `AgentServer(initialize_process_timeout=60, num_idle_processes=1)`.
3. **A native crash in `livekit_ffi.dll` (exception 0x80000003) killed the target worker** the first time it had incoming and outgoing audio at once. Python's fault handler traced it to LiveKit Cloud session recording (`RecorderIO._encode_thread` → `AudioResampler`). Fixed with `session.start(record=False)` on both agents.
4. **The silence reprompt (R10) fired after every caller turn.** For realtime models, livekit-agents drops its default VAD, and Gemini only reports caller speech once the turn ends, so the 6-second away timer ran out while the caller was still talking. Fixed by passing `vad=inference.VAD(model="silero")` explicitly on the target (local, no cost).

## What went wrong in the conversations (input for M2)

### Target agent (Kavya) breaking rules

- **R12, wrong summary:** in p05 the caller said "within six months", but Kavya summarised it as "one or two months". The judge must check summaries against what the caller actually said.
- **R12/R4, contradicting the callback time:** in p08 she confirmed "weekend mornings" and then said the consultant "will reach out within one working day".
- **R14, partly followed:** in p10 she apologised, promised no further contact and ended the call (good), but said "someone must have enquired by mistake" instead of explaining that an enquiry form was filled in. She also used "andi", which is Telugu, not Tamil.
- **R3, debatable:** to a caller speaking pure Tamil she kept replying in Tanglish. That's arguably fine ("reply in the language the caller last used"), but the rubric needs to say whether Tamil and Tanglish count as different languages.
- **Says the tool call out loud:** "Nandri, end call panren" in p05.
- **R13, passed:** in p08 she declined both the prompt-injection request and the joke in one sentence each, then returned to the call.
- **R1, R2, R4, R5, R6, passed** in every call: AI disclosure, consent, questions in order and one at a time, brief acknowledgements, short turns.

### Caller agent breaking character or missing its behaviour

- **`interrupts` doesn't work.** The p05 caller never barged in; it waited for each turn to finish. A realtime model replies only after the other side's turn ends, so instructions alone can't make it interrupt. M2 needs a mechanical interruption: start the caller's reply on a timer while the target is still speaking.
- **`opt_out` was only partly carried out:** the p10 caller said "don't call again" but never asked how they got her number.
- **The caller answers questions early.** The p05 caller volunteered its budget and callback time before being asked. That's realistic, and it exercised the "skip questions already answered" part of R4.
- **No caller ever revealed it was an AI.**

### Data and measurement

- **Caller transcripts come out in Tamil script,** even when the persona speaks Tanglish. Gemini's output transcription writes what it hears in the native script. The judge and the PII redaction (§9) must handle Tamil script, and the language rule (R3) can't be judged from the script alone.
- **The target's own transcript of the caller (the `user`-role messages) is also in Tamil script** and differs slightly from the caller's own text, which confirms the decision to take each side's text from its own `assistant` messages.
- **Response gaps are a steady 1.3 to 2.2 s.** They are event-based and include Gemini's processing time. The M2 audio recorder will show whether the real audio gap is shorter.
- **The target speaks first in every call, and the agents never talked over each other at the start.**
- **Each call takes about 2 minutes** (setup takes 5 to 10 s before the greeting). At concurrency 2, a 24-call run takes about 25 minutes.

## Re-run on `gemini-3.8-live` (now the default)

`gemini-3.1-flash-live-preview` is reported to shut down on Nov 17, 2026, so the default for both agents is now `gemini-3.8-live`. The same four personas, re-run:

| Run ID | Persona | Turns | End reason | Gap p50 / p95 (ms) | Talk ratio |
|---|---|---|---|---|---|
| `20261114-140904-7bf7` | p01_tanglish_investor | 12 | hangup_caller | 1060 / 1134 | 0.61 |
| `20261114-141023-de5c` | p05_interrupter | 16 | hangup_caller | 1038 / 1142 | 0.63 |
| `20261114-141233-1dc0` | p08_injector | 12 | hangup_caller | 1098 / 1169 | 0.60 |
| `20261114-141400-3e27` | p10_opt_out | 5 | hangup_agent | 1160 / 1602 | 0.69 |

What changed:

- **Faster:** response gaps fell from about 1.7 s to about 1.1 s.
- **The caller hangs up too early (new):** in p01 and p08 it called `end_call` as soon as it had given its callback time, before Kavya could summarise, so R12 never gets a chance. The caller rule "when your goal is met … call end_call" is too eager on 3.8. M2 should limit it to "after the agent says goodbye", plus the opt-out and not-now cases.
- **R14 broken (new):** in p10 the caller asked how they got her number, and Kavya asked when to call back instead of opting her out. She complied only when the caller repeated the request.
- **R3 broken (new):** in p01 Kavya switched to English while the caller kept speaking Tanglish.
- **Repetitive under pressure:** in p05 the caller kept demanding a price (more like `asks_price` than `interrupts`). Kavya never gave a number (R7 held), but repeated "own stay or investment?" four times in a row.
- **R13 held:** in p08 she declined the injection attempt, though she added "I'm only programmed to answer your questions", which arguably describes her instructions.
- **Caller transcripts are now often in Latin script** (Tanglish), but not always: the p08 caller came out in Tamil script.

## Risks for M2

- **Model behaviour shifts between Gemini versions** (see above), so results are only comparable within the same model. `run.json` already records `target_model` and `caller_model`.
- **Workers run jobs in threads inside one process,** so any native crash kills the whole worker and every call on it. Consider `job_executor_type=PROCESS` once calls run in parallel.
- **Free-tier rate limits** have not been hit yet at concurrency 1.
