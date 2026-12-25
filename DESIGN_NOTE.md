# Design note — Margaret voice role-play

**The problem.** Nursing students need low-stakes practice at a conversation that is easy to get wrong: an older resident with mild memory loss does not want a shower today. A rushed or forceful approach can sound efficient while damaging trust and consent. Margaret is a synthetic 82-year-old resident who lets a student rehearse that conversation by voice, then reflects back how they communicated.

**What we built.** A local-first web studio with three parts: a welcome brief, a voice session with a live transcript and optional practice lens, and a short debrief. Students can start a live session (LiveKit WebRTC; OpenRouter speech-to-text, DeepSeek Flash language model, HeyGen voice TTS) or watch a clearly labelled guided demo with bundled synthetic voices. The demo and rubric-only debrief work with no API key or paid calls, so the product can be evaluated safely offline. Margaret is always shown as fictional; no real student, resident or care-home data is used.

**Design choices.**

1. **Persona and state are separate from the LLM.** `margaret_core` owns the persona prompt, an explainable weighted approach classifier, a distress detector and a deterministic `ConversationState` reducer (trust, counts, consent stage, memory facts). Hidden guidance is injected per turn rather than letting the model invent its own mood. This makes behaviour repeatable and testable.
2. **Memory is explicit.** Name, role, offers and preferences are extracted into a small ledger and re-supplied in later prompts and the practice lens, so Margaret remembers “Sam, first-year nursing student” without relying on raw chat history alone.
3. **Consent is not a pass/fail gate.** A student “passing” a scenario means listening, explaining, offering choices and accepting “no”. Repeated rushing or force lowers trust and blocks progress; respectful turns warm Margaret; a no is never scored as failure.
4. **Student safety beats immersion.** Strong distress phrases step Margaret out of role-play immediately; moderate signals need repetition or co-occurrence. Ordinary frustration aimed at Margaret stays in character and is treated as forceful, not distressed. Once support mode is on, it stays on, names the configured trainer and never returns to role-play. A manual pause/support control mutes the room and offers the same route.
5. **Feedback is short and specific.** Every finished session produces communication, consent and dignity sections, moments that mattered and one next-time tip. With an OpenRouter key, DeepSeek Flash drafts the debrief in JSON; if it fails or is absent, a deterministic rubric produces a valid schema with the same sections.
6. **Visual direction is an editorial “practice studio”, not a generic chat app.** Cream paper, forest green/ink, terracotta accent, serif display type, an illustrated portrait and a calm practice lens make a sensitive topic feel considered; principles of reduced motion and AA contrast are respected.

**Limitations.** This is an unauthenticated local prototype. Session IDs are unguessable UUIDs and there is no listing route, but anyone holding a UUID could access a session. Rate limiting is in memory (per process, resets on restart). Live voice quality depends on the external providers and browser microphone permissions; provider smoke checks pass and the browser path has been exercised with synthetic microphone audio, but a physical-microphone/speaker session and latency/audio-quality measurements were not evaluated. The guided demo with bundled synthetic audio remains available for offline evaluation. Conversation and classification heuristics cover common phrasings but not every regional idiom or language. The app is a rehearsal aid, not a clinical assessment or a substitute for supervised training; the trainer contact fields must be configured before real course use.

**Cost per session.** Prices are OpenRouter list prices checked 2026-12-25: STT `openai/gpt-transcribe` $0.000075/audio-second; LLM `deepseek/deepseek-v4.1-flash-1214` $0.013 per 1M input tokens and $0.21 per 1M output tokens; TTS `heygen/heygen-voice-1-turbo` $4.00 per 1M characters.

| Scenario (5 min) | STT | LLM | TTS | Providers only | Infrastructure¹ | All-in |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lean: 90 s STT, 1,600 TTS chars, 3,000 sessions/mo | $0.0067 | $0.0003 | $0.0064 | $0.0134 | $0.0043 | **$0.0177** |
| Typical: 120 s STT, 2,400 TTS chars, 1,000 sessions/mo | $0.0090 | $0.0004 | $0.0096 | $0.0191 | $0.0130 | **$0.0321** |
| Heavy: 180 s STT, 4,000 TTS chars, 200 sessions/mo | $0.0135 | $0.0009 | $0.0160 | $0.0304 | $0.0650 | **$0.0954** |

¹ Illustrative $13/month for a small API host plus managed PostgreSQL, amortised by sessions per month. LiveKit Cloud plan/overage and any paid frontend tier are extra.

Formulas: `STT = audio_seconds × $0.000075`; `LLM = input_tokens/1M × $0.013 + output_tokens/1M × $0.21`; `TTS = characters/1M × $4.00`; `infra/session = monthly_hosting ÷ sessions_per_month`. No prompt-cache discount is assumed. At ~$0.02–$0.03 of provider usage, TTS and STT dominate; the LLM is a fraction of a cent. Exact assumptions, JSON output and caveats live in [docs/cost-model.md](docs/cost-model.md) and `scripts/cost_model.py`; confirm live pricing before budgeting.

**Next steps.** Add real course-trainer configuration and a recommended debrief workflow; exercise a full browser microphone→agent→speaker session with a physical microphone and measure latency/audio quality; add authentication/session ownership, shared rate limiting and retention controls before any hosted pilot; extend the approach classifier with more multilingual and regional paraphrases; and record the three-minute demo from the guided-demo UI once the visual and narrative cut is ready.
