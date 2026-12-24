from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from livekit.agents import llm
from livekit.agents.llm.tool_context import StopResponse
from margaret_agent import runtime
from margaret_agent.conversation import STATE_TOPIC
from margaret_agent.persistence import PersistenceError
from margaret_agent.runtime import (
    MargaretAgent,
    build_server,
    build_turn_handling,
    entrypoint,
    extract_session_id,
    inject_turn_directive,
    prewarm,
    register_agent,
)
from margaret_core.config import ConfigurationError, Settings
from margaret_core.models import Approach, ConversationState, Speaker
from margaret_core.persona import OPENING_LINE, build_system_prompt

SESSION_ID = "33333333-3333-4333-8333-333333333333"


class FakePersistence:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.turns: list[dict[str, Any]] = []
        self.snapshots: list[dict[str, Any]] = []
        self.finished: list[dict[str, Any]] = []
        self.turn_attempts = 0
        self.snapshot_attempts = 0
        self.finish_attempts = 0

    async def append_turn(
        self,
        session_id: Any,
        *,
        client_turn_id: str,
        speaker: Speaker,
        text: str,
        approach: Approach | None,
    ) -> dict[str, Any]:
        self.turn_attempts += 1
        if self.fail:
            raise PersistenceError("API unavailable")
        self.turns.append(
            {
                "session_id": str(session_id),
                "client_turn_id": client_turn_id,
                "speaker": speaker.value,
                "text": text,
                "approach": approach.value if approach is not None else None,
            }
        )
        return {"ok": True}

    async def append_state(
        self,
        session_id: Any,
        *,
        state: ConversationState,
        client_snapshot_id: str,
    ) -> dict[str, Any]:
        self.snapshot_attempts += 1
        if self.fail:
            raise PersistenceError("API unavailable")
        self.snapshots.append(
            {
                "session_id": str(session_id),
                "state": state.model_dump(mode="json"),
                "client_snapshot_id": client_snapshot_id,
            }
        )
        return {"ok": True}

    async def finish(self, session_id: Any, *, reason: str) -> dict[str, Any]:
        self.finish_attempts += 1
        if self.fail:
            raise PersistenceError("API unavailable")
        self.finished.append({"session_id": str(session_id), "reason": reason})
        return {"ok": True}


class Publisher:
    def __init__(self) -> None:
        self.payloads: list[dict[str, Any]] = []

    def __call__(self, payload: str) -> None:
        parsed = json.loads(payload)
        assert isinstance(parsed, dict)
        self.payloads.append(parsed)


def _user_message(text: str) -> Any:
    chat_ctx = llm.ChatContext()
    chat_ctx.add_message(role="user", content=text)
    return chat_ctx.items[-1]


def _conversation_context() -> llm.ChatContext:
    chat_ctx = llm.ChatContext()
    chat_ctx.add_message(role="system", content=build_system_prompt())
    chat_ctx.add_message(role="user", content="Hello Margaret.")
    return chat_ctx


