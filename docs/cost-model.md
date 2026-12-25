# Margaret cost model

**Pricing checked:** 2026-12-25 (USD, list prices).

Models: STT `openai/gpt-transcribe` · LLM `deepseek/deepseek-v4.1-flash-1214` · TTS `heygen/heygen-voice-1-turbo` (voice `nadine`, PCM).

## Unit prices

| Provider | Unit price | Source |
| --- | ---: | --- |
| STT | $0.000075/audio s ($0.0045/min) | https://openrouter.ai/openai/gpt-transcribe |
| LLM input | $0.013/1M tokens | https://openrouter.ai/deepseek/deepseek-v4.1-flash-1214 |
| LLM output | $0.21/1M tokens | https://openrouter.ai/deepseek/deepseek-v4.1-flash-1214 |
| LLM cache read (not assumed) | $0.006/1M tokens | https://openrouter.ai/deepseek/deepseek-v4.1-flash-1214 |
| TTS | $4.00/1M characters | https://openrouter.ai/heygen/heygen-voice-1-turbo |

## Per-session estimates (USD)

| Scenario | STT | LLM | TTS | Providers only | Infrastructure | **All-in** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lean | $0.0067 | $0.0003 | $0.0064 | $0.0134 | $0.0043 | **$0.0177** |
| Typical | $0.0090 | $0.0004 | $0.0096 | $0.0191 | $0.0130 | **$0.0321** |
| Heavy | $0.0135 | $0.0009 | $0.0160 | $0.0304 | $0.0650 | **$0.0954** |

## Formula

- `STT = student_audio_seconds × $0.000075`
- `LLM = input_tokens ÷ 1,000,000 × $0.013 + output_tokens ÷ 1,000,000 × $0.21`
- `TTS = spoken_characters ÷ 1,000,000 × $4.00`
- `Infrastructure per session = monthly_hosting_usd ÷ sessions_per_month`
- `All-in per session = STT + LLM + TTS + infrastructure per session`

## Assumptions and caveats

- **Lean** (5 min, 3,000 sessions/month, $13.00/month hosting, 90 s STT, 7,400 input / 750 output tokens, 1,600 TTS characters): Short turns and high volume (3,000 sessions/month).
- **Typical** (5 min, 1,000 sessions/month, $13.00/month hosting, 120 s STT, 13,600 input / 1,300 output tokens, 2,400 TTS characters): 5-minute session, about 10 turns, 120 s of student speech, 2,400 spoken characters including debrief, 1,000 sessions/month.
- **Heavy** (5 min, 200 sessions/month, $13.00/month hosting, 180 s STT, 30,400 input / 2,380 output tokens, 4,000 TTS characters): Longer turns, more context and a low-volume pilot (200 sessions/month).

- Planning assumptions, not a paid-session invoice; token and character counts vary with conversation length and TTS verbosity.
- No prompt-cache discounts are assumed even though cache reads are cheaper.
- STT is billed on student audio sent to the provider; if a client streams all 300 s of a 5-minute session, STT rises to $0.02250.
- Infrastructure uses an illustrative $13/month (API web service + managed PostgreSQL); LiveKit Cloud plan/overage and paid Vercel tiers are extra.
- Prices move; confirm on the linked OpenRouter pages before budgeting.
