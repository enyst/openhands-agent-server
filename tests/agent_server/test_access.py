"""Read and write roles: a reader reaches every route that reads and nothing
that writes, and every write that passes is logged."""

import json
import re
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
from openhands.agent_server.auth import Role, authenticate
from openhands.agent_server.bash_service import BashEventService
from openhands.agent_server.config import Config
from openhands.agent_server.conversation_service import ConversationService
from openhands.agent_server.dependencies import get_server_bash_event_service
from openhands.agent_server.event_service import EventService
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
    return bearer(es384.token(scope="api", sub="member:6080905", name="Engel"))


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


def test_default_issuer_key_admits_readers(es384):
    default = Config(session_api_keys=[], auth_public_keys=[es384.public_key_config()])
    token = es384.token(scope="api:read")

    assert authenticate(default, bearer_token=token, allow_read=True) is not None


def test_issuer_key_listing_only_api_admits_no_readers(es384):
    writers_only = Config(
        session_api_keys=[],
        auth_public_keys=[es384.public_key_config(scopes=["api"])],
    )
    token = es384.token(scope="api:read")

    assert authenticate(writers_only, bearer_token=token, allow_read=True) is None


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


def test_write_is_logged_without_its_body(make_client, writer):
    log = access.auth_log_path()
    client = make_client()

    client.request(
        "DELETE", "/api/settings/secrets/GITHUB_TOKEN", headers=writer, json={"x": 1}
    )
    client.get("/api/tools/", headers=writer)

    lines = log.read_text().splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["credential"] == "jwt"
    assert entry["subject"] == "member:6080905"
    assert entry["name"] == "Engel"
    assert entry["method"] == "DELETE"
    assert entry["route"] == "/api/settings/secrets/{name}"
    assert entry["params"] == {"name": "GITHUB_TOKEN"}
    assert '"x"' not in lines[0]


def test_write_that_cannot_be_logged_is_refused(make_client, reader, writer):
    # A directory cannot be opened for appending.
    access.auth_log_path().mkdir(parents=True)
    client = make_client()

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


def test_writer_socket_frame_is_logged(es384, writer):
    log = access.auth_log_path()
    client, bash_service = _bash_client(es384)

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


