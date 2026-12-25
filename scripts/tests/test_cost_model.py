from __future__ import annotations

import json

import pytest

from scripts import cost_model


def test_cost_model_includes_all_three_providers_and_infrastructure() -> None:
    model = cost_model.build_cost_model()

    assert model["pricing_date"] == "2026-12-25"
    assert model["models"] == {
        "stt": "openai/gpt-transcribe",
        "llm": "deepseek/deepseek-v4.1-flash-1214",
        "tts": "heygen/heygen-voice-1-turbo",
    }
    assert len(model["scenarios"]) == 3
    for scenario in model["scenarios"]:
        costs = scenario["costs_usd"]
        assert costs["stt"] > 0
        assert costs["llm"] > 0
        assert costs["tts"] > 0
        assert costs["infrastructure"] > 0
        assert costs["providers_subtotal"] == pytest.approx(
            costs["stt"] + costs["llm"] + costs["tts"], abs=1e-6
        )
        assert costs["total"] == pytest.approx(
            costs["providers_subtotal"] + costs["infrastructure"], abs=1e-6
        )


def test_cost_model_snapshot_values() -> None:
    model = cost_model.build_cost_model()
    by_name = {scenario["name"]: scenario for scenario in model["scenarios"]}

    lean = by_name["lean"]["costs_usd"]
    assert lean["stt"] == pytest.approx(0.00675)
    assert lean["llm"] == pytest.approx(0.000254, abs=1e-6)
    assert lean["tts"] == pytest.approx(0.0064)
    assert lean["providers_subtotal"] == pytest.approx(0.013404, abs=1e-6)
    assert lean["infrastructure"] == pytest.approx(0.004333, abs=1e-6)
    assert lean["total"] == pytest.approx(0.017737, abs=1e-6)

    typical = by_name["typical"]["costs_usd"]
    assert typical["stt"] == pytest.approx(0.009)
    assert typical["llm"] == pytest.approx(0.00045, abs=1e-6)
    assert typical["tts"] == pytest.approx(0.0096)
    assert typical["providers_subtotal"] == pytest.approx(0.01905, abs=1e-6)
    assert typical["infrastructure"] == pytest.approx(0.013)
    assert typical["total"] == pytest.approx(0.03205, abs=1e-6)

    heavy = by_name["heavy"]["costs_usd"]
    assert heavy["providers_subtotal"] == pytest.approx(0.030395, abs=1e-6)
    assert heavy["infrastructure"] == pytest.approx(0.065)
    assert heavy["total"] == pytest.approx(0.095395, abs=1e-6)

    summary = model["summary"]
    assert summary["providers_only_usd"]["min"] == pytest.approx(0.013404, abs=1e-6)
    assert summary["providers_only_usd"]["max"] == pytest.approx(0.030395, abs=1e-6)
    assert summary["all_in_usd"]["min"] == pytest.approx(0.017737, abs=1e-6)
    assert summary["all_in_usd"]["max"] == pytest.approx(0.095395, abs=1e-6)
    assert summary["typical_all_in_usd"] == pytest.approx(0.03205, abs=1e-6)


def test_cost_model_cli_outputs_markdown_and_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert cost_model.main(["--format", "markdown"]) == 0
    markdown = capsys.readouterr().out
    assert "2026-12-25" in markdown
    assert "openai/gpt-transcribe" in markdown
    assert "deepseek/deepseek-v4.1-flash-1214" in markdown
    assert "heygen/heygen-voice-1-turbo" in markdown
    assert "Infrastructure" in markdown
    assert "| Typical |" in markdown

    assert cost_model.main(["--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["summary"]["typical_all_in_usd"] == pytest.approx(0.03205, abs=1e-6)
    assert "caveats" in payload and payload["caveats"]
    assert "pricing_date" in payload
