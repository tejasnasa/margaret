# Submission checklist

Status as of 2026-12-25. Every item below is mapped to evidence in the repository unless marked pending.

## Core deliverables

| Requirement | Evidence | Status |
| --- | --- | --- |
| Voice input and output | `agent/margaret_agent/providers.py` wires OpenRouter STT/LLM/TTS; `agent/margaret_agent/tts.py` handles OpenRouter's non-SSE HeyGen PCM route; `apps/web/components/live-session.tsx` joins LiveKit with mic controls; `services/api/app/livekit_tokens.py` mints scoped join tokens. Live three-provider smoke, the worker TTS adapter check and a Chromium synthetic-microphone live turn passed with `.env.local`; physical microphone/Firefox latency and audio quality remain to be checked interactively. | Implemented; live pipeline verified with synthetic microphone audio |
| Margaret stays in character and remembers earlier details | Persona + memory in `packages/margaret_core/src/margaret_core/persona.py`, state/facts in `state.py`; prompt injection and extraction tests under `packages/margaret_core/tests` and `agent/tests`. Guided demo shows memory updates in the practice lens (`apps/web/lib/demo-fallback.json`). | Verified by tests and guided demo |
| Different response to patient vs rushed/forceful approach | `ApproachClassifier` and `build_turn_directive` in `packages/margaret_core`; `agent/tests` fake-LLM directive tests; guided demo “forceful contrast” scenario; Playwright guided-demo checks. | Verified by tests and guided demo |
| Steps out of character for genuine student distress and directs to a trainer | `StudentDistressDetector`, `build_out_of_character_reply`, coach mode lock in core/agent; support flow and focus-trapped dialog in `apps/web/components/support-dialog.tsx` and `live-session.tsx`; support debrief scenario. | Verified by tests and guided demo |
| Short feedback on communication, consent and dignity | `packages/margaret_core/src/margaret_core/feedback.py` rubric + API LLM fallback in `services/api/app/llm.py`; `apps/web/components/debrief-screen.tsx`. | Verified by tests and guided demo |
| Local-first, no key needed for guided demo and rubric debrief | Bundled `apps/web/public/demo/*.mp3` and `apps/web/lib/demo-fallback.json`; empty key falls back to rubric. | Verified by tests and guided demo |
| No real student or resident data | All names, scenarios, transcripts, audio and test fixtures are synthetic and invented. | Verified by inspection |

## Stack and engineering

| Requirement | Evidence | Status |
| --- | --- | --- |
| FastAPI + PostgreSQL | `services/api/app`, SQLAlchemy async models, Alembic migration, API tests against PostgreSQL 17. | Passed |
| LiveKit agent worker | `agent/agent.py`, `agent/margaret_agent`, Dockerfile, unit and runtime tests. | Passed |
| Next.js + LiveKit Agents UI | Next.js 15 App Router, React 19, Tailwind 4, editable Agents UI components under `apps/web/components`. | Passed build/lint/typecheck/tests |
| Local LiveKit dev server | `docker-compose.yml` local `livekit` service with `devkey`/`secret`; `--node-ip ${LIVEKIT_NODE_IP:-127.0.0.1}` advertises a reachable host IP for browser ICE candidates and is asserted by the deployment-asset test. | Configured; ICE connection exercised in Chromium and Firefox |
| Safe secrets handling | `.env` ignored; `.env.example` empty `OPENROUTER_API_KEY`; secret scan test passes; smoke script never prints keys. | Passed |
| Tests and quality gates | `docs/qa-report.md`: 308 Python tests, 63 Vitest tests, 34 Chromium checks, live three-provider smoke + TTS adapter check, ruff, mypy, ESLint, tsc, production build, `docker compose config`. | Passed |
| Accessibility and responsive layout | Axe checks (zero serious/critical), keyboard guided demo, 360 px responsive test, desktop + Pixel 7 viewports. | Passed; manual screen-reader audit not done |
| Cost-per-session model | `scripts/cost_model.py`, `docs/cost-model.md`, snapshot tests; typical ≈ $0.032 all-in with provider-only $0.013–$0.030 range before hosting. | Passed |
| Deployable path documented, not deployed | README architecture/limits and future production notes. No hosted environment or deployment files were produced by request. | Local prototype only |

## Documentation

| Deliverable | Path | Status |
| --- | --- | --- |
| Quickstart, architecture, env reference, tests, troubleshooting | `README.md` | Complete |
| One-page design note with choices, limitations, cost and next steps | `DESIGN_NOTE.md` | Complete |
| Cost model and pricing assumptions (checked 2026-12-25) | `docs/cost-model.md` | Complete |
| QA results, browser matrix and known gaps | `docs/qa-report.md` | Complete |
| Original plan | `plan.md` | Present |

## Pending items

| Item | Notes |
| --- | --- |
| Interactive browser live-session check | The LAN-IP ICE fix and earlier HeyGen non-SSE TTS fix are in place; Chromium and Firefox 162 synthetic-microphone sessions connected through the live room. Open `http://localhost:3000` fresh with a real microphone and headphones, confirm conversational latency and audio quality, then close this row. |
| Three-minute demo video | Not recorded in this pass; the user will handle the video later. Recording script: `docs/demo-video-script.md`. Suggested assets: guided demo scenarios, contrasting forceful/rushed excerpt, support moment and debrief; `apps/web/e2e/visual.spec.ts-snapshots` contains reference stills. |
