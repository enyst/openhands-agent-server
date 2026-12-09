"""Read and write roles: a reader reaches every route that reads and nothing
that writes, and every write that passes is logged."""

import json
import time
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from openhands.agent_server import access
from openhands.agent_server.access import route_role
from openhands.agent_server.api import create_app
from openhands.agent_server.auth import CredentialKind, Principal, Role, authenticate
from openhands.agent_server.bash_service import BashEventService
from openhands.agent_server.config import Config
from openhands.agent_server.conversation_registry import ConversationRegistry
from openhands.agent_server.conversation_service import ConversationService
from openhands.agent_server.dependencies import (
    get_event_service,
    get_running_event_service,
    get_server_bash_event_service,
)
from openhands.agent_server.sockets import _event_service_for_socket
from openhands.sdk.errors import Conflict
from tests.agent_server.conftest import Issuer, bearer


def member_config(issuer: Issuer, **overrides) -> Config:
    """A server whose issuer may sign write and read member tokens."""
    return Config(
        session_api_keys=[],
        auth_public_keys=[issuer.public_key_config(scopes=["api", "api:read"])],
        **overrides,
    )


READER_ROUTES = Path(__file__).with_name("reader_routes.txt")
CID = "6f1c2d3e-4b5a-4c7d-8e9f-0a1b2c3d4e5f"


@pytest.fixture
def make_client(es384: Issuer):
    def _make(**overrides) -> TestClient:
        return TestClient(
            create_app(member_config(es384, **overrides)), raise_server_exceptions=False
        )

    return _make


@pytest.fixture
def reader(es384: Issuer) -> dict[str, str]:
    return bearer(es384.token(scope="api:read", sub="member:guest"))


@pytest.fixture
def writer(es384: Issuer) -> dict[str, str]:
    return bearer(es384.token(scope="api", sub="member:6080905"))


def _reader_routes() -> list[str]:
    app = create_app(Config(session_api_keys=["k"]))
    return sorted(
        f"{method} {route.path}"
        for route in app.routes
        if isinstance(route, APIRoute)
        for method in route.methods
        if route_role(method, route.path) is Role.READ
    )


def test_reader_routes_match_the_reviewed_list():
    """A new route a reader can call must be listed on purpose.

    If it only reads, add it to ``reader_routes.txt``. If it writes in any
    way, even as a GET, list it in ``access.WRITE_ROUTES`` instead.
    """
    expected = READER_ROUTES.read_text().split("\n")
    assert _reader_routes() == [line for line in expected if line]


def test_read_token_is_refused_where_the_caller_does_not_check_roles(es384):
    config = member_config(es384)
    token = es384.token(scope="api:read")

    assert authenticate(config, bearer_token=token) is None
    principal = authenticate(config, bearer_token=token, allow_read=True)
    assert principal is not None and principal.role is Role.READ


def test_token_with_both_scopes_writes(es384):
    token = es384.token(scope="api:read api")

    principal = authenticate(member_config(es384), bearer_token=token, allow_read=True)

    assert principal is not None and principal.role is Role.WRITE


def test_reader_reads(make_client, reader):
    client = make_client()

    assert client.get("/api/tools/", headers=reader).status_code == 200


def test_reader_may_post_a_query(make_client, reader):
    response = make_client().post(
        f"/api/conversations/{CID}/events/batch", headers=reader, json=[]
    )

    assert response.status_code not in (401, 403)


def test_default_issuer_key_admits_no_readers(es384):
    legacy = Config(session_api_keys=[], auth_public_keys=[es384.public_key_config()])
    token = es384.token(scope="api:read")

    assert authenticate(legacy, bearer_token=token, allow_read=True) is None


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/api/conversations"),
        ("PATCH", "/api/settings"),
        ("DELETE", "/api/settings/secrets/GITHUB_TOKEN"),
        ("POST", f"/api/conversations/{CID}/events"),
        ("POST", f"/api/conversations/{CID}/suggested-replies"),
        ("GET", "/api/settings/secrets/GITHUB_TOKEN"),
        ("GET", "/api/file/download?path=/proc/self/environ"),
        ("GET", f"/api/conversations/{CID}/file/archive?path=/"),
        ("GET", "/api/git/repositories/search?query=x"),
        ("GET", "/api/marketplaces/catalog"),
        ("GET", "/api/llm/subscription/openai/status"),
        ("POST", "/app-backends/notes/session"),
        ("GET", "/api/mcp/oauth/status/job-1"),
        # Caller-chosen project dirs, org repos and marketplaces.
        ("POST", "/api/skills"),
        ("POST", "/api/plugins"),
        ("POST", "/api/sub-agents"),
        ("POST", "/api/hooks"),
    ],
)
def test_reader_cannot_write(make_client, reader, method, path):
    response = make_client().request(method, path, headers=reader)

    assert response.status_code == 403, response.text


