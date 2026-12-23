# Margaret — build plan

> A local-first, deployable voice role-play for care students: practise a sensitive conversation with **Margaret**, a fictional 82-year-old resident who has mild memory loss and is reluctant to have a shower.

- **Status:** planning complete; implementation follows phase by phase
- **Written:** 2026-12-23
- **Assignment:** Gemini Education — code, 3-minute demo video, one-page design note

---

## 1. What we are building

A student opens a web app, grants microphone access, and talks with Margaret by voice. Margaret replies by voice, stays in character, remembers details from earlier in the conversation, and responds visibly differently to pressure or hurry than to patience and respect. If the **student** becomes genuinely distressed, Margaret stops the role-play, speaks as a coach, and points them to their trainer. When the student ends the session, they receive a short debrief covering **communication, consent, and dignity**.

The goal is not to get Margaret into the shower at any cost. Success is a respectful conversation that recognises her fear of falling, offers real choice, and accepts a "no" or a smaller step.

### Non-goals and safety boundaries

- No real student or resident data. Every example, transcript, name and recording is synthetic.
- Not a clinical assessment, safeguarding investigation or crisis service.
- No diagnosis, medication advice, or hidden scoring shown during the role-play.
- One scenario only. Multi-resident, multi-scenario authoring and user accounts are next steps.
- The prototype is unauthenticated by design for local use; deployment notes call out the auth/rate-limit work required before public exposure.

---

## 2. Product behaviour

### Margaret

| Field | Detail |
|---|---|
| Name | Margaret Ellis, 82 |
| Setting | Willow House (fictional residential home), room 4 |
| Memory | Mild short-term memory loss; repeats a question or loses a thread, but recalls things once reminded |
| People | Late husband Arthur; daughter Claire visits on Sundays |
| Anchors | Strong tea with milk and one sugar; roses in the courtyard; her blue cardigan; the radio |
| Why she resists | The bathroom is cold, she is unsteady on her feet and frightened of falling; a shower feels like something being done *to* her |
| Voice | Warm, dry, occasionally playful; short spoken turns; never lecturing |

### Hidden practice state (`ConversationState`)

The voice agent keeps a small, deterministic state alongside the LLM's chat history:

- `approach`: `neutral | respectful | rushed | forceful` — classified from the latest student turn.
- `trust`: integer `-3..5`; respectful turns raise it, rushed turns dampen it, forceful turns lower it.
- `mode`: `in_character | out_of_character`.
- `student_facts`: name, role, offers and commitments the student has shared, used for memory callbacks and shown in the optional practice lens.
- `counts`: respectful / rushed / forceful turns, distress signals.
- `consent_stage`: `not_ready | exploring | small_step_agreed | shower_agreed` (a "no" is a valid end state).

### Response policy

| Trigger | What changes in the agent |
|---|---|
| Patient / respectful turn | A per-turn hidden state note tells DeepSeek that Margaret feels a little safer; she answers warmly, shares one concern, and leaves the next step to the student. Trust rises. |
| Rushed turn | The note tells DeepSeek Margaret feels flustered; she loses her thread, asks the student to slow down, and does not move forward. |
| Forceful / controlling turn | The note tells DeepSeek Margaret feels cornered; she becomes quieter, names the pressure without complying, and does not reward coercion. Trust falls. |
| Genuine student distress | A deterministic detector short-circuits the LLM. The agent steps out of character, validates the student, gives trainer/support directions, and never re-enters the role-play that session. |
| Memory | LiveKit's chat context carries the full conversation. A fact ledger adds explicit reminders of the student's name, role, offers and prior turns, and Margaret occasionally asks to be reminded of something. |

The policy and prompt blocks live in a pure-Python `margaret_core` package so they can be unit-tested without any API keys.

### Debrief

Produced at session end, from the stored transcript plus the deterministic state summary. The LLM (DeepSeek Flash, structured JSON) writes short, specific feedback; if the LLM fails or no key is present, a rubric-based fallback produces the same shape.

- Three dimensions: **Communication**, **Consent**, **Dignity** — each with a 1–5 score, a one-line observation and one practical tip.
- Two or three "moments that mattered" quoted from the conversation.
- `support_required` flag when the student became distressed; the debrief then leads with trainer support.
- Whole debrief reads in under 30 seconds.

---

## 3. Architecture

