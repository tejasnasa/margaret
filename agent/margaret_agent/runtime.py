"""LiveKit runtime integration for the Margaret voice worker."""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
import uuid
from collections.abc import AsyncIterable, AsyncIterator, Awaitable, Callable
from typing import Any, Protocol

from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    JobProcess,
    TurnHandlingOptions,
)
from livekit.agents.llm.tool_context import StopResponse
from livekit.agents.voice.room_io import RoomOptions
from livekit.plugins import silero
from margaret_core.config import ConfigurationError, Settings
from margaret_core.directives import build_turn_directive
from margaret_core.models import Approach, ConversationState, Speaker
from margaret_core.persona import OPENING_LINE, build_system_prompt

from margaret_agent.conversation import (
    STATE_TOPIC,
    PracticeConversation,
    RecordedTurn,
    StudentTurnPlan,
    build_state_message,
)
from margaret_agent.persistence import AgentApiClient
from margaret_agent.providers import build_providers

logger = logging.getLogger(__name__)

StatePublisher = Callable[[str], Awaitable[None] | None]
EndRequester = Callable[[str], Awaitable[None]]
LlmCall = Callable[
    [Any, Any, Any],
    AsyncIterable[Any] | Awaitable[AsyncIterable[Any]],
]
_AGENT_NAME_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")


class PersistenceClient(Protocol):
    """Subset of the internal API client used by the agent."""

    async def append_turn(
        self,
        session_id: uuid.UUID | str,
        *,
        client_turn_id: str,
        speaker: Speaker,
        text: str,
        approach: Approach | None,
    ) -> dict[str, Any]: ...

    async def append_state(
        self,
        session_id: uuid.UUID | str,
        *,
        state: ConversationState,
        client_snapshot_id: str,
    ) -> dict[str, Any]: ...

    async def finish(
        self,
        session_id: uuid.UUID | str,
        *,
        reason: str,
    ) -> dict[str, Any]: ...


def extract_session_id(metadata: str | None) -> str:
    """Read and validate the session identifier from agent dispatch metadata."""
    if not metadata:
        raise ValueError("agent dispatch metadata is missing session_id")
    try:
        payload = json.loads(metadata)
    except json.JSONDecodeError as exc:
        raise ValueError("agent dispatch metadata is not valid JSON") from exc
    if not isinstance(payload, dict):
        raise ValueError("agent dispatch metadata must be a JSON object")
    raw = payload.get("session_id")
    if not isinstance(raw, str):
        raise ValueError("agent dispatch metadata is missing session_id")
    try:
        return str(uuid.UUID(raw))
    except ValueError as exc:
        raise ValueError("agent dispatch metadata has an invalid session_id") from exc


def validate_agent_name(name: str) -> str:
    cleaned = name.strip()
    if not cleaned or len(cleaned) > 64 or any(char not in _AGENT_NAME_CHARS for char in cleaned):
        raise ConfigurationError(
            "LIVEKIT_AGENT_NAME must be 1-64 letters, numbers, underscores or hyphens"
        )
    return cleaned


def inject_turn_directive(chat_ctx: Any, directive: str) -> Any:
    """Return a copy of the chat context with hidden guidance after the system prompt."""
    augmented = chat_ctx.copy()
    message = _system_message(directive)
    insert_at = 0
    for index, item in enumerate(augmented.items):
        if getattr(item, "role", None) == "system":
            insert_at = index + 1
        else:
            break
    augmented.items.insert(insert_at, message)
    return augmented


def _system_message(content: str) -> Any:
    from livekit.agents import llm

    return llm.ChatMessage(role="system", content=[content])


def _chunk_text(chunk: Any) -> str:
    if isinstance(chunk, str):
        return chunk
    delta = getattr(chunk, "delta", None)
    content = getattr(delta, "content", None)
    return content if isinstance(content, str) else ""


def build_turn_handling() -> TurnHandlingOptions:
    """Tune endpointing and interruption for slower, sensitive conversations."""
    return {
        "endpointing": {
            "mode": "fixed",
            "min_delay": 0.45,
            "max_delay": 2.5,
        },
        "interruption": {
            "enabled": True,
            "mode": "adaptive",
            "min_duration": 0.35,
            "min_words": 1,
            "resume_false_interruption": True,
            "false_interruption_timeout": 1.5,
        },
    }


