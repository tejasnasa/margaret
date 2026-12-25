from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

import httpx
import jwt
from app.db import SessionRow
from margaret_core.config import Settings
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def _create_session(client: httpx.AsyncClient) -> dict:
    response = await client.post("/api/sessions")
    assert response.status_code == 201, response.text
    body = response.json()
    assert isinstance(body, dict)
    return body


async def test_livekit_token_endpoint_returns_token_source_shape(
    client: httpx.AsyncClient,
    settings: Settings,
) -> None:
    created = await _create_session(client)
    session_id = created["session_id"]

    response = await client.post(
        f"/api/livekit/token?session_id={session_id}",
        json={
            "room_config": {
                "agents": [
                    {
                        "agent_name": "margaret",
                        "metadata": json.dumps({"session_id": session_id}),
                    }
                ]
            }
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == {"server_url", "participant_token"}
    assert body["server_url"] == settings.public_livekit_url
    claims = jwt.decode(
        body["participant_token"],
        settings.livekit_api_secret,
        algorithms=["HS256"],
        audience=None,
    )
    assert claims["sub"] == created["participant_identity"]
    assert claims["video"]["room"] == created["room_name"]
    assert claims["roomConfig"]["agents"][0]["agentName"] == "margaret"
    assert json.loads(claims["metadata"]) == {"session_id": session_id}


async def test_livekit_token_endpoint_rejects_mismatched_room(
    client: httpx.AsyncClient,
) -> None:
    created = await _create_session(client)

    response = await client.post(
        f"/api/livekit/token?session_id={created['session_id']}",
        json={"room_name": "some-other-room"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "room name does not match session"


async def test_livekit_token_endpoint_handles_missing_and_ended_sessions(
    client: httpx.AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    missing = await client.post(f"/api/livekit/token?session_id={uuid.uuid4()}", json={})
    assert missing.status_code == 404

    created = await _create_session(client)
    session_id = uuid.UUID(created["session_id"])
    async with session_factory() as db:
        row = await db.get(SessionRow, session_id)
        assert row is not None
        row.status = "ended"
        row.ended_at = datetime.now(UTC)
        await db.commit()

    ended = await client.post(f"/api/livekit/token?session_id={session_id}", json={})
    assert ended.status_code == 409
    assert ended.json()["detail"] == "session has ended"


async def test_livekit_token_endpoint_requires_session_query(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post("/api/livekit/token", json={})
    assert response.status_code == 422
