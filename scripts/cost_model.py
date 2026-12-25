"""Per-session cost model for the Margaret voice role-play.

Prices are list prices in USD from OpenRouter's public model pages on the
``PRICING_DATE`` below. Usage and hosting figures are explicit planning
assumptions for a roughly five-minute practice session, not measurements from
a paid session. Update the constants when provider pricing changes and run the
snapshot tests again.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from typing import Any

PRICING_DATE = "2026-12-25"
CURRENCY = "USD"

# OpenRouter model pages / models API, checked on PRICING_DATE.
PRICING: dict[str, float] = {
    "stt_usd_per_audio_second": 0.000075,  # openai/gpt-transcribe, $0.0045/min
    "llm_input_usd_per_million_tokens": 0.013,  # deepseek/deepseek-v4.1-flash-1214
    "llm_output_usd_per_million_tokens": 0.21,  # deepseek/deepseek-v4.1-flash-1214
    "llm_cache_read_usd_per_million_tokens": 0.006,  # not assumed in the base case
    "tts_usd_per_million_characters": 4.00,  # heygen/heygen-voice-1-turbo, standard
}

SOURCES: dict[str, str] = {
    "stt": "https://openrouter.ai/openai/gpt-transcribe",
    "llm": "https://openrouter.ai/deepseek/deepseek-v4.1-flash-1214",
    "tts": "https://openrouter.ai/heygen/heygen-voice-1-turbo",
    "pricing_page": "https://openrouter.ai/pricing",
}


@dataclass(frozen=True)
class Scenario:
    name: str
    label: str
    session_minutes: int
    stt_audio_seconds: int
    llm_input_tokens: int
    llm_output_tokens: int
    tts_characters: int
    infra_monthly_usd: float
    sessions_per_month: int
    notes: str


SCENARIOS: tuple[Scenario, ...] = (
    Scenario(
        name="lean",
        label="Lean",
        session_minutes=5,
        stt_audio_seconds=90,
        llm_input_tokens=7_400,
        llm_output_tokens=750,
        tts_characters=1_600,
        infra_monthly_usd=13.00,
        sessions_per_month=3_000,
        notes="Short turns and high volume (3,000 sessions/month).",
    ),
    Scenario(
        name="typical",
        label="Typical",
        session_minutes=5,
        stt_audio_seconds=120,
        llm_input_tokens=13_600,
        llm_output_tokens=1_300,
        tts_characters=2_400,
        infra_monthly_usd=13.00,
        sessions_per_month=1_000,
        notes=(
            "5-minute session, about 10 turns, 120 s of student speech, "
            "2,400 spoken characters including debrief, 1,000 sessions/month."
        ),
    ),
    Scenario(
        name="heavy",
        label="Heavy",
        session_minutes=5,
        stt_audio_seconds=180,
        llm_input_tokens=30_400,
        llm_output_tokens=2_380,
        tts_characters=4_000,
        infra_monthly_usd=13.00,
        sessions_per_month=200,
        notes="Longer turns, more context and a low-volume pilot (200 sessions/month).",
    ),
)


def calculate_scenario(scenario: Scenario) -> dict[str, Any]:
    """Return itemised USD costs and the formulas used for one scenario."""
    stt = scenario.stt_audio_seconds * PRICING["stt_usd_per_audio_second"]
    llm_input = (
        scenario.llm_input_tokens
        / 1_000_000
        * PRICING["llm_input_usd_per_million_tokens"]
    )
    llm_output = (
        scenario.llm_output_tokens
        / 1_000_000
        * PRICING["llm_output_usd_per_million_tokens"]
    )
    llm = llm_input + llm_output
    tts = (
        scenario.tts_characters
        / 1_000_000
        * PRICING["tts_usd_per_million_characters"]
    )
    providers = stt + llm + tts
    infrastructure = scenario.infra_monthly_usd / scenario.sessions_per_month
    total = providers + infrastructure

    return {
        "name": scenario.name,
        "label": scenario.label,
        "notes": scenario.notes,
        "assumptions": asdict(scenario),
        "costs_usd": {
            "stt": round(stt, 6),
            "llm": round(llm, 6),
            "llm_input": round(llm_input, 6),
            "llm_output": round(llm_output, 6),
            "tts": round(tts, 6),
            "providers_subtotal": round(providers, 6),
            "infrastructure": round(infrastructure, 6),
            "total": round(total, 6),
        },
        "formulas": {
            "stt": "audio_seconds × $0.000075",
            "llm": "input_tokens ÷ 1e6 × $0.013 + output_tokens ÷ 1e6 × $0.21",
            "tts": "characters ÷ 1e6 × $4.00",
            "infrastructure": "monthly_hosting_usd ÷ sessions_per_month",
            "total": "stt + llm + tts + infrastructure",
        },
    }


def build_cost_model() -> dict[str, Any]:
    scenarios = [calculate_scenario(scenario) for scenario in SCENARIOS]
    provider_totals = [item["costs_usd"]["providers_subtotal"] for item in scenarios]
    totals = [item["costs_usd"]["total"] for item in scenarios]
    return {
        "pricing_date": PRICING_DATE,
        "currency": CURRENCY,
        "models": {
            "stt": "openai/gpt-transcribe",
            "llm": "deepseek/deepseek-v4.1-flash-1214",
            "tts": "heygen/heygen-voice-1-turbo",
        },
        "pricing": PRICING,
        "sources": SOURCES,
        "scenarios": scenarios,
        "summary": {
            "providers_only_usd": {
                "min": min(provider_totals),
                "max": max(provider_totals),
            },
            "all_in_usd": {"min": min(totals), "max": max(totals)},
            "typical_all_in_usd": scenarios[1]["costs_usd"]["total"],
        },
        "caveats": [
            "Planning assumptions, not a paid-session invoice; token and character counts vary with conversation length and TTS verbosity.",
            "No prompt-cache discounts are assumed even though cache reads are cheaper.",
            "STT is billed on student audio sent to the provider; if a client streams all 300 s of a 5-minute session, STT rises to $0.02250.",
            "Infrastructure uses an illustrative $13/month (API web service + managed PostgreSQL); LiveKit Cloud plan/overage and paid Vercel tiers are extra.",
            "Prices move; confirm on the linked OpenRouter pages before budgeting.",
        ],
    }


def render_markdown(model: dict[str, Any]) -> str:
    lines = [
        "# Margaret cost model",
        "",
        f"**Pricing checked:** {model['pricing_date']} (USD, list prices).",
        "",
        "Models: "
        f"STT `{model['models']['stt']}` · "
        f"LLM `{model['models']['llm']}` · "
        f"TTS `{model['models']['tts']}` (voice `nadine`, PCM).",
        "",
        "## Unit prices",
        "",
        "| Provider | Unit price | Source |",
        "| --- | ---: | --- |",
        f"| STT | ${model['pricing']['stt_usd_per_audio_second']:.6f}/audio s (${model['pricing']['stt_usd_per_audio_second'] * 60:.4f}/min) | {model['sources']['stt']} |",
        f"| LLM input | ${model['pricing']['llm_input_usd_per_million_tokens']:.3f}/1M tokens | {model['sources']['llm']} |",
        f"| LLM output | ${model['pricing']['llm_output_usd_per_million_tokens']:.2f}/1M tokens | {model['sources']['llm']} |",
        f"| LLM cache read (not assumed) | ${model['pricing']['llm_cache_read_usd_per_million_tokens']:.3f}/1M tokens | {model['sources']['llm']} |",
        f"| TTS | ${model['pricing']['tts_usd_per_million_characters']:.2f}/1M characters | {model['sources']['tts']} |",
        "",
        "## Per-session estimates (USD)",
        "",
        "| Scenario | STT | LLM | TTS | Providers only | Infrastructure | **All-in** |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for item in model["scenarios"]:
        costs = item["costs_usd"]
        lines.append(
            f"| {item['label']} | ${costs['stt']:.4f} | ${costs['llm']:.4f} | "
            f"${costs['tts']:.4f} | ${costs['providers_subtotal']:.4f} | "
            f"${costs['infrastructure']:.4f} | **${costs['total']:.4f}** |"
        )

    lines.extend(["", "## Formula", ""])
    lines.extend(
        [
            "- `STT = student_audio_seconds × $0.000075`",
            "- `LLM = input_tokens ÷ 1,000,000 × $0.013 + output_tokens ÷ 1,000,000 × $0.21`",
            "- `TTS = spoken_characters ÷ 1,000,000 × $4.00`",
            "- `Infrastructure per session = monthly_hosting_usd ÷ sessions_per_month`",
            "- `All-in per session = STT + LLM + TTS + infrastructure per session`",
        ]
    )
    lines.extend(["", "## Assumptions and caveats", ""])
    for item in model["scenarios"]:
        a = item["assumptions"]
        lines.append(
            f"- **{item['label']}** ({a['session_minutes']} min, {a['sessions_per_month']:,} sessions/month, "
            f"${a['infra_monthly_usd']:.2f}/month hosting, {a['stt_audio_seconds']} s STT, "
            f"{a['llm_input_tokens']:,} input / {a['llm_output_tokens']:,} output tokens, "
            f"{a['tts_characters']:,} TTS characters): {item['notes']}"
        )
    lines.append("")
    for caveat in model["caveats"]:
        lines.append(f"- {caveat}")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Estimate Margaret cost per session")
    parser.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="Output format (default: markdown).",
    )
    args = parser.parse_args(argv)
    model = build_cost_model()
    if args.format == "json":
        print(json.dumps(model, indent=2))
    else:
        print(render_markdown(model))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
