# Margaret — voice role-play practice studio

A local-first prototype for practising a sensitive care conversation. A nursing student talks by voice with **Margaret**, a fictional 82-year-old resident with mild memory loss who is reluctant to shower. Margaret stays in character, remembers what the student tells her, responds differently to patient versus rushed or forceful approaches, and steps out of role-play to direct the student to a trainer when it sounds like the student is genuinely distressed. Every completed session ends with short feedback on **communication, consent and dignity**.

Everyone and everything in this repository is synthetic: the scripted scenarios, transcripts, audio clips and test data. Margaret is not a real person and this is not clinical advice or a real care-home service.

## Quick start (local only)

Prerequisites: Python 3.12, [uv](https://docs.astral.sh/uv/) 0.11+, Node 24, pnpm 12, Docker Desktop (or another Docker engine). The default local stack uses Docker for PostgreSQL 17 and the LiveKit dev server.

```powershell
# 1. Local configuration (safe defaults; no key needed for guided demo)
Copy-Item .env.example .env
# Optional: put machine-specific overrides such as your key in .env.local

# 2. Install both stacks
uv sync --locked --all-packages
pnpm install --frozen-lockfile

# 3. Start Postgres (host port 5433) and the local LiveKit dev server
docker compose up -d postgres livekit

# 4. Database migration + FastAPI on :8000
uv run --package margaret-api alembic -c services/api/alembic.ini upgrade head
uv run --package margaret-api uvicorn app.main:app --app-dir services/api --reload --port 8000

# 5. LiveKit agent worker (new terminal; downloads Silero VAD once)
uv run --package margaret-agent python agent/agent.py download-files
uv run --package margaret-agent python agent/agent.py dev

# 6. Web studio (new terminal), open http://localhost:3000
pnpm --filter @margaret/web dev
```

You can instead run the backend and worker in Docker: `docker compose up -d --build`, then start only the web app with step 6. The API container applies migrations and exposes `/health` and `/ready`.

**Guided demo works immediately with no credentials.** It is clearly badged “Guided demo — not a live AI session” and plays bundled synthetic MP3 voices through four scenarios. Debriefs use the deterministic rubric fallback without a key.

### Enabling live voice (optional)

1. Create an OpenRouter key at <https://openrouter.ai/keys> and add credits.
2. Put `OPENROUTER_API_KEY=...` in your local `.env.local` (or `.env`). Both are ignored; `.env.local` overrides `.env`.
3. Restart the API and agent worker (if using Docker, pass the key through your shell or a root `.env`).
4. Open `http://localhost:3000` on the machine running Docker and choose **Begin voice session**. The bundled LiveKit service advertises the host IP from `LIVEKIT_NODE_IP` (default `127.0.0.1`) so the browser can reach the published media ports. Set `LIVEKIT_NODE_IP` in `.env` to the machine's LAN IPv4 (for example `192.168.1.10`) when using Firefox or another device. Microphone access requires `localhost` or HTTPS.
5. Optionally verify the three providers manually:

   ```powershell
   uv run python scripts/live_smoke.py
   ```

   Without a key the script exits with status `2`, prints a pending message and makes **no network request**. With a key it sends one short synthetic clip to STT (`openai/gpt-transcribe`), one tiny chat request to the LLM (`deepseek/deepseek-v4.1-flash-1214`) and one short phrase to TTS (`heygen/heygen-voice-1-turbo`, voice `nadine`, PCM); it prints only lengths and model IDs, never the key. This smoke check passed with a local key on 2026-12-25 for all three providers. Interactive browser microphone latency and audio quality have not been measured.

## What is in the box

| Path | Purpose |
| --- | --- |
| `packages/margaret_core` | Shared settings, persona/prompt, approach classifier, distress detector, state reducer, memory facts, feedback rubric |
| `services/api` | FastAPI + SQLAlchemy async + Alembic; session creation, LiveKit join tokens, internal turn/state/finish routes, debrief generation, rate limiting |
| `agent` | LiveKit Agents worker: `MargaretAgent`, OpenRouter provider wiring, agent state publishing, graceful session finishing |
| `apps/web` | Next.js 15 / React 19 practice studio using editable LiveKit Agents UI components |
| `scripts/cost_model.py` | Transparent per-session cost model (prices checked 2026-12-25) |
| `scripts/live_smoke.py` | Opt-in paid three-provider smoke test |
| `docs/` | Cost model, QA record and submission checklist |
| `plan.md` | Original scope, decisions and gates |

### Architecture

- **Browser:** Next.js joins a LiveKit room with a short-lived token minted by FastAPI, renders the Agents UI transcript/visualizer/mic controls, and shows a local **Practice lens** (approach, trust, remembered details) fed by `margaret.state` data messages. No raw system prompts are sent to the browser.
- **LiveKit agent worker:** registers as `margaret`, is dispatched explicitly per session, and builds `AgentSession(stt, llm, tts, vad)` against OpenRouter. On each completed student turn it classifies approach and distress, updates `ConversationState`, injects hidden guidance into the LLM context, and persists turns/state snapshots through the internal API. Strong student distress short-circuits the LLM and locks the session into a support-first out-of-character reply.
- **FastAPI + PostgreSQL:** sessions, turns, state snapshots and feedback are stored with idempotency constraints. Finish is idempotent; feedback uses DeepSeek Flash when a key is configured and otherwise falls back to the deterministic rubric.
- **Guided demo:** bundled static JSON and MP3s served by the web app; does not call the API, agent or any paid provider, and works offline.

## Behaviour and safety boundaries

- **Approach:** weighted, explainable patterns classify respectful, rushed, forceful and neutral turns. Respectful turns build trust; repeated rushing or force lowers trust and blocks progress. “No” or a declined shower is never treated as failure.
- **Memory:** name, role, offers, commitments and preferences from earlier turns are extracted into the state and appear in later prompts and the practice lens. Contradictions update the stored fact.
- **Distress vs. resistance:** strong distress signals escalate immediately; moderate signals require repetition or co-occurrence. Ordinary frustration aimed at Margaret stays in character and is treated as forceful rather than distressed.
- **Out of character:** once support mode is triggered, Margaret does not return to role-play. The reply names the configured trainer and explains that wellbeing comes first, with an emergency-services line. A manual **I need to pause** control opens the same support path with audio muted.
- **Debrief:** three short sections — communication, consent, dignity — plus moments that mattered, a next-time tip and a support banner when needed.
- **Local prototype limits:** session endpoints are unauthenticated; session IDs are UUIDs and no listing endpoint exists, but anyone holding a UUID could access that session. Rate limiting is an in-memory per-IP token bucket, so it resets on restart and is per-process. Before exposing this publicly you would need real authentication/session ownership, a shared rate-limit store, secret management, TLS/WSS, retention/deletion rules and audit logging. The repo is deliberately not deployed.

## Configuration reference

Settings load from process environment, then `.env`, then `.env.local` (later files override earlier ones). `APP_ENV=production` refuses development LiveKit credentials and a missing OpenRouter key, but no production deployment is configured here.

| Variable | Default | Notes |
| --- | --- | --- |
| `APP_ENV` | `local` | `local`, `test` or `production` |
| `LOG_LEVEL` | `INFO` | `DEBUG`/`INFO`/`WARNING`/`ERROR` |
| `DATABASE_URL` | `postgresql+asyncpg://margaret:margaret@localhost:5433/margaret` | `postgres://` / `postgresql://` forms are normalised to asyncpg |
| `POSTGRES_PORT` | `5433` | Host port only; avoids colliding with a local 5432 server |
| `LIVEKIT_URL` | `ws://localhost:7880` | Worker/API server URL |
| `LIVEKIT_PUBLIC_URL` | falls back to `LIVEKIT_URL` | Browser `wss://` URL when different |
| `LIVEKIT_NODE_IP` | `127.0.0.1` | Host IPv4 advertised by the local LiveKit dev server for browser media; use the machine's LAN IP for Firefox or other devices |
| `LIVEKIT_API_KEY` / `LIVEKIT_API_SECRET` | `devkey` / `secret` | Local dev server credentials only |
| `LIVEKIT_AGENT_NAME` | `margaret` | Explicit worker dispatch name |
| `INTERNAL_API_TOKEN` | `dev-internal-token-change-me` | Shared `X-Internal-Token` for agent→API calls |
| `OPENROUTER_API_KEY` | empty | Enables live STT/LLM/TTS and LLM debrief; empty keeps offline modes |
| `OPENROUTER_BASE_URL` | `https://openrouter.ai/api/v1` | Provider base URL |
| `STT_MODEL` / `LLM_MODEL` / `TTS_MODEL` | `openai/gpt-transcribe` / `deepseek/deepseek-v4.1-flash-1214` / `heygen/heygen-voice-1-turbo` | Fixed prototype providers |
| `TTS_VOICE` / `TTS_RESPONSE_FORMAT` / `TTS_SAMPLE_RATE` | `nadine` / `pcm` / `44100` | Voice settings; OpenRouter HeyGen PCM is 44.1 kHz mono |
| `TRAINER_NAME` / `TRAINER_CONTACT` | `your course trainer` / `your course handbook` | Shown in support replies and debrief; change for your course |
| `API_BASE_URL` | `http://localhost:8000` | Agent→API URL; compose uses `http://api:8000` |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated allowlist |
| `RATE_LIMIT_PER_MINUTE` | `30` | Session-creation token bucket per IP |
| `SESSION_TTL_MINUTES` / `MAX_TURN_CHARS` / `MAX_REQUEST_BYTES` | `60` / `2000` / `65536` | Session and payload limits |
| `NEXT_PUBLIC_API_BASE_URL` | empty | Empty uses the Next `/api` rewrite to `API_PROXY_TARGET` |
| `API_PROXY_TARGET` | `http://localhost:8000` | Next.js rewrite target; read at build/start |
| `NEXT_PUBLIC_LIVEKIT_URL` | `ws://localhost:7880` | Optional browser override; token response also supplies server URL |
| `NEXT_PUBLIC_TRAINER_NAME` / `NEXT_PUBLIC_TRAINER_CONTACT` | same as server defaults | Displayed on support/debrief screens |
| `ENABLE_UI_PREVIEW` | unset | Set to `1` with `NODE_ENV=development` or `ENABLE_UI_PREVIEW=1` to expose the internal `/preview` QA route; disabled otherwise |

## Tests and checks

Run these from the repository root:

```powershell
uv run pytest                                   # Python suites incl. API against PostgreSQL (needs compose postgres + .env)
uv run ruff check .
uv run mypy packages/margaret_core/src services/api/app agent/margaret_agent scripts
pnpm --filter @margaret/web lint
pnpm --filter @margaret/web typecheck
pnpm --filter @margaret/web test               # Vitest + Testing Library
pnpm --filter @margaret/web build              # production Next build
pnpm --filter @margaret/web exec playwright test   # optional browser checks; requires a fresh build and free port 3000
uv run python scripts/cost_model.py            # markdown table; add --format json for JSON
```

Browser checks use production `next start` on port 3000 and stub paid API routes; no paid network calls are made by tests. Visual baselines under `apps/web/e2e/visual.spec.ts-snapshots/` were generated on Windows and may need `--update-snapshots` on another OS. The API suite needs the Docker Postgres on host port 5433 (or a matching `DATABASE_URL`). The internal QA preview route `/preview?state=live|coach|support` is available only under the gate above.

## Cost

Typical local planning estimate for a five-minute session: **about $0.032 all-in** at 1,000 sessions/month, or **$0.013–$0.030** in provider usage across lean to heavy sessions before hosting. See [docs/cost-model.md](docs/cost-model.md) and the one-page [DESIGN_NOTE.md](DESIGN_NOTE.md) for assumptions, formulas and pricing date.

## Troubleshooting

- **Guided demo works but live session shows “We couldn't bring Margaret into the room”:** check the agent log shows `margaret` registered against `ws://localhost:7880` and the API log shows token requests succeeding. If both are healthy, the browser could not complete WebRTC media: check `docker compose logs livekit` for `removing participant without connection` and set `LIVEKIT_NODE_IP` in `.env` to the machine's LAN IPv4 (for example `192.168.1.10`), then recreate LiveKit with `docker compose up -d --force-recreate livekit`. Firefox rejects the default `127.0.0.1` ICE candidate; a LAN IP works for browsers on this machine and other devices once the media ports are reachable.
- **Microphone access denied:** allow microphone permission for `localhost`; use `http://localhost:3000` rather than a LAN IP. If playback is blocked by autoplay policy, use the on-page audio control.
- **Live session reports missing `OPENROUTER_API_KEY`:** add it to `.env.local` (or `.env`), restart API and agent, or continue with the guided demo.
- **Port 5432 in use:** compose publishes Postgres on `5433` by default; keep `DATABASE_URL` and `POSTGRES_PORT` consistent if you override it.
- **Port 3000 in use:** stop the previous Next server before running a production build or Playwright (`next build` and `next dev` must not share `.next` concurrently).
- **Postgres connection errors after changing credentials:** `docker compose down -v` removes the local volume so the next start re-initialises the database.
- **Playwright snapshot mismatch:** baselines are OS-specific; regenerate intentional changes with `pnpm --filter @margaret/web exec playwright test --update-snapshots`, then rerun without the flag.
- **`live_smoke.py` exits `2`:** no `OPENROUTER_API_KEY` is configured; nothing was sent and no money was spent.