async def test_agent_persists_turns_injects_directive_and_records_reply(
    settings: Settings,
) -> None:
    api = FakePersistence()
    publisher = Publisher()
    captured: list[tuple[Any, Any, Any]] = []

    async def fake_llm(chat_ctx: Any, tools: Any, model_settings: Any) -> Any:
        captured.append((chat_ctx, tools, model_settings))
        yield llm.ChatChunk(
            id="chunk-1",
            delta=llm.ChoiceDelta(role="assistant", content="Of course, Sam. "),
        )
        yield "Sit yourself down."

    agent = MargaretAgent(
        settings=settings,
        session_id=SESSION_ID,
        api_client=api,
        llm_call=fake_llm,
        state_publisher=publisher,
    )

    opening = await agent.begin()
    assert opening == OPENING_LINE
    assert api.turns == [
        {
            "session_id": SESSION_ID,
            "client_turn_id": f"{SESSION_ID}-opening",
            "speaker": "margaret",
            "text": OPENING_LINE,
            "approach": None,
        }
    ]
    assert len(publisher.payloads) == 1
    assert publisher.payloads[0]["student_turns"] == 0
    assert publisher.payloads[0]["mode"] == "in_character"

    student_text = (
        "Hello Margaret. My name is Sam. I'm a first-year nursing student. May I sit down?"
    )
    chat_ctx = llm.ChatContext()
    chat_ctx.add_message(role="system", content=build_system_prompt())
    chat_ctx.add_message(role="user", content=student_text)
    await agent.on_user_turn_completed(chat_ctx, chat_ctx.items[-1])

    assert [turn["speaker"] for turn in api.turns] == ["margaret", "student"]
    student_turn = api.turns[-1]
    assert student_turn["text"] == student_text
    assert student_turn["approach"] == "respectful"
    assert student_turn["client_turn_id"] == f"{SESSION_ID}-turn-1"
    assert len(api.snapshots) == 1
    snapshot = api.snapshots[0]
    assert snapshot["client_snapshot_id"] == f"{SESSION_ID}-snap-1"
    assert snapshot["state"]["student_turns"] == 1
    assert snapshot["state"]["mode"] == "in_character"
    assert snapshot["state"]["student_facts"]["name"] == "Sam"
    assert len(publisher.payloads) == 2
    live_state = publisher.payloads[-1]
    assert live_state["student_turns"] == 1
    assert live_state["approach"] == "respectful"
    assert "Name: Sam" in live_state["memory_chips"]

    tools_sentinel = object()
    model_settings_sentinel = object()
    chunks = [
        chunk
        async for chunk in agent.llm_node(
            chat_ctx,
            tools_sentinel,
            model_settings_sentinel,
        )
    ]
    assert len(chunks) == 2
    assert chunks[1] == "Sit yourself down."

    assert len(captured) == 1
    augmented, passed_tools, passed_settings = captured[0]
    assert passed_tools is tools_sentinel
    assert passed_settings is model_settings_sentinel
    assert augmented is not chat_ctx
    roles = [item.role for item in augmented.items]
    assert roles == ["system", "system", "user"]
    assert augmented.items[0].text_content == build_system_prompt()
    directive = augmented.items[1].text_content
    assert "Private practice note" in directive
    assert "Student's latest approach: respectful." in directive
    assert "Student's name: Sam." in directive
    assert "first-year nursing student" in directive
    assert [item.role for item in chat_ctx.items] == ["system", "user"]

    assert [turn["speaker"] for turn in api.turns] == ["margaret", "student", "margaret"]
    reply_turn = api.turns[-1]
    assert reply_turn["text"] == "Of course, Sam. Sit yourself down."
    assert reply_turn["client_turn_id"] == f"{SESSION_ID}-reply-1"
    assert reply_turn["approach"] is None
    assert agent.conversation.state.approach is Approach.RESPECTFUL
    assert agent.conversation.state.student_turns == 1
    assert [turn.speaker for turn in agent.conversation.transcript] == [
        Speaker.MARGARET,
        Speaker.STUDENT,
        Speaker.MARGARET,
    ]

    assert await agent.finalize("student_requested") is True
    assert await agent.finalize("worker_shutdown") is False
    assert api.finished == [{"session_id": SESSION_ID, "reason": "student_requested"}]
    assert api.finish_attempts == 1