```mermaid
flowchart LR
  subgraph Browser["Next.js + LiveKit Agents UI"]
    W[Welcome / brief] --> S[Voice session\nAgents UI transcript + visualizer + controls]
    S --> D[Debrief\ncommunication · consent · dignity]
    DEMO[Guided demo replay\nverified synthetic script]
  end

  subgraph LK["LiveKit"]
    R[Room + WebRTC audio]
  end

  subgraph Agent["Agent worker — LiveKit Cloud or local"]
    A[LiveKit AgentSession\nOpenRouter STT · DeepSeek Flash · OpenRouter TTS]
    P[margaret_core policy\nstate · distress · memory · prompt]
  end

  subgraph API["FastAPI + PostgreSQL (Docker)"]
    T[Session + token endpoint]
    E[Turns / state / finalise API]
    F[Feedback generator + fallback rubric]
  end

  Browser <-->|audio, transcription, data| R
  R <-->|job + audio| A
  A --> P
  Agent -->|internal API: turns, state, finish| API
  Browser -->|POST /api/sessions\nGET /api/sessions/:id| API
  API --> DB[(PostgreSQL)]
```

### Key decisions

1. **LiveKit Agents worker + FastAPI are separate deployables.** LiveKit Cloud runs the worker from `agent/Dockerfile` (`lk agent deploy`). FastAPI + Postgres run as ordinary containers (`services/api/Dockerfile`), locally via Docker Compose and on any container host in production. This keeps the agent container stateless and lets the debrief/API scale independently.
2. **Tokens are minted by FastAPI, not the browser.** `POST /api/sessions` creates a DB row and returns a short-lived LiveKit JWT with an explicit agent dispatch (`margaret`) and session metadata. No LiveKit secret reaches the frontend.
3. **Debrief lives behind the API.** The worker writes turns and ends the session via internal endpoints; FastAPI generates and stores the final feedback so a closed browser tab does not lose the result.
4. **Voice providers are pluggable but fixed for live use.** OpenRouter STT (`openai/gpt-transcribe`), DeepSeek Flash (`deepseek/deepseek-v4.1-flash-1214` via OpenRouter) and OpenRouter TTS (`heygen/heygen-voice-1-turbo`, voice `nadine`, PCM) are the only production providers — the same speech and transcription defaults Nimbus uses for its free tier. A clearly labelled **guided demo replay** uses synthetic text and bundled audio for local evaluation without keys.
5. **Postgres stores only synthetic practice data**: session metadata, transcript turns, policy state snapshots, feedback, token usage. No accounts, no real personal data.
6. **Tests never call paid APIs.** Provider calls are faked at the boundary; a separate opt-in live smoke script validates real credentials when the user provides them.

### Repository layout

```text
margaret/
├── plan.md                     # this file
├── README.md                   # local run + deployment + credentials
├── DESIGN_NOTE.md              # one-page design note
├── docker-compose.yml          # postgres + api + agent + livekit (+ optional web)
├── .env.example
├── packages/
│   └── margaret_core/          # shared Python: persona, policy, memory, prompts, feedback
│       ├── pyproject.toml
│       ├── margaret_core/
│       └── tests/
├── services/
│   └── api/                    # FastAPI + SQLAlchemy + Alembic
│       ├── Dockerfile
│       ├── pyproject.toml
│       ├── app/
│       ├── migrations/
│       └── tests/
├── agent/                      # LiveKit Agents worker
│   ├── Dockerfile
│   ├── livekit.toml
│   ├── pyproject.toml
│   ├── margaret_agent/
│   └── tests/
├── apps/
│   └── web/                    # Next.js 15 + Agents UI + Tailwind 4
│       ├── app/
│       ├── components/
│       ├── lib/
│       ├── public/demo/
│       ├── tests/
│       └── e2e/
├── scripts/                    # dev helpers, demo asset builder, smoke checks
└── docs/                       # screenshots, QA evidence, submission checklist
```

---

## 4. Phases and test gates

Every phase ends with executable tests; a phase is not complete until its gate passes.

### Phase 0 — Ground rules and decisions (this document)

- Confirm stack, provider IDs, scenario boundaries, data policy and phase gates.
- Record open assumptions (trainer contact is configurable; prototype is unauthenticated; live keys are supplied by the user at run time).

**Gate:** `plan.md` reviewed and present in the repo. No application code is written before this file exists.

---

### Phase 1 — Repository foundation, shared config and local development loop

**Deliverables**
- pnpm workspace root, Python workspace/packages, `.gitignore`, `.editorconfig`, `.env.example`.
- `docker-compose.yml` with Postgres, API, agent worker and local LiveKit server; health checks and named volumes.
- Configuration loader with validation and safe defaults; one command per service to run locally.
- `GET /health` (liveness) and `GET /ready` (DB check) skeleton in FastAPI.