class MargaretAgent(Agent):
    """LiveKit agent that applies policy before every model call and persists turns."""

    def __init__(
        self,
        *,
        settings: Settings,
        session_id: str,
        conversation: PracticeConversation | None = None,
        api_client: PersistenceClient | None = None,
        llm_call: LlmCall | None = None,
        state_publisher: StatePublisher | None = None,
    ) -> None:
        super().__init__(instructions=build_system_prompt())
        self.settings = settings
        self.session_id = session_id
        self.conversation = conversation or PracticeConversation(settings, session_id)
        self._api = api_client
        self._llm_call = llm_call
        self._state_publisher = state_publisher
        self._request_end: EndRequester | None = None
        self._active_plan: StudentTurnPlan | None = None
        self._finalized = False

    def set_state_publisher(self, publisher: StatePublisher | None) -> None:
        self._state_publisher = publisher

    def set_request_end(self, requester: EndRequester | None) -> None:
        self._request_end = requester

    async def on_enter(self) -> None:
        await self._publish_state()

    async def on_exit(self) -> None:
        await self.finalize("session_closed")

    async def begin(self) -> str:
        """Persist the opening line and publish the initial practice state."""
        opening = self.conversation.start_opening()
        await self._persist_turn_record(opening)
        await self._publish_state()
        return OPENING_LINE

    async def on_user_turn_completed(self, turn_ctx: Any, new_message: Any) -> None:
        del turn_ctx
        text = (getattr(new_message, "text_content", None) or "").strip()
        if not text:
            return

        plan = self.conversation.process_student_turn(text)
        if plan.kind == "end":
            await self.finalize("student_requested")
            if self._request_end is not None:
                await self._request_end("student_requested")
            raise StopResponse()

        self._active_plan = plan
        if plan.client_turn_id is not None and plan.approach is not None:
            await self._persist_turn_record(
                RecordedTurn(
                    client_turn_id=plan.client_turn_id,
                    turn=self.conversation.transcript[-1],
                )
            )
        if plan.client_snapshot_id is not None:
            await self._persist_state_snapshot(plan.client_snapshot_id)
        await self._publish_state()

    async def llm_node(
        self,
        chat_ctx: Any,
        tools: Any,
        model_settings: Any,
    ) -> AsyncIterator[Any]:
        plan = self._active_plan
        if plan is not None and plan.coach_reply is not None:
            yield plan.coach_reply
            await self._record_agent_reply(Speaker.COACH, plan.coach_reply)
            return

        directive = (
            plan.directive
            if plan is not None and plan.directive is not None
            else build_turn_directive(self.conversation.state, self.conversation.state.approach)
        )
        augmented = inject_turn_directive(chat_ctx, directive)

        if self._llm_call is not None:
            stream: Any = self._llm_call(augmented, tools, model_settings)
        else:
            stream = Agent.default.llm_node(self, augmented, tools, model_settings)
        if inspect.isawaitable(stream):
            stream = await stream

        parts: list[str] = []
        async for chunk in stream:
            text = _chunk_text(chunk)
            if text:
                parts.append(text)
            yield chunk

        reply = "".join(parts).strip()
        if reply:
            await self._record_agent_reply(Speaker.MARGARET, reply)

    async def finalize(self, reason: str) -> bool:
        """Persist session completion once, tolerating an unavailable API."""
        if self._finalized:
            return False
        self._finalized = True
        if self._api is not None:
            try:
                await self._api.finish(self.session_id, reason=reason)
            except Exception as exc:
                logger.warning(
                    "could not finalize session through API",
                    extra={"session_id": self.session_id, "error": str(exc)},
                )
        return True

    async def _record_agent_reply(self, speaker: Speaker, text: str) -> None:
        record = self.conversation.record_agent_turn(speaker, text)
        if record is not None:
            await self._persist_turn_record(record)

    async def _persist_turn_record(self, record: RecordedTurn) -> None:
        if self._api is None:
            return
        try:
            await self._api.append_turn(
                self.session_id,
                client_turn_id=record.client_turn_id,
                speaker=record.turn.speaker,
                text=record.turn.text,
                approach=record.turn.approach,
            )
        except Exception as exc:
            logger.warning(
                "could not persist turn",
                extra={
                    "session_id": self.session_id,
                    "client_turn_id": record.client_turn_id,
                    "error": str(exc),
                },
            )

    async def _persist_state_snapshot(self, client_snapshot_id: str) -> None:
        if self._api is None:
            return
        try:
            await self._api.append_state(
                self.session_id,
                state=self.conversation.state,
                client_snapshot_id=client_snapshot_id,
            )
        except Exception as exc:
            logger.warning(
                "could not persist state snapshot",
                extra={
                    "session_id": self.session_id,
                    "client_snapshot_id": client_snapshot_id,
                    "error": str(exc),
                },
            )

    async def _publish_state(self) -> None:
        if self._state_publisher is None:
            return
        payload = build_state_message(self.conversation.state, self.session_id)
        result = self._state_publisher(json.dumps(payload, separators=(",", ":")))
        if inspect.isawaitable(result):
            await result