def test_reader_cannot_ask_for_secrets(make_client, reader):
    headers = {**reader, "X-Expose-Secrets": "plaintext"}

    assert make_client().get("/api/settings", headers=headers).status_code == 403


def test_openai_routes_stay_write_only(make_client, reader):
    assert make_client().get("/v1/models", headers=reader).status_code == 401


def test_write_is_logged_without_its_body(make_client, writer, tmp_path):
    log = tmp_path / "logs" / "writes.jsonl"
    client = make_client(write_log_path=log)

    client.request(
        "DELETE", "/api/settings/secrets/GITHUB_TOKEN", headers=writer, json={"x": 1}
    )
    client.get("/api/tools/", headers=writer)

    lines = log.read_text().splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["credential"] == "jwt"
    assert entry["subject"] == "member:6080905"
    assert entry["method"] == "DELETE"
    assert entry["route"] == "/api/settings/secrets/{name}"
    assert entry["params"] == {"name": "GITHUB_TOKEN"}
    assert '"x"' not in lines[0]


def test_write_that_cannot_be_logged_is_refused(make_client, reader, writer, tmp_path):
    # A directory cannot be opened for appending.
    client = make_client(write_log_path=tmp_path)

    refused = client.request(
        "DELETE", "/api/settings/secrets/GITHUB_TOKEN", headers=writer
    )

    assert refused.status_code == 503
    assert client.get("/api/tools/", headers=reader).status_code == 200


def _bash_client(es384: Issuer, **overrides) -> tuple[TestClient, MagicMock]:
    app = create_app(member_config(es384, **overrides))
    bash_service = MagicMock(spec=BashEventService)
    bash_service.subscribe_to_events = AsyncMock(return_value=uuid4())
    bash_service.unsubscribe_from_events = AsyncMock(return_value=True)
    bash_service.start_bash_command = AsyncMock()
    app.dependency_overrides[get_server_bash_event_service] = lambda: bash_service
    return TestClient(app), bash_service


def test_reader_socket_receives_but_cannot_send(es384, reader):
    client, bash_service = _bash_client(es384)

    with client.websocket_connect("/sockets/bash-events", headers=reader) as ws:
        ws.send_json({"command": "id"})
        error = ws.receive_json()

    assert error["code"] == "Forbidden"
    bash_service.start_bash_command.assert_not_awaited()


def test_writer_socket_frame_is_logged(es384, writer, tmp_path):
    log = tmp_path / "writes.jsonl"
    client, bash_service = _bash_client(es384, write_log_path=log)

    with client.websocket_connect("/sockets/bash-events", headers=writer) as ws:
        ws.send_json({"command": "id"})
        # Answered with an error only after the command frame was handled.
        ws.send_text("not json")
        ws.receive_json()

    entry = json.loads(log.read_text())
    assert entry["method"] == "WS"
    assert entry["route"] == "/sockets/bash-events"
    assert entry["subject"] == "member:6080905"


def test_docker_runtime_routes_need_write(es384, reader):
    """Docker runtimes are not classified for readers: every route into one
    needs write access, even a GET."""
    app = create_app(
        member_config(es384, secret_key="x" * 32, conversation_runtime="docker")
    )
    client = TestClient(app, raise_server_exceptions=False)

    response = client.get(f"/api/conversations/{CID}/vscode/status", headers=reader)

    assert response.status_code == 403, response.text


def test_short_write_still_logs_whole_line(make_client, writer, tmp_path, monkeypatch):
    real_write = access.os.write
    monkeypatch.setattr(access.os, "write", lambda fd, data: real_write(fd, data[:7]))
    log = tmp_path / "writes.jsonl"

    make_client(write_log_path=log).request(
        "DELETE", "/api/settings/secrets/GITHUB_TOKEN", headers=writer
    )

    assert json.loads(log.read_text())["params"] == {"name": "GITHUB_TOKEN"}