async def test_distress_turn_short_circuits_the_llm_and_stays_out_of_character(
    settings: Settings,
) -> None:
    api = FakePersistence()
    publisher = Publisher()
    llm_called = False

    async def forbidden_llm(chat_ctx: Any, tools: Any, model_settings: Any) -> Any:
        nonlocal llm_called
        llm_called = True
        if False:
            yield chat_ctx

    agent = MargaretAgent(
        settings=settings,
        session_id=SESSION_ID,
        api_client=api,
        llm_call=forbidden_llm,
        state_publisher=publisher,
    )
    await agent.begin()
    await agent.on_user_turn_completed(None, _user_message("I'm so overwhelmed."))
    await agent.on_user_turn_completed(
        None,
        _user_message("I can't think straight and I'm a failure."),
    )

    assert agent.conversation.state.is_out_of_character is True
    assert agent.conversation.state.support_required is True
    assert api.snapshots[-1]["state"]["mode"] == "out_of_character"
    assert api.snapshots[-1]["state"]["support_triggered_turn"] == 2
    assert publisher.payloads[-1]["mode"] == "out_of_character"
    assert publisher.payloads[-1]["support_required"] is True

    chunks = [chunk async for chunk in agent.llm_node(_conversation_context(), None, None)]
    assert llm_called is False
    assert len(chunks) == 1
    coach_reply = chunks[0]
    assert isinstance(coach_reply, str)
    assert "not as Margaret" in coach_reply
    assert settings.trainer_name in coach_reply
    assert settings.trainer_contact in coach_reply
    assert api.turns[-1]["speaker"] == "coach"
    assert api.turns[-1]["text"] == coach_reply
    assert api.turns[-1]["approach"] is None

    await agent.on_user_turn_completed(
        None,
        _user_message("I'm sorry, I need to keep going."),
    )
    follow_up_chunks = [
        chunk async for chunk in agent.llm_node(_conversation_context(), None, None)
    ]
    assert llm_called is False
    assert len(follow_up_chunks) == 1
    follow_up_reply = follow_up_chunks[0]
    assert isinstance(follow_up_reply, str)
    assert follow_up_reply != coach_reply
    assert settings.trainer_name in follow_up_reply
    assert settings.trainer_contact in follow_up_reply
    assert api.turns[-1]["speaker"] == "coach"
    assert api.turns[-1]["text"] == follow_up_reply
    assert agent.conversation.state.is_out_of_character is True
    assert agent.conversation.state.support_required is True
    assert publisher.payloads[-1]["mode"] == "out_of_character"
    assert publisher.payloads[-1]["student_turns"] == 3


async def test_end_request_finalizes_without_persisting_a_student_turn(settings: Settings) -> None:
    api = FakePersistence()
    publisher = Publisher()
    agent = MargaretAgent(
        settings=settings,
        session_id=SESSION_ID,
        api_client=api,
        llm_call=None,
        state_publisher=publisher,
    )
    await agent.begin()
    requested_ends: list[str] = []

    async def request_end(reason: str) -> None:
        requested_ends.append(reason)

    agent.set_request_end(request_end)

    with pytest.raises(StopResponse):
        await agent.on_user_turn_completed(None, _user_message("Please end practice now."))

    assert requested_ends == ["student_requested"]
    assert api.finished == [{"session_id": SESSION_ID, "reason": "student_requested"}]
    assert [turn["speaker"] for turn in api.turns] == ["margaret"]
    assert api.snapshots == []
    assert agent.conversation.state.student_turns == 0
    assert len(agent.conversation.transcript) == 1

    await agent.on_exit()
    assert api.finish_attempts == 1


async def test_api_failure_does_not_crash_the_voice_loop(settings: Settings) -> None:
    api = FakePersistence(fail=True)
    publisher = Publisher()

    async def fake_llm(chat_ctx: Any, tools: Any, model_settings: Any) -> Any:
        yield "Of course, love."

    agent = MargaretAgent(
        settings=settings,
        session_id=SESSION_ID,
        api_client=api,
        llm_call=fake_llm,
        state_publisher=publisher,
    )

    assert await agent.begin() == OPENING_LINE
    await agent.on_user_turn_completed(
        None,
        _user_message("Take your time. I understand you're worried about falling."),
    )
    chunks = [chunk async for chunk in agent.llm_node(_conversation_context(), None, None)]
    assert chunks == ["Of course, love."]
    assert agent.conversation.transcript[-1].text == "Of course, love."
    assert agent.conversation.state.student_turns == 1
    assert publisher.payloads[-1]["student_turns"] == 1
    assert api.turn_attempts == 3
    assert api.snapshot_attempts == 1

    assert await agent.finalize("session_closed") is True
    assert await agent.finalize("student_requested") is False
    assert api.finish_attempts == 1


