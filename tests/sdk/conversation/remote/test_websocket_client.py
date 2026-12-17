"""Tests for WebSocketCallbackClient."""

import asyncio
import json
import time
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import websockets
import websockets.frames

from openhands.sdk.conversation.impl.remote_conversation import WebSocketCallbackClient
from openhands.sdk.event.conversation_state import FULL_STATE_KEY
from openhands.sdk.event.llm_convertible import MessageEvent
from openhands.sdk.llm import Message, TextContent


@pytest.fixture
def mock_event():
    """Create a test event."""
    return MessageEvent(
        id="test-event-id",
        timestamp=datetime.now().isoformat(),
        source="agent",
        llm_message=Message(
            role="assistant", content=[TextContent(text="Test message")]
        ),
    )


def test_websocket_client_lifecycle():
    """Test WebSocket client start/stop lifecycle with idempotency."""
    callback_events = []

    def test_callback(event):
        callback_events.append(event)

    client = WebSocketCallbackClient(
        host="http://localhost:8000",
        conversation_id="test-conv-id",
        callback=test_callback,
    )

    assert isinstance(client, WebSocketCallbackClient)

    with patch.object(client, "_run"):
        # Start the client
        client.start()
        assert client._thread is not None
        assert client._thread.daemon is True

        # Starting again should be idempotent
        original_thread = client._thread
        client.start()
        assert client._thread is original_thread

        # Stop the client
        client.stop()
        assert client._stop.is_set()
        assert client._thread is None


def test_websocket_client_error_resilience(mock_event):
    """Test that callback exceptions are logged but don't crash the client."""

    def failing_callback(event):
        raise ValueError("Test error")

    client = WebSocketCallbackClient(
        host="http://localhost:8000",
        conversation_id="test-conv-id",
        callback=failing_callback,
    )

    with patch(
        "openhands.sdk.conversation.impl.remote_conversation.logger"
    ) as mock_logger:
        try:
            client.callback(mock_event)
        except Exception:
            mock_logger.exception("ws_event_processing_error", stack_info=True)

        mock_logger.exception.assert_called_with(
            "ws_event_processing_error", stack_info=True
        )


def test_websocket_client_stop_timeout():
    """Test WebSocket client handles thread join timeout gracefully."""

    def noop_callback(event):
        pass

    client = WebSocketCallbackClient(
        host="http://localhost:8000",
        conversation_id="test-conv-id",
        callback=noop_callback,
    )

    # Mock thread that simulates delay
    mock_thread = MagicMock()
    mock_thread.join.side_effect = lambda timeout: time.sleep(0.1)
    client._thread = mock_thread

    start_time = time.time()
    client.stop()
    end_time = time.time()

    mock_thread.join.assert_called_with(timeout=5)
    assert end_time - start_time < 1.0
    assert client._thread is None


def test_websocket_client_callback_invocation(mock_event):
    """Test callback is invoked with events."""
    callback_events = []

    def test_callback(event):
        callback_events.append(event)

    client = WebSocketCallbackClient(
        host="http://localhost:8000",
        conversation_id="test-conv-id",
        callback=test_callback,
    )

    client.callback(mock_event)

    assert len(callback_events) == 1
    assert callback_events[0].id == mock_event.id


