# QA report

**Verification date:** 2026-12-25. **Environment:** Windows, Python 3.12 with uv 0.11.3, Node 24.14.1, pnpm 12.11.2, local Docker PostgreSQL 17 (host port 5433) and LiveKit dev server. All data is synthetic.

## Automated checks

| Check | Command | Result |
| --- | --- | --- |
| Python suites (core, API against PostgreSQL, agent, cost/smoke/deployment scripts) | `uv run pytest -q` | **308 passed** |
| Python lint | `uv run ruff check .` | **passed** |
| Python type check | `uv run mypy packages/margaret_core/src services/api/app agent/margaret_agent scripts` | **passed** (35 source files) |
| Frontend unit/component tests | `pnpm --filter @margaret/web test` | **10 files, 63 tests passed** |
| Frontend lint | `pnpm --filter @margaret/web lint` | **passed** |
| Frontend type check | `pnpm --filter @margaret/web typecheck` | **passed** |
| Production web build | `pnpm --filter @margaret/web build` | **passed** (`/` static, `/preview` dynamic QA route) |
| Browser checks | `pnpm --filter @margaret/web exec playwright test` | **34 passed** across desktop + mobile projects (Chromium) |
| Compose validation | `docker compose config --quiet` | **passed** |
| Cost model | `uv run python scripts/cost_model.py --format json` | **passed**; pricing date 2026-12-25, three providers plus infrastructure, snapshots asserted |
| Secrets scan | static test in `scripts/tests/test_deployment_assets.py` | **passed**; no provider key patterns in tracked text files and `.env` ignored |
| Live providers and browser voice path | `uv run python scripts/live_smoke.py` with local `.env.local` | **Passed** on 2026-12-25: STT transcribed the synthetic `main-t2.mp3` fixture (81 characters), LLM returned a non-empty reply, TTS returned 252,668 bytes of PCM for voice `nadine` (a repeat run returned 275,196 bytes); key never printed. The worker's `OpenRouterTTS` adapter separately returned a 44.1 kHz mono PCM frame (2.96 s) after the OpenRouter HeyGen non-SSE compatibility fix. A Chromium run using a synthetic fake microphone then connected through the live room UI on `127.0.0.1:7882`, transcribed student speech, classified a respectful turn and produced a reply remembering `Sam`; physical microphone, speaker playback and Firefox quality were not measured. |

The browser suite was run against a fresh production build before this documentation pass. UI source was not changed afterwards. Per instruction, Playwright was not rerun for the documentation-only changes.

## Browser and device matrix

| Target | Size | Coverage |
| --- | --- | --- |
| Desktop Chromium (Playwright Desktop Chrome, en-GB, Europe/London) | 1440 × 1000 | Welcome, guided demo through all turns, force/rushed contrast, support/coach path, debrief, restart, keyboard-only path, error states, axe scans, visual snapshots |
| Mobile Chromium (Playwright Pixel 7 emulation, en-GB, Europe/London) | 412 × 915 | Same functional, error, accessibility and visual checks |
| Narrow responsive viewport | 360 px wide | No layout overflow / horizontal clipping |

Browser checks stub `/api/demo` or API routes where needed; they make no paid network calls. Visual baselines under `apps/web/e2e/visual.spec.ts-snapshots/` were generated on Windows (`win32`) and are intended to be updated on another OS with `--update-snapshots`.

## Accessibility

- Axe scans on welcome, guided demo, debrief, live room preview states (`live`, `coach`, `support`) and the pause/support dialog found **zero serious or critical** WCAG A/AA violations in the desktop and mobile projects.
- The guided demo is fully playable from the keyboard; the scrollable transcript is a labelled, focusable region.
- Live state is not colour-only: the banner, status text and practice lens give textual approach/trust/mode information; “In character”/“Coach mode” labels are rendered in sentence case.
- Reduced-motion rules are included; audio content is mirrored in captions/transcript.
- Not performed: manual screen-reader testing (NVDA/VoiceOver), Firefox/Safari, or high-contrast OS mode. Automated axe coverage is not a substitute for those.

## Manual and out-of-scope checks

| Item | Status |
| --- | --- |
| Guided demo and rubric-only debrief without credentials | Working; covered by Vitest and Playwright |
| Live voice STT → LLM → TTS through OpenRouter with a real key | **Three-provider smoke and live browser voice path passed** with the local key in `.env.local` (see automated checks). A first browser attempt exposed that OpenRouter's HeyGen route rejects the stock plugin's `stream_format=sse` with a 404; `agent/margaret_agent/tts.py` now sends non-SSE requests and returns 44.1 kHz PCM. A second browser attempt connected but hit 15 s of failed ICE candidate pairs: the LiveKit container advertised only container/public addresses. Compose now advertises the host LAN IP from `LIVEKIT_NODE_IP` (default `127.0.0.1`). With `LIVEKIT_NODE_IP=192.168.1.10`, Playwright Chromium and Firefox 162.0.1 both connected with synthetic microphones and the server selected the LAN host candidate pair. Physical microphone/speaker playback and latency have not been judged interactively. |
| Real microphone permission denied / browser live-room transport | Error UI states and recovery paths are tested with stubs. The Chromium fake-microphone run exercised room connect and a synthetic live turn; physical microphone and Firefox playback/latency remain unmeasured. |
| Docker images rebuilt from scratch in this pass | Not repeated; compose configuration validates, and the local Postgres/API/agent/LiveKit stack was exercised earlier for API integration tests. UI was served natively via Next.js. |
| Deployment | Deliberately local-only; no hosted environment was created. See README limitations. |
| Three-minute demo video | Not produced in this pass; the user plans to handle it later. |
| Secrets / real personal data | None committed; all transcripts, voices and tests use invented people and bundled synthetic audio. |

## Known gaps and risks

- Session APIs are unauthenticated; UUID knowledge is the only access barrier. Add authentication/session ownership, shared rate limiting and retention controls before any hosted pilot.
- Rate limiting is in-memory and per-process, so it resets on restart and does not coordinate multiple API replicas.
- Distress and approach detection are transparent heuristics; regional idioms, multilingual input and ambiguous mixed messages may be misclassified. Strong phrases short-circuit the LLM, while moderate signals require repetition/co-occurrence.
- Live voice depends on provider latency, availability and browser microphone support; the live browser pipeline has been exercised with synthetic fake-microphone audio in Chromium, but no physical-microphone→agent→speaker latency, Firefox playback or audio-quality measurement has been recorded.
- Cost figures are planning assumptions, not invoices. TTS characters and STT audio seconds are the dominant variable costs; see `docs/cost-model.md`.
- Trainer name and contact default to placeholders and must be configured for a real course.
