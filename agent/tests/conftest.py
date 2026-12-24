from __future__ import annotations

import pytest
from margaret_core.config import Settings

TEST_SESSION_ID = "11111111-1111-4111-8111-111111111111"
TEST_INTERNAL_TOKEN = "test-internal-token-0123456789abcdef"
TEST_TRAINER_NAME = "Dr Priya Shah"
TEST_TRAINER_CONTACT = "practice.support@example.invalid"


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        openrouter_api_key="test-openrouter-key",
        api_base_url="http://api.test:8000",
        internal_api_token=TEST_INTERNAL_TOKEN,
        livekit_url="ws://localhost:7880",
        livekit_api_key="test-livekit-key",
        livekit_api_secret="test-livekit-secret",
        livekit_agent_name="margaret",
        trainer_name=TEST_TRAINER_NAME,
        trainer_contact=TEST_TRAINER_CONTACT,
    )