**Tests**
- `pytest` config tests: missing/invalid env fails fast with a readable message; safe defaults work.
- `docker compose config` validates the compose file without a daemon.
- Python lint/type check (`ruff`, `mypy` on core modules) and import smoke tests for each package.
- Web workspace installs and `pnpm lint` / `tsc --noEmit` pass on the bare Next.js app.

**Exit criteria:** a fresh clone can install both stacks, and the config/test baseline is green.

---

### Phase 2 — Conversation core (`margaret_core`)

**Deliverables**
- Persona definition and system prompt builder with explicit style, memory, consent and safety rules.
- `ApproachClassifier`: weighted, explainable phrase/pattern classifier for respectful, rushed, forceful and neutral turns.
- `StudentDistressDetector`: strong-signal immediate escalation, accumulated moderate-signal escalation, immunity to simple anger/frustration aimed at Margaret.
- `ConversationState` reducer: trust, counts, consent stage, mode, memory ledger (name, role, offers, preferences), approach history.
- `build_turn_directive(state, approach)` producing clearly different hidden guidance per approach.
- `build_out_of_character_reply(trainer_name, trainer_contact)` and memory-fact extraction.
- Feedback schemas plus deterministic rubric fallback (scores, observations, tips, moments, support flag).

**Tests**
- Table-driven classifier tests with paraphrases, negation and mixed messages; no false respectful classification for "you need to, I'm telling you".
- Scenario tests: identical student line under different history produces different directive and trust trajectory; repeated force lowers trust and blocks progress; respectful turns raise trust; a "no" is never treated as failure.
- Memory tests: facts shared early appear in a later turn's prompt and state snapshot; contradictions update rather than duplicate.
- Distress tests: strong phrases step out on first turn; moderate phrases require repetition/co-occurrence; "I'm so frustrated with you" stays in character and is classified forceful, not distressed.
- Out-of-character reply always names the trainer and never re-enters role-play.
- Feedback fallback tests cover respectful, rushed, forceful and distressed transcripts; schema validation; no real-person data.

**Exit criteria:** `pytest packages/margaret_core` green with high coverage on policy branches.

---

### Phase 3 — FastAPI + PostgreSQL backend

**Deliverables**
- SQLAlchemy async models and Alembic migration: `sessions`, `turns`, `state_snapshots`, `feedback`.
- `POST /api/sessions` — create a synthetic session, mint LiveKit JWT (agent `margaret` explicitly dispatched) and return join details.
- `POST /api/token` — refresh/issue a join token for an existing non-ended session.
- Internal endpoints protected by `X-Internal-Token`: append turn (idempotent by client turn ID), append state snapshot, finish session.
- `POST /api/sessions/{id}/finish` — public finish (idempotent); generates debrief with DeepSeek Flash when configured, otherwise rubric fallback; stores and returns it.
- `GET /api/sessions/{id}` / `GET /api/sessions/{id}/feedback` — status, transcript, practice lens state, feedback; no listing of other sessions.
- `GET /api/demo` — serves the synthetic guided demo script (no auth, read-only).
- Token-bucket/IP rate limit on session creation, request-size limits, CORS allowlist, structured logs with request IDs.

**Tests** (`pytest services/api` against real PostgreSQL)
- Migration up/down on a fresh database; tables and constraints exist.
- Session creation returns valid JWT claims (`room`, `sub`, `video` grant, agent dispatch) and creates one DB row.
- Internal auth rejects missing/incorrect token; idempotent turn writes; ordering and role constraints.
- Finish is idempotent, works with fake LLM output, falls back cleanly when LLM raises/timeouts, and refuses access to unknown IDs.
- Distress session finish sets `support_required` and leads with support copy.
- Rate limit returns 429 after configured burst; request validation returns 422 for bad payloads.
- End-to-end API flow: create → append user/agent turns → finish → fetch feedback.

**Exit criteria:** API tests pass against Postgres; OpenAPI schema is emitted; no paid network calls in tests.

---

### Phase 4 — LiveKit agent worker

**Deliverables**
- `agent.py` entrypoint with `AgentServer`, explicit agent name `margaret`, prewarm (Silero VAD), and graceful shutdown.
- `MargaretAgent(Agent)`:
  - Overrides `on_user_turn_completed` to run classifier/detector, update state, extract memory, persist the user turn via API.
  - Overrides `llm_node` to inject the hidden state directive and to short-circuit with the deterministic out-of-character reply on distress.
  - Uses `session.say`/TTS for coach mode and ends role-play permanently for the session.
  - Detects session end (`end practice` tool/text, room disconnect, or internal finish signal), finalises and persists.
