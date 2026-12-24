"""Mint short-lived LiveKit join tokens for the student participant."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta

from livekit import api as livekit_api
from margaret_core.config import Settings


def mint_join_token(
    settings: Settings,
    *,
    room_name: str,
    participant_identity: str,
    session_id: uuid.UUID,
    ttl_minutes: int | None = None,
) -> tuple[str, datetime]:
    """Return a signed join JWT and its expiry.

    The token lets the holder join only the named room, publish audio, and
    subscribe to Margaret. Its room configuration asks LiveKit to dispatch
    the Margaret agent worker with the session id in metadata.
    """
    lifetime = ttl_minutes or settings.session_ttl_minutes
    expires_at = datetime.now(UTC) + timedelta(minutes=lifetime)
    metadata = json.dumps({"session_id": str(session_id)}, separators=(",", ":"))
    dispatch = livekit_api.RoomAgentDispatch(
        agent_name=settings.livekit_agent_name,
        metadata=metadata,
    )
    room_config = livekit_api.RoomConfiguration(
        agents=[dispatch],
        metadata=metadata,
        max_participants=2,
        empty_timeout=300,
    )
    grants = livekit_api.VideoGrants(
        room_join=True,
        room=room_name,
        can_publish=True,
        can_subscribe=True,
        can_publish_data=True,
    )
    token = (
        livekit_api.AccessToken(settings.livekit_api_key, settings.livekit_api_secret)
        .with_identity(participant_identity)
        .with_name("Care student")
        .with_metadata(metadata)
        .with_grants(grants)
        .with_room_config(room_config)
        .with_ttl(timedelta(minutes=lifetime))
    )
    return token.to_jwt(), expires_at