async def test_on_enter_publishes_initial_state(settings: Settings) -> None:
    publisher = Publisher()
    agent = MargaretAgent(
        settings=settings,
        session_id=SESSION_ID,
        state_publisher=publisher,
    )
    await agent.on_enter()
    assert len(publisher.payloads) == 1
    payload = publisher.payloads[0]
    assert payload["type"] == "margaret.state"
    assert payload["mode"] == "in_character"
    assert payload["student_turns"] == 0
    assert payload["memory_chips"] == []


def test_inject_turn_directive_preserves_original_context() -> None:
    chat_ctx = _conversation_context()
    original_items = list(chat_ctx.items)
    augmented = inject_turn_directive(chat_ctx, "hidden per-turn guidance")
    assert augmented is not chat_ctx
    assert chat_ctx.items == original_items
    assert [item.role for item in augmented.items] == ["system", "system", "user"]
    assert augmented.items[1].text_content == "hidden per-turn guidance"
    assert augmented.items[2].text_content == "Hello Margaret."


def test_extract_session_id_validates_dispatch_metadata() -> None:
    assert extract_session_id(json.dumps({"session_id": SESSION_ID})) == SESSION_ID
    for metadata in (
        None,
        "",
        "not json",
        "[]",
        "{}",
        json.dumps({"session_id": "not-a-uuid"}),
        json.dumps({"session_id": 123}),
    ):
        with pytest.raises(ValueError):
            extract_session_id(metadata)


def test_register_agent_uses_explicit_agent_name(settings: Settings) -> None:
    class FakeServer:
        def __init__(self) -> None:
            self.agent_name: str | None = None
            self.registered: Any = None

        def rtc_session(self, *, agent_name: str) -> Any:
            self.agent_name = agent_name

            def decorator(fn: Any) -> Any:
                self.registered = fn
                return fn

            return decorator

    async def dummy_entrypoint(ctx: Any) -> None:
        del ctx

    server = FakeServer()
    register_agent(server, settings, dummy_entrypoint)
    assert server.agent_name == "margaret"
    assert server.registered is dummy_entrypoint


@pytest.mark.parametrize("name", ["", "   ", "bad name", "agent!", "x" * 65])
def test_invalid_agent_name_is_rejected(settings: Settings, name: str) -> None:
    bad_settings = settings.model_copy(update={"livekit_agent_name": name})

    async def dummy_entrypoint(ctx: Any) -> None:
        del ctx

    with pytest.raises(ConfigurationError):
        register_agent(object(), bad_settings, dummy_entrypoint)


def test_turn_handling_tolerates_pauses_and_barge_in() -> None:
    options = build_turn_handling()
    endpointing = options["endpointing"]
    interruption = options["interruption"]
    assert endpointing["mode"] == "fixed"
    assert 0.35 <= endpointing["min_delay"] <= 0.6
    assert endpointing["max_delay"] >= 2.0
    assert interruption["enabled"] is True
    assert interruption["mode"] == "adaptive"
    assert interruption["resume_false_interruption"] is True
    assert interruption["min_words"] == 1


def test_prewarm_loads_vad_once_per_process(monkeypatch: pytest.MonkeyPatch) -> None:
    loaded: list[object] = []

    def fake_load() -> object:
        marker = object()
        loaded.append(marker)
        return marker

    monkeypatch.setattr(runtime.silero.VAD, "load", fake_load)

    class FakeProcess:
        def __init__(self) -> None:
            self.userdata: dict[str, Any] = {}

    proc = FakeProcess()
    prewarm(proc)  # type: ignore[arg-type]
    prewarm(proc)  # type: ignore[arg-type]
    assert loaded == [proc.userdata["vad"]]
    assert len(loaded) == 1

    existing = object()
    cached_proc = FakeProcess()
    cached_proc.userdata["vad"] = existing
    prewarm(cached_proc)  # type: ignore[arg-type]
    assert cached_proc.userdata["vad"] is existing
    assert len(loaded) == 1