@pytest.mark.parametrize(
    ("api_key", "expected_messages", "expected_headers", "provider"),
    [
        pytest.param(
            "sk-oh-" + "a" * 64,
            [
                json.dumps(
                    {
                        "type": "auth",
                        "session_api_key": "sk-oh-" + "a" * 64,
                    }
                )
            ],
            None,
            None,
            id="with-api-key",
        ),
        pytest.param(
            "ohk_" + "b" * 43,
            [],
            {"Authorization": "Bearer ohk_" + "b" * 43},
            None,
            id="with-agent-key",
        ),
        pytest.param(None, [], None, None, id="without-api-key"),
        pytest.param(
            None,
            [],
            {"Authorization": "Bearer fixture-one"},
            lambda: "fixture-one",
            id="refreshable-upgrade",
        ),
    ],
)
def test_websocket_client_authenticates_outside_url(
    api_key, expected_messages, expected_headers, provider
):
    captured_urls = []
    captured_headers = []
    sent_messages = []

    class _MockWebSocket:
        async def send(self, message):
            sent_messages.append(message)

        def __aiter__(self):
            return self

        async def __anext__(self):
            client._stop.set()
            raise StopAsyncIteration

    class _MockAsyncContextManager:
        def __init__(self, url):
            self.url = url

        async def __aenter__(self):
            captured_urls.append(self.url)
            return _MockWebSocket()

        async def __aexit__(self, exc_type, exc, tb):
            return False

    class _MockConnect:
        def __call__(self, url, *args, **kwargs):
            captured_headers.append(kwargs.get("additional_headers"))
            return _MockAsyncContextManager(url)

    client = WebSocketCallbackClient(
        host="http://localhost:8000",
        conversation_id="test-conv-id",
        callback=lambda event: None,
        api_key=api_key,
        bearer_provider=provider,
    )

    target = "_ScopedSocketConnect" if provider else "websockets.connect"
    with patch(
        f"openhands.sdk.conversation.impl.remote_conversation.{target}", _MockConnect()
    ):
        asyncio.run(client._client_loop())

    assert len(captured_urls) == 1
    assert captured_urls[0] == ("ws://localhost:8000/sockets/events/test-conv-id")
    assert sent_messages == expected_messages
    # An agent key goes only on the upgrade, never in a frame.
    assert captured_headers == [expected_headers]


def _state_update_payload(event_id: str) -> str:
    return json.dumps(
        {
            "kind": "ConversationStateUpdateEvent",
            "id": event_id,
            "timestamp": "2024-01-01T00:00:00Z",
            "source": "environment",
            "key": FULL_STATE_KEY,
            "value": {"execution_status": "running"},
        }
    )


def _connection_closed(code: int) -> websockets.exceptions.ConnectionClosed:
    return websockets.exceptions.ConnectionClosed(
        rcvd=websockets.frames.Close(code, "test"),
        sent=websockets.frames.Close(code, "test"),
        rcvd_then_sent=False,
    )


class _MockWebSocket:
    def __init__(self, messages, close_code: int, sent_messages=None):
        self._messages = list(messages)
        self._close_code = close_code
        self._sent_messages = sent_messages if sent_messages is not None else []

    async def send(self, message):
        self._sent_messages.append(message)

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._messages:
            return self._messages.pop(0)
        raise _connection_closed(self._close_code)


class _MockWebSocketContext:
    def __init__(self, ws: _MockWebSocket):
        self._ws = ws

    async def __aenter__(self):
        return self._ws

    async def __aexit__(self, exc_type, exc, tb):
        return False


def test_websocket_client_retries_after_retryable_connection_closed():
    """Test that transient WebSocket closures reconnect instead of exiting."""
    connect_calls = 0
    callback_events = []
    sent_per_connection = []
    retry_delays = []

    def callback(event):
        callback_events.append(event)
        if event.id == "state-2":
            client._stop.set()

    class _MockConnect:
        def __call__(self, url, *args, **kwargs):
            nonlocal connect_calls
            connect_calls += 1
            sent_messages = []
            sent_per_connection.append(sent_messages)
            return _MockWebSocketContext(
                _MockWebSocket(
                    [_state_update_payload(f"state-{connect_calls}")],
                    close_code=1000,
                    sent_messages=sent_messages,
                )
            )

    client = WebSocketCallbackClient(
        host="http://localhost:8000",
        conversation_id="test-conv-id",
        callback=callback,
        api_key="sk-oh-" + "b" * 64,
    )

    async def no_sleep(delay):
        retry_delays.append(delay)
        return None

    client._sleep_before_retry = no_sleep

    with patch(
        "openhands.sdk.conversation.impl.remote_conversation.websockets.connect",
        _MockConnect(),
    ):
        asyncio.run(client._client_loop())

    assert connect_calls == 2
    assert [event.id for event in callback_events] == ["state-1", "state-2"]
    expected_auth = json.dumps(
        {
            "type": "auth",
            "session_api_key": client.api_key,
        }
    )
    assert sent_per_connection == [[expected_auth], [expected_auth]]
    assert retry_delays == [1.0, 1.0]