def test_reader_gets_diffs_only_inside_the_serving_root(
    make_client, reader, writer, tmp_path
):
    root = tmp_path / "root"
    (root / "repo").mkdir(parents=True)
    (root / "repo" / "a.txt").write_text("a")
    outside = tmp_path / "outside" / ".env"
    outside.parent.mkdir()
    outside.write_text("TOKEN=x")
    client = make_client(workspace_root=root, workspace_path=root / "repo")

    inside = client.get(
        "/api/git/diff", params={"path": str(root / "repo" / "a.txt")}, headers=reader
    )
    refused = client.get(
        "/api/git/diff",
        params={"path": str(outside)},
        headers=reader,
    )
    by_writer = client.get(
        "/api/git/diff", params={"path": str(outside)}, headers=writer
    )

    assert inside.status_code == 200, inside.text
    assert refused.status_code == 403, refused.text
    assert by_writer.status_code == 200, by_writer.text


def test_token_socket_closes_when_the_token_expires(es384):
    client, _ = _bash_client(es384)
    token = es384.token(scope="api:read", exp=int(time.time()) + 2)

    with client.websocket_connect("/sockets/bash-events", headers=bearer(token)) as ws:
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()

    assert closed.value.code == 4001


READER = Principal(CredentialKind.JWT, "member:guest", role=Role.READ)
WRITER = Principal(CredentialKind.JWT, "member:6080905")


def _idle_conversation_service(*, known: bool = True) -> MagicMock:
    """A conversation that is saved but not running (or not saved at all)."""
    service = MagicMock(spec=ConversationService)
    service.get_live_event_service.return_value = None
    history = MagicMock(name="saved history") if known else None
    service.get_conversation = AsyncMock(
        return_value=MagicMock(name="conversation info") if known else None
    )
    service.get_readable_event_service = AsyncMock(return_value=history)
    service.get_event_service = AsyncMock(name="loads the conversation")
    return service


async def test_reader_reads_idle_history_without_waking_it():
    service = _idle_conversation_service()
    registry = MagicMock(spec=ConversationRegistry)
    registry.serves_persisted_event_reads.return_value = False

    found = await get_event_service(uuid4(), service, registry, READER)

    assert found is service.get_readable_event_service.return_value
    service.get_event_service.assert_not_called()


async def test_writer_event_reads_still_load_the_conversation():
    service = _idle_conversation_service()
    registry = MagicMock(spec=ConversationRegistry)
    registry.serves_persisted_event_reads.return_value = False

    found = await get_event_service(uuid4(), service, registry, WRITER)

    assert found is service.get_event_service.return_value
    service.get_readable_event_service.assert_not_called()


async def test_reader_runtime_read_on_idle_conversation_is_a_conflict():
    service = _idle_conversation_service()

    with pytest.raises(Conflict, match="not running"):
        await get_running_event_service(uuid4(), service, READER)
    service.get_event_service.assert_not_called()


async def test_reader_runtime_read_on_unknown_conversation_is_not_found():
    service = _idle_conversation_service(known=False)

    assert await get_running_event_service(uuid4(), service, READER) is None
    service.get_event_service.assert_not_called()


async def test_reader_runtime_read_on_live_conversation_is_served():
    service = _idle_conversation_service()
    live = MagicMock(name="live service")
    service.get_live_event_service.return_value = live

    found = await get_running_event_service(uuid4(), service, READER)

    assert found is live
    service.get_event_service.assert_not_called()


@pytest.mark.parametrize(
    ("known", "code", "reason"),
    [(True, 1013, "conversation_not_running"), (False, 4004, "Conversation not found")],
)
async def test_reader_socket_on_idle_conversation_closes_without_waking(
    known, code, reason
):
    service = _idle_conversation_service(known=known)
    websocket = MagicMock()
    websocket.close = AsyncMock()

    found = await _event_service_for_socket(websocket, service, uuid4(), READER)

    assert found is None
    websocket.close.assert_awaited_once_with(code=code, reason=reason)
    service.get_event_service.assert_not_called()


async def test_reader_socket_uses_the_live_service_it_found():
    """No second lookup that an eviction in between could turn into a load."""
    service = _idle_conversation_service()
    live = MagicMock(name="live service")
    service.get_live_event_service.return_value = live
    websocket = MagicMock()
    websocket.close = AsyncMock()

    assert await _event_service_for_socket(websocket, service, uuid4(), READER) is live
    service.get_event_service.assert_not_called()
    websocket.close.assert_not_called()


async def test_writer_socket_loads_an_idle_conversation():
    service = _idle_conversation_service()
    websocket = MagicMock()
    websocket.close = AsyncMock()

    found = await _event_service_for_socket(websocket, service, uuid4(), WRITER)

    assert found is service.get_event_service.return_value
    websocket.close.assert_not_called()
