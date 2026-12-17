"""Read and write roles: a reader reaches every route that reads and nothing
that writes, and every write that passes is logged."""

import functools
import json
import re
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from openhands.agent_server import access
from openhands.agent_server.access import endpoint_role, reads
from openhands.agent_server.api import create_app
from openhands.agent_server.auth import Role, authenticate
from openhands.agent_server.bash_service import BashEventService
from openhands.agent_server.config import Config
from openhands.agent_server.conversation_service import ConversationService
from openhands.agent_server.dependencies import (
    check_api_credential,
    check_workspace_session,
    get_server_bash_event_service,
)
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
UNCHECKED_ROUTES = Path(__file__).with_name("unchecked_routes.txt")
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


_ROLE_CHECKS = {check_api_credential, check_workspace_session}


def _calls(dependant) -> set:
    """Every dependency ``dependant`` runs, however deeply nested."""
    return {call for sub in dependant.dependencies for call in {sub.call, *_calls(sub)}}


def _routes(**overrides) -> list[tuple[str, APIRoute]]:
    """``(method, route)`` for every HTTP route of a server."""
    app = create_app(Config(session_api_keys=["k"], **overrides))
    routes = [
        (method, route)
        for route in app.routes
        if isinstance(route, APIRoute)
        for method in sorted(route.methods)
    ]
    # FastAPI 0.137+ keeps included routers nested, so app.routes no longer
    # lists their routes and these checks would pass on nothing.
    assert ("GET", "/api/settings/secrets/{name}") in {
        (method, route.path) for method, route in routes
    }
    return routes


def _role_checked(route: APIRoute) -> bool:
    return bool(_ROLE_CHECKS & _calls(route.dependant))


def _lines(path: Path) -> list[str]:
    return [line for line in path.read_text().split("\n") if line]


def test_reader_routes_match_the_reviewed_list():
    """A new route a reader can call must be listed on purpose.

    An endpoint needs write access unless it is marked ``@reads``. If you mark
    one, add its routes to ``reader_routes.txt``.
    """
    assert sorted(
        f"{method} {route.path}"
        for method, route in _routes()
        if _role_checked(route) and endpoint_role(route.endpoint) is Role.READ
    ) == _lines(READER_ROUTES)


def test_routes_outside_the_role_check_match_the_reviewed_list():
    """A route that skips the role check is public or has its own auth, so
    ``@reads`` means nothing there. A new one must be listed on purpose."""
    assert sorted(
        f"{method} {route.path}"
        for method, route in _routes()
        if not _role_checked(route)
    ) == _lines(UNCHECKED_ROUTES)


def test_a_wrapper_around_a_marked_endpoint_writes():
    """The mark names the endpoint itself: wrapping one (to add a side effect,
    say) makes a new endpoint, and an unmarked one writes."""

    @reads
    async def get_thing() -> None: ...

    @functools.wraps(get_thing)
    async def refresh_thing() -> None: ...

    assert endpoint_role(get_thing) is Role.READ
    assert endpoint_role(refresh_thing) is Role.WRITE


def test_docker_runtime_endpoints_do_not_read():
    """Docker runtimes are not used with member sign-in, so no endpoint
    into one is marked ``@reads``."""
    docker = _routes(secret_key="x" * 32, conversation_runtime="docker")

    assert [
        f"{method} {route.path}"
        for method, route in docker
        if route.endpoint.__module__.startswith("openhands.agent_server.docker_runtime")
        and endpoint_role(route.endpoint) is Role.READ
    ] == []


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


@pytest.mark.projects_on
def test_reader_can_read_the_usage_of_a_project(make_client, reader, writer):
    with make_client() as client:
        project = client.post(
            "/api/projects", headers=writer, json={"name": "Usage fixture"}
        )
        assert project.status_code == 201
        project_id = project.json()["id"]

        response = client.get(f"/api/projects/{project_id}/usage", headers=reader)

        assert response.status_code == 200
        assert response.json()["project_id"] == project_id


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


def test_reader_does_not_get_llm_extra_headers(make_client, reader, writer):
    """Headers can carry account ids (e.g. chatgpt-account-id)."""
    headers = {"chatgpt-account-id": "acct-synthetic"}
    llm = {"model": "openai/gpt-4o", "api_key": "sk-x", "extra_headers": headers}
    client = make_client()
    saved = client.post("/api/profiles/hdr", headers=writer, json={"llm": llm})
    assert saved.status_code == 201
    assert client.post("/api/profiles/hdr/activate", headers=writer).is_success

    for path, llm_of in [
        ("/api/profiles/hdr", lambda body: body["config"]),
        ("/api/settings", lambda body: body["agent_settings"]["llm"]),
    ]:
        as_writer = llm_of(client.get(path, headers=writer).json())
        as_reader = llm_of(client.get(path, headers=reader).json())
        assert as_writer["extra_headers"] == headers, path
        assert "extra_headers" not in as_reader, path
        assert as_reader["model"] == "openai/gpt-4o", path