@pytest.mark.parametrize("close_code", [4001, 4004, 4010])
def test_websocket_client_stops_after_fatal_connection_closed(close_code):
    """Test that fatal WebSocket close codes are not retried."""
    connect_calls = 0

    class _MockAsyncContextManager:
        async def __aenter__(self):
            raise _connection_closed(close_code)

        async def __aexit__(self, exc_type, exc, tb):
            return False

    class _MockConnect:
        def __call__(self, url, *args, **kwargs):
            nonlocal connect_calls
            connect_calls += 1
            return _MockAsyncContextManager()

    client = WebSocketCallbackClient(
        host="http://localhost:8000",
        conversation_id="test-conv-id",
        callback=lambda event: None,
    )

    client._sleep_before_retry = AsyncMock(
        side_effect=AssertionError("unexpected retry")
    )
    with patch(
        "openhands.sdk.conversation.impl.remote_conversation.websockets.connect",
        _MockConnect(),
    ):
        asyncio.run(client._client_loop())

    assert connect_calls == 1
    assert client._stop.is_set()


def test_websocket_client_calls_on_reconnect_after_subscription_restored():
    """Test reconnect callback runs after the replacement subscription is ready."""
    connect_calls = 0
    headers = []
    fixtures = iter(["fixture-one", "fixture-two"])
    reconnect = MagicMock()
    callback_events = []

    def callback(event):
        callback_events.append(event)
        if event.id == "state-2":
            client._stop.set()

    class _MockConnect:
        def __call__(self, url, *args, **kwargs):
            nonlocal connect_calls
            connect_calls += 1
            headers.append(kwargs.get("additional_headers"))
            return _MockWebSocketContext(
                _MockWebSocket(
                    [_state_update_payload(f"state-{connect_calls}")],
                    close_code=1000,
                )
            )

    client = WebSocketCallbackClient(
        host="http://localhost:8000",
        conversation_id="test-conv-id",
        callback=callback,
        on_reconnect=reconnect,
        bearer_provider=fixtures.__next__,
    )

    async def no_sleep(delay):
        return None

    client._sleep_before_retry = no_sleep

    with patch(
        "openhands.sdk.conversation.impl.remote_conversation._ScopedSocketConnect",
        _MockConnect(),
    ):
        asyncio.run(client._client_loop())

    assert headers == [
        {"Authorization": "Bearer fixture-one"},
        {"Authorization": "Bearer fixture-two"},
    ]
    assert connect_calls == 2
    assert [event.id for event in callback_events] == ["state-1", "state-2"]
    reconnect.assert_called_once_with()


@pytest.mark.asyncio
async def test_provider_reconnects_on_the_same_workspace_socket():
    from websockets.asyncio.server import serve

    received = []
    credentials = iter(["fixture-one", "fixture-two"])

    async def handler(socket):
        received.append((socket.request.path, socket.request.headers["Authorization"]))
        await socket.send(_state_update_payload(f"state-{len(received)}"))

    def callback(event):
        if event.id == "state-2":
            client._stop.set()

    async with serve(handler, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        client = WebSocketCallbackClient(
            host=f"http://127.0.0.1:{port}/workspace",
            conversation_id="fixture",
            callback=callback,
            bearer_provider=credentials.__next__,
        )
        await asyncio.wait_for(client._client_loop(), timeout=5)

    path = "/workspace/sockets/events/fixture"
    assert received == [(path, "Bearer fixture-one"), (path, "Bearer fixture-two")]