def test_short_write_still_logs_whole_line(make_client, writer, monkeypatch):
    real_write = access.os.write
    monkeypatch.setattr(access.os, "write", lambda fd, data: real_write(fd, data[:7]))
    log = access.auth_log_path()

    make_client().request(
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


@pytest.mark.parametrize(
    "route",
    ["/api/git/changes", "/api/git/commits", f"/api/git/commits/{'a' * 40}/changes"],
)
def test_reader_gets_git_metadata_only_inside_the_serving_root(
    make_client, reader, writer, tmp_path, route
):
    root = tmp_path / "root"
    (root / "repo").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    client = make_client(workspace_root=root, workspace_path=root / "repo")

    inside = client.get(route, params={"path": str(root / "repo")}, headers=reader)
    refused = client.get(route, params={"path": str(outside)}, headers=reader)
    by_writer = client.get(route, params={"path": str(outside)}, headers=writer)

    assert inside.status_code != 403, inside.text
    assert refused.status_code == 403, refused.text
    assert by_writer.status_code != 403, by_writer.text


def test_reader_lists_folders_only_inside_the_serving_root(
    make_client, reader, writer, tmp_path
):
    root = tmp_path / "root"
    (root / "repo").mkdir(parents=True)
    (tmp_path / "outside" / "secret-name").mkdir(parents=True)
    client = make_client(workspace_root=root, workspace_path=root / "repo")
    route = "/api/file/search_subdirs"

    inside = client.get(route, params={"path": str(root)}, headers=reader)
    refused = client.get(route, params={"path": str(tmp_path)}, headers=reader)
    by_writer = client.get(route, params={"path": str(tmp_path)}, headers=writer)

    assert [e["name"] for e in inside.json()["items"]] == ["repo"]
    assert refused.status_code == 403, refused.text
    assert by_writer.status_code == 200, by_writer.text


def test_reader_does_not_see_protected_folders_in_a_listing(
    make_client, reader, writer, tmp_path
):
    root = tmp_path / "root"
    for name in ("repo", "conversations", "bash_events"):
        (root / name).mkdir(parents=True)
    client = make_client(
        workspace_root=root,
        workspace_path=root / "repo",
        conversations_path=root / "conversations",
        bash_events_dir=root / "bash_events",
    )
    route = "/api/file/search_subdirs"

    as_reader = client.get(route, params={"path": str(root)}, headers=reader)
    as_writer = client.get(route, params={"path": str(root)}, headers=writer)

    assert [e["name"] for e in as_reader.json()["items"]] == ["repo"]
    assert [e["name"] for e in as_writer.json()["items"]] == [
        "bash_events",
        "conversations",
        "repo",
    ]


def test_reader_listing_agent_profiles_changes_nothing(make_client, reader, writer):
    client = make_client()

    as_reader = client.get("/api/agent-profiles", headers=reader).json()
    as_reader_again = client.get("/api/agent-profiles", headers=reader).json()
    as_writer = client.get("/api/agent-profiles", headers=writer).json()

    assert (
        as_reader
        == as_reader_again
        == {
            "profiles": [],
            "active_agent_profile_id": None,
        }
    )
    assert [p["name"] for p in as_writer["profiles"]] == ["default"]
    assert as_writer["active_agent_profile_id"] is not None


def test_token_socket_closes_when_the_token_expires(es384):
    client, _ = _bash_client(es384)
    token = es384.token(scope="api:read", exp=int(time.time()) + 2)

    with client.websocket_connect("/sockets/bash-events", headers=bearer(token)) as ws:
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()

    assert closed.value.code == 4001


@pytest.fixture
async def conversations(tmp_path):
    async with ConversationService(conversations_dir=tmp_path) as service:
        yield service


async def test_reader_lookup_of_an_idle_conversation_is_a_conflict(conversations):
    cid = uuid4()
    conversations._conversation_records[cid] = MagicMock()  # saved, not running

    with pytest.raises(Conflict, match="not running"):
        await conversations.get_event_service(cid, wake=False)
    assert cid not in conversations._event_services


async def test_reader_lookup_of_an_unknown_conversation_finds_nothing(conversations):
    assert await conversations.get_event_service(uuid4(), wake=False) is None


async def test_reader_lookup_of_a_running_conversation_serves_it(conversations):
    cid = uuid4()
    running = AsyncMock(spec=EventService)
    running.is_open = MagicMock(return_value=True)
    conversations._event_services[cid] = running

    assert await conversations.get_event_service(cid, wake=False) is running


def _concrete(path: str) -> str:
    """``path`` with every ``{param}`` filled in."""
    return re.sub(r"\{[^}]+\}", "x", path)


@pytest.mark.parametrize(
    ("method", "path"),
    sorted(
        (method, path)
        for method, path in access.WRITE_ROUTES
        # Docker runtimes and app backends are refused before the role check.
        if path.startswith("/api/") and not path.startswith(access._RUNTIME)
    ),
)
def test_listed_write_routes_refuse_a_reader(make_client, reader, method, path):
    """Each listed exception matches the route that really serves it. FastAPI
    0.137+ hands the check routes without their ``/api`` prefix, so this fails
    there (hence the pin below 0.137)."""
    response = make_client().request(method, _concrete(path), headers=reader)

    assert response.status_code == 403, response.text
    assert response.json()["detail"] == "This needs write access"


@pytest.mark.parametrize(("method", "path"), sorted(access.READ_ROUTES))
def test_listed_read_routes_admit_a_reader(make_client, reader, method, path):
    response = make_client().request(method, _concrete(path), headers=reader)

    assert "This needs write access" not in response.text