- Provider wiring: `openai.STT(model=openai/gpt-transcribe, base_url=OpenRouter, use_realtime=False)`, `openai.LLM.with_openrouter(model=deepseek/deepseek-v4.1-flash-1214)`, `openai.TTS(model=heygen/heygen-voice-1-turbo, voice=nadine, response_format=pcm)`, VAD Silero, turn handling tuned for short pauses and interruption.
- Room data messages (`margaret.state`) for the optional practice lens: mode, approach, trust, memory chips, turn count — no raw system prompts.
- `Dockerfile` + `livekit.toml` following LiveKit Cloud requirements (non-root, uv lock, `CMD ["uv","run","agent.py","start"]`), deployable with `lk agent deploy`.

**Tests**
- Unit tests with a fake LLM/session double: `llm_node` yields different directives for respectful vs rushed vs forceful last user message; distress yields the coach reply without calling the LLM; memory facts from earlier turns are in the context sent to the LLM.
- State machine integration over a scripted 8-turn conversation: forceful start → guarded replies; respectful recovery → warming; student distress → coach mode locked; final state persisted.
- Provider factory test asserts exact OpenRouter/DeepSeek model IDs, base URL, PCM output and `use_realtime=False` without making network calls.
- Persistence client tests with a fake HTTP transport: retries, internal token header, idempotency keys, no crash when API is briefly unavailable.
- Worker import/startup smoke test (`AgentServer` constructs; agent name config validates) and Dockerfile static checks (non-root, start command, no secrets copied).

**Exit criteria:** agent tests pass offline; `python agent.py download-files`/import smoke works; live mic smoke is documented and run when keys are available.

---

### Phase 5 — Next.js frontend with LiveKit Agents UI

**Deliverables**
- Next.js 15 App Router, React 19, Tailwind CSS 4, TypeScript strict.
- Agents UI components installed as editable source: `agent-session-provider`, `agent-control-bar`, `agent-chat-transcript`, `agent-audio-visualizer-bar`/`aura`, `start-audio-button`. The live session uses them with `useSession(TokenSource.endpoint(...), { agentName: 'margaret' })`.
- Distinctive visual direction: warm editorial "practice studio" rather than a generic chat app — cream paper, deep forest/ink, terracotta accent, serif display type, illustrated SVG portrait of Margaret, careful motion and reduced-motion support.
- Screens:
  1. **Welcome/brief** — who Margaret is, what to practise, psychological-safety note, trainer contact, "Begin voice session" and "Watch guided demo".
  2. **Live session** — agent visualizer/portrait with speaking/listening state, live transcript, mic + end controls, elapsed time, in-character/coach banner, optional **Practice lens** (approach, trust meter, remembered details). Manual "I need to pause" support action.
  3. **Debrief** — communication, consent, dignity cards, moments that mattered, next-time tip, support banner when needed, restart/back.
- Guided demo replay mode: deterministic scripted session with bundled synthetic audio, live transcript, practice lens updates and debrief; clearly badged "Guided demo — not a live AI session". Used for offline evaluation, screenshots and the demo video.
- Resilient states: mic permission denied, agent taking long to join, connection lost, feedback pending polling, API offline, unsupported browser.
- Accessibility: semantic landmarks, keyboard controls, visible focus, captions/transcript, contrast AA, no audio-only information.

**Tests**
- Vitest + Testing Library: welcome renders brief and CTAs; practice lens hides/shows; transcript formatting; debrief cards and support banner; error states; demo replay advances turns/state and completes.
- Playwright E2E (production build, API stubbed or local): welcome → guided demo → all scripted turns → debrief shows three dimensions; restart returns to welcome; keyboard-only path; mobile viewport; axe accessibility scan with zero serious/critical violations.
- Visual snapshots for welcome, live session, coach/support state and debrief at desktop and mobile widths.
- `pnpm lint`, `pnpm typecheck`, `pnpm build` pass.

**Exit criteria:** E2E and accessibility gates pass; no layout overflow at 360 px; production build succeeds.

---

### Phase 6 — Deployment, documentation and cost model