def prewarm(proc: JobProcess) -> None:
    """Load the local Silero VAD model once per worker process."""
    if "vad" not in proc.userdata:
        proc.userdata["vad"] = silero.VAD.load()


def register_agent(
    server: Any,
    settings: Settings,
    entrypoint_fn: Callable[[JobContext], Awaitable[None]],
) -> None:
    agent_name = validate_agent_name(settings.livekit_agent_name)
    server.rtc_session(agent_name=agent_name)(entrypoint_fn)


def build_server(
    settings: Settings,
    *,
    entrypoint_fn: Callable[[JobContext], Awaitable[None]] | None = None,
) -> AgentServer:
    server = AgentServer(
        ws_url=settings.livekit_url,
        api_key=settings.livekit_api_key,
        api_secret=settings.livekit_api_secret,
        setup_fnc=prewarm,
        log_level=settings.log_level,
    )
    register_agent(server, settings, entrypoint_fn or entrypoint)
    return server


async def entrypoint(ctx: JobContext) -> None:
    """Run one Margaret practice session inside a LiveKit job."""
    settings = load_worker_settings()
    session_id = extract_session_id(ctx.job.metadata)
    providers = build_providers(settings)
    vad = ctx.proc.userdata.get("vad")
    if vad is None:
        vad = silero.VAD.load()

    api_client = AgentApiClient(settings)
    await api_client.__aenter__()
    session: Any = AgentSession(
        stt=providers.stt,
        llm=providers.llm,
        tts=providers.tts,
        vad=vad,
        turn_handling=build_turn_handling(),
    )
    agent = MargaretAgent(
        settings=settings,
        session_id=session_id,
        api_client=api_client,
    )

    finalize_lock = asyncio.Lock()

    async def finalize(reason: str) -> None:
        async with finalize_lock:
            await agent.finalize(reason)

    async def request_end(reason: str) -> None:
        await finalize(reason)
        session.shutdown(drain=False)

    agent.set_request_end(request_end)
    closed = asyncio.Event()

    def _on_close(_event: Any) -> None:
        closed.set()

    session.on("close", _on_close)

    async def _shutdown_callback() -> None:
        await finalize("worker_shutdown")
        closed.set()

    ctx.add_shutdown_callback(_shutdown_callback)

    try:
        await ctx.connect()

        async def _publish(payload: str) -> None:
            await ctx.room.local_participant.publish_data(
                payload,
                reliable=True,
                topic=STATE_TOPIC,
            )

        agent.set_state_publisher(_publish)
        await session.start(
            agent=agent,
            room=ctx.room,
            room_options=RoomOptions(close_on_disconnect=True),
        )
        opening = await agent.begin()
        session.say(opening, allow_interruptions=True, add_to_chat_ctx=True)
        await closed.wait()
        await finalize("session_closed")
    finally:
        await session.aclose()
        await providers.aclose()
        await api_client.aclose()


def load_worker_settings() -> Settings:
    from margaret_core.config import load_settings

    return load_settings()