def test_build_server_configures_worker_and_separate_entrypoint(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created: list[Any] = []

    class FakeAgentServer:
        def __init__(self, **kwargs: Any) -> None:
            self.kwargs = kwargs
            self.agent_name: str | None = None
            self.registered: Any = None
            created.append(self)

        def rtc_session(self, *, agent_name: str) -> Any:
            self.agent_name = agent_name

            def decorator(fn: Any) -> Any:
                self.registered = fn
                return fn

            return decorator

    monkeypatch.setattr(runtime, "AgentServer", FakeAgentServer)

    async def custom_entrypoint(ctx: Any) -> None:
        del ctx

    server = build_server(settings, entrypoint_fn=custom_entrypoint)
    assert len(created) == 1
    assert server.kwargs["ws_url"] == settings.livekit_url
    assert server.kwargs["api_key"] == settings.livekit_api_key
    assert server.kwargs["api_secret"] == settings.livekit_api_secret
    assert server.kwargs["setup_fnc"] is prewarm
    assert server.kwargs["log_level"] == settings.log_level
    assert server.agent_name == "margaret"
    assert server.registered is custom_entrypoint


async def test_entrypoint_wires_session_persists_opening_and_cleans_up(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    del settings
    configured_settings = Settings(
        _env_file=None,
        app_env="test",
        openrouter_api_key="test-openrouter-key",
        api_base_url="http://api.test:8000",
        internal_api_token="test-internal-token-0123456789abcdef",
        trainer_name="Dr Priya Shah",
        trainer_contact="practice.support@example.invalid",
    )
    vad_sentinel = object()
    provider_bundle = FakeProviders()
    api_instances: list[FakeEntryApi] = []
    session_instances: list[FakeSession] = []

    class LocalParticipant:
        def __init__(self) -> None:
            self.published: list[tuple[str, dict[str, Any]]] = []

        async def publish_data(
            self,
            payload: str,
            *,
            reliable: bool,
            topic: str,
        ) -> None:
            assert reliable is True
            self.published.append((topic, json.loads(payload)))

    class FakeRoom:
        def __init__(self) -> None:
            self.local_participant = LocalParticipant()

    room = FakeRoom()

    class FakeJob:
        metadata = json.dumps({"session_id": SESSION_ID})

    class FakeProcess:
        userdata = {"vad": vad_sentinel}

    class FakeContext:
        def __init__(self) -> None:
            self.job = FakeJob()
            self.proc = FakeProcess()
            self.room = room
            self.connected = False
            self.shutdown_callbacks: list[Any] = []

        async def connect(self) -> None:
            self.connected = True

        def add_shutdown_callback(self, callback: Any) -> None:
            self.shutdown_callbacks.append(callback)

    ctx = FakeContext()

    def fake_build_providers(settings_arg: Settings) -> FakeProviders:
        assert settings_arg is configured_settings
        return provider_bundle

    class FakeEntryApi:
        def __init__(self, settings_arg: Settings) -> None:
            assert settings_arg is configured_settings
            self.opened = False
            self.closed = False
            self.turns: list[dict[str, Any]] = []
            self.snapshots: list[dict[str, Any]] = []
            self.finished: list[dict[str, Any]] = []
            api_instances.append(self)

        async def __aenter__(self) -> FakeEntryApi:
            self.opened = True
            return self

        async def aclose(self) -> None:
            self.closed = True

        async def append_turn(
            self,
            session_id: Any,
            *,
            client_turn_id: str,
            speaker: Speaker,
            text: str,
            approach: Approach | None,
        ) -> dict[str, Any]:
            self.turns.append(
                {
                    "session_id": str(session_id),
                    "client_turn_id": client_turn_id,
                    "speaker": speaker.value,
                    "text": text,
                    "approach": approach,
                }
            )
            return {"ok": True}

        async def append_state(
            self,
            session_id: Any,
            *,
            state: ConversationState,
            client_snapshot_id: str,
        ) -> dict[str, Any]:
            self.snapshots.append(
                {
                    "session_id": str(session_id),
                    "state": state,
                    "client_snapshot_id": client_snapshot_id,
                }
            )
            return {"ok": True}

        async def finish(self, session_id: Any, *, reason: str) -> dict[str, Any]:
            self.finished.append({"session_id": str(session_id), "reason": reason})
            return {"ok": True}

    class FakeSession:
        def __init__(self, **kwargs: Any) -> None:
            self.kwargs = kwargs
            self.close_handler: Any = None
            self.started_agent: Any = None
            self.started_room: Any = None
            self.room_options: Any = None
            self.say_calls: list[dict[str, Any]] = []
            self.aclose_called = False
            self.shutdown_calls: list[bool] = []
            session_instances.append(self)

        def on(self, event: str, callback: Any) -> None:
            if event == "close":
                self.close_handler = callback

        async def start(
            self,
            *,
            agent: Any,
            room: Any,
            room_options: Any,
        ) -> None:
            self.started_agent = agent
            self.started_room = room
            self.room_options = room_options

        def say(
            self,
            text: str,
            *,
            allow_interruptions: bool,
            add_to_chat_ctx: bool,
        ) -> object:
            self.say_calls.append(
                {
                    "text": text,
                    "allow_interruptions": allow_interruptions,
                    "add_to_chat_ctx": add_to_chat_ctx,
                }
            )
            assert self.close_handler is not None
            asyncio.get_running_loop().call_soon(self.close_handler, None)
            return object()

        def shutdown(self, *, drain: bool = True) -> None:
            self.shutdown_calls.append(drain)

        async def aclose(self) -> None:
            self.aclose_called = True

    monkeypatch.setattr(runtime, "load_worker_settings", lambda: configured_settings)
    monkeypatch.setattr(runtime, "build_providers", fake_build_providers)
    monkeypatch.setattr(runtime, "AgentApiClient", FakeEntryApi)
    monkeypatch.setattr(runtime, "AgentSession", FakeSession)

    await entrypoint(ctx)  # type: ignore[arg-type]

    assert ctx.connected is True
    assert len(provider_bundle.closed_components) == 3
    assert len(session_instances) == 1
    assert len(api_instances) == 1
    session = session_instances[0]
    api = api_instances[0]

    assert session.kwargs["stt"] is provider_bundle.stt
    assert session.kwargs["llm"] is provider_bundle.llm
    assert session.kwargs["tts"] is provider_bundle.tts
    assert session.kwargs["vad"] is vad_sentinel
    assert session.kwargs["turn_handling"]["endpointing"]["min_delay"] == 0.45
    assert session.started_room is room
    assert session.room_options.close_on_disconnect is True
    assert isinstance(session.started_agent, MargaretAgent)

    assert api.opened is True
    assert api.closed is True
    assert api.turns == [
        {
            "session_id": SESSION_ID,
            "client_turn_id": f"{SESSION_ID}-opening",
            "speaker": "margaret",
            "text": OPENING_LINE,
            "approach": None,
        }
    ]
    assert api.snapshots == []
    assert api.finished == [{"session_id": SESSION_ID, "reason": "session_closed"}]

    assert session.say_calls == [
        {
            "text": OPENING_LINE,
            "allow_interruptions": True,
            "add_to_chat_ctx": True,
        }
    ]
    assert session.aclose_called is True
    assert len(room.local_participant.published) == 1
    topic, payload = room.local_participant.published[0]
    assert topic == STATE_TOPIC
    assert payload["type"] == "margaret.state"
    assert payload["student_turns"] == 0
    assert payload["mode"] == "in_character"
    assert len(ctx.shutdown_callbacks) == 1


class FakeProviders:
    def __init__(self) -> None:
        self.stt = object()
        self.llm = object()
        self.tts = object()
        self.closed_components: list[object] = []

    async def aclose(self) -> None:
        self.closed_components.extend([self.stt, self.llm, self.tts])