**Deliverables**
- `services/api/Dockerfile`, `agent/Dockerfile`, `apps/web/Dockerfile`, root compose with health checks.
- Deployment recipes: LiveKit Cloud agent (`lk agent create/deploy`, secrets), FastAPI + Postgres (Render/Fly/Railway blueprint, managed Postgres), Next.js (Vercel or container), production env checklist, CORS and auth hardening notes.
- `README.md`: architecture, local quickstart (Docker and native), env reference, how to get keys, running tests, live smoke script, demo mode explanation, troubleshooting.
- `DESIGN_NOTE.md` (one page): design choices, limitations, cost-per-session table with formula, next steps.
- Cost calculation script using published OpenRouter/DeepSeek prices and measured token/character/audio-second assumptions; outputs JSON + markdown table.

**Tests**
- `docker compose config`; Dockerfile lint/static assertions; production `next build`; `pip install`/`uv sync --locked` reproducibility; API container can run migrations + health check.
- Cost script snapshot test: assumptions produce a per-session range and include all three providers, infrastructure amortisation and pricing date.
- Secrets scan (`git grep`/trufflehog-style regex) confirms no key material committed.
- Deployment config validation and a dry-run checklist that the user can follow with real credentials.

**Exit criteria:** a fresh-clone quickstart is verified; all tests from phases 1–5 still pass; docs are accurate and consistent with code.

---

### Phase 7 — Demo video and submission package

**Deliverables**
- Synthetic demo assets: scripted "good" conversation and a short contrasting forceful/rushed excerpt + distress/support moment, with generated voice audio (not real people).
- 3-minute (≤180 s) demo video, 1080p, with narration/captions:
  - 0:00–0:25 problem, brief and character;
  - 0:25–1:40 live/guided conversation showing memory, respectful vs forceful contrast;
  - 1:40–2:10 student-distress step-out and trainer direction;
  - 2:10–2:40 debrief (communication, consent, dignity);
  - 2:40–3:00 architecture, limitations, cost, next steps.
- `docs/demo-script.md` with timestamps, on-screen states and voiceover text.
- `docs/submission-checklist.md` mapping every assignment requirement to evidence (files, tests, video timestamps, screenshots).
- `docs/qa-report.md` with test outputs, browser/device matrix and known gaps (e.g. real-provider smoke status).

**Tests**
- `ffprobe` validates duration ≤180 s, 1920×1080 H.264/AAC, non-silent audio; loudness normalised to about −16 LUFS.
- Frame samples at each chapter verified visually for legibility, no clipped text, no placeholder content, no secrets.
- Playwright final E2E + full Python suites + web build re-run after all changes.
- Requirement-by-requirement checklist signed off.

**Exit criteria:** all suites green, video passes technical checks, and the submission checklist has no unresolved required items.

---

## 5. Assumptions and questions

No blocking questions remain for the build. These defaults are used unless changed:

1. **Keys:** `OPENROUTER_API_KEY` and LiveKit credentials are supplied locally at run time and never committed. Without them, the app runs in guided-demo and rubric-fallback modes; live voice smoke tests are marked pending credentials.
2. **Trainer details:** configurable `TRAINER_NAME` and `TRAINER_CONTACT`; default copy says "your course trainer (see your course handbook)" and includes an emergency-services line. No invented phone number.
3. **Accent/setting:** neutral British-English care-home setting with a warm mature female TTS voice (`heygen/heygen-voice-1-turbo`, voice `nadine`). No real care organisation is depicted.
4. **Auth:** out of scope for the local prototype; deployment docs specify the minimum auth/rate-limit work before public hosting.
5. **Demo video:** recorded from the real UI in guided-demo mode (clearly badged) with synthetic generated voices; live-provider path is covered by tests and a documented smoke script.
6. **Definition of "ends with feedback":** ending is explicit (End practice button, "I'm finished" intent, or disconnect). Coach mode always ends in a support-first debrief.

---

## 6. Definition of done

- [ ] `plan.md` exists and phases were executed in order with gates green.
- [ ] Voice input and voice output work through LiveKit + OpenRouter when keys are present.
- [ ] Margaret stays in character, remembers earlier student details, and shifts behaviour by approach.
- [ ] Student distress reliably triggers out-of-character support and trainer direction.
- [ ] Every completed session produces short communication, consent and dignity feedback.
- [ ] Guided demo works with zero external credentials and is clearly labelled.
- [ ] FastAPI + Postgres + agent + web are containerised, documented and deployable (LiveKit Cloud worker + container host + managed Postgres + Vercel).
- [ ] No real personal data and no committed secrets.
- [ ] 3-minute video, one-page note, README and QA evidence are in the repository.