def test_reader_gets_no_llm_extra_headers_from_a_conversation(
    make_client, reader, writer, tmp_path
):
    """Every answer and socket message a reader gets leaves them out."""
    llm = {"model": "test", "extra_headers": {"chatgpt-account-id": "acct-x"}}
    with make_client(conversations_path=tmp_path / "c") as client:
        started = client.post(
            "/api/conversations",
            headers=writer,
            json={
                "agent": {"kind": "Agent", "llm": llm, "tools": []},
                "workspace": {"kind": "LocalWorkspace", "working_dir": str(tmp_path)},
            },
        )
        assert started.status_code == 201, started.text
        cid = started.json()["id"]

        def llms(headers: dict[str, str]) -> list[dict]:
            """The conversation's LLM in each answer and socket snapshot."""
            found = []
            for path, pick in [
                (f"/api/conversations/{cid}", lambda b: b),
                ("/api/conversations/search", lambda b: b["items"][0]),
                (f"/api/conversations?ids={cid}", lambda b: b[0]),
            ]:
                response = client.get(path, headers=headers)
                assert response.status_code == 200, (path, response.text)
                info = pick(response.json())
                assert info["id"] == cid, path
                found.append(info["agent"]["llm"])
            with client.websocket_connect(
                f"/sockets/events/{cid}", headers=headers
            ) as ws:
                event = ws.receive_json()
                assert event["kind"] == "ConversationStateUpdateEvent"
                found.append(event["value"]["agent"]["llm"])
            with client.websocket_connect(
                f"/sockets/session/{cid}?after_seq=-1", headers=headers
            ) as ws:
                frame = next(
                    f
                    for f in (ws.receive_json() for _ in range(5))
                    if f.get("event", {}).get("kind") == "ConversationStateUpdateEvent"
                )
                found.append(frame["event"]["value"]["agent"]["llm"])
            return found

        assert [x["extra_headers"] for x in llms(writer)] == [llm["extra_headers"]] * 5
        assert [(x["model"], "extra_headers" in x) for x in llms(reader)] == [
            ("test", False)
        ] * 5


def test_reader_gets_a_json_file_as_it_is(make_client, reader, writer, tmp_path):
    """Only LLMs lose their headers: other JSON, a file's bytes included, does not."""
    raw = b'{\n  "extra_headers": {"a": "b"},\n  "note": "\xc3\xa9"\n}\n'
    (tmp_path / "page.json").write_bytes(raw)
    with make_client(
        conversations_path=tmp_path / "c",
        workspace_root=tmp_path,
        conversation_worktree_root=tmp_path / "worktrees",
    ) as client:
        started = client.post(
            "/api/conversations",
            headers=writer,
            json={
                "agent": {"kind": "Agent", "llm": {"model": "test"}, "tools": []},
                "workspace": {"kind": "LocalWorkspace", "working_dir": str(tmp_path)},
            },
        )
        cid = started.json()["id"]
        response = client.get(
            f"/api/conversations/{cid}/workspace/page.json", headers=reader
        )

    assert response.status_code == 200, response.text
    assert response.content == raw


def test_hide_llm_headers_keeps_other_data():
    """Only a serialized LLM (``model`` and ``usage_id``) loses its headers:
    a UI preference or a catalog row with a ``model`` keeps its own."""
    row = {"model": "x", "extra_headers": ["Name", "Qty"]}
    data = {
        "llm": {"model": "m", "usage_id": "agent", "extra_headers": {"a": "b"}},
        "misc": {"table": row},
        "routes": [{"model": "n", "usage_id": "r", "extra_headers": None}],
    }

    assert access.hide_llm_headers(data) == {
        "llm": {"model": "m", "usage_id": "agent"},
        "misc": {"table": row},
        "routes": [{"model": "n", "usage_id": "r"}],
    }


async def test_reader_filter_passes_a_bodyless_json_response():
    sent = []

    @access.shows_llms
    async def endpoint() -> None: ...

    async def app(scope, receive, send):
        scope.setdefault("state", {})["hides_llm_headers"] = True
        scope["route"] = SimpleNamespace(endpoint=endpoint)
        await send(
            {
                "type": "http.response.start",
                "status": 204,
                "headers": [(b"content-type", b"application/json")],
            }
        )
        await send({"type": "http.response.body", "body": b""})

    async def send(message):
        sent.append(message)

    await access.HideLlmHeadersFromReaders(app)({"type": "http"}, None, send)

    assert [m["type"] for m in sent] == ["http.response.start", "http.response.body"]
    assert sent[0]["status"] == 204 and sent[1]["body"] == b""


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


def test_nobody_sees_protected_folders_in_a_listing(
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
    assert [e["name"] for e in as_writer.json()["items"]] == ["repo"]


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


def test_a_live_request_sees_the_declared_role(make_client, reader):
    """The role check sees the endpoint FastAPI really serves: a reader is
    refused on every unmarked endpoint and admitted to every marked one."""
    client = make_client()
    mismatched = []
    for method, route in _routes():
        if not _role_checked(route) or method == "HEAD":
            continue
        response = client.request(method, _concrete(route.path), headers=reader)
        refused = response.status_code == 403 and "This needs write access" in (
            response.text
        )
        if refused is not (endpoint_role(route.endpoint) is Role.WRITE):
            mismatched.append(f"{method} {route.path}: {response.status_code}")

    assert mismatched == []


def test_reader_session_frame_is_the_writers_when_nothing_is_hidden():
    """Same bytes, so readers and writers spend the same frame budget."""
    from openhands.agent_server.session_protocol import TransientFrame
    from openhands.agent_server.session_socket import _ConnectionWriter
    from openhands.sdk.event.conversation_state import ConversationStateUpdateEvent

    frame = TransientFrame(
        event=ConversationStateUpdateEvent(key="stats", value={"cost": 0.1 + 0.2, "tiny": 1e-05})
    )
    payloads = []
    for reader_role in (False, True):
        writer = _ConnectionWriter(MagicMock(), reader=reader_role)
        assert writer.send(frame)
        payloads.append(writer._queue[0][0])

    assert payloads[0] == payloads[1]
