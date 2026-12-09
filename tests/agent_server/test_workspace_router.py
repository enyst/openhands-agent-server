"""Tests for workspace_router.py – the conversation workspace static server."""

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from openhands.agent_server.api import add_domain_error_handler
from openhands.agent_server.config import Config
from openhands.agent_server.conversation_service import ConversationService
from openhands.agent_server.auth import ANONYMOUS
from openhands.agent_server.dependencies import (
    check_workspace_session,
    get_conversation_service,
)
from openhands.agent_server.event_service import EventService
from openhands.agent_server.file_access import CONVERSATION_OUTSIDE_WORKSPACE
from openhands.agent_server.persistence import ServerStores
from openhands.agent_server.server_context import get_server_context
from openhands.agent_server.workspace_router import (
    conversation_workspace_url_path,
    workspace_router,
)
from openhands.sdk.workspace import LocalWorkspace


@pytest.fixture
def client_factory(tmp_path):
    """Build a TestClient whose conversation service points at ``tmp_path``."""

    def _build(
        *,
        conversation_id: UUID,
        workspace_dir=None,
    ) -> TestClient:
        app = FastAPI()
        add_domain_error_handler(app)
        app.include_router(workspace_router, prefix="/api")
        app.dependency_overrides[check_workspace_session] = lambda: ANONYMOUS

        ws = workspace_dir if workspace_dir is not None else tmp_path
        event_service = AsyncMock(spec=EventService)
        event_service.stored = SimpleNamespace(
            workspace=LocalWorkspace(working_dir=str(ws))
        )

        conversation_service = AsyncMock(spec=ConversationService)

        async def _get_event_service(cid: UUID):
            if cid == conversation_id:
                return event_service
            return None

        conversation_service.get_event_service.side_effect = _get_event_service
        app.dependency_overrides[get_conversation_service] = lambda: (
            conversation_service
        )
        # ``tmp_path`` is the workspace root, so its subdirectories are served.
        config = Config(session_api_keys=[], workspace_root=tmp_path)
        context = SimpleNamespace(
            config=config, stores=ServerStores.from_config(config)
        )
        app.dependency_overrides[get_server_context] = lambda: context
        return TestClient(app, raise_server_exceptions=False)

    return _build


def test_url_path_helper_includes_conversation_id():
    cid = uuid4()
    assert conversation_workspace_url_path(cid) == (
        f"/api/conversations/{cid}/workspace/"
    )


def test_serve_file_at_workspace_root(client_factory, tmp_path):
    cid = uuid4()
    (tmp_path / "hello.txt").write_text("hi from workspace")
    client = client_factory(conversation_id=cid)

    resp = client.get(f"/api/conversations/{cid}/workspace/hello.txt")

    assert resp.status_code == 200
    assert resp.text == "hi from workspace"


def test_serve_file_in_subdirectory_with_inferred_content_type(
    client_factory, tmp_path
):
    cid = uuid4()
    nested = tmp_path / "reports"
    nested.mkdir()
    (nested / "report.html").write_text("<h1>ok</h1>")
    client = client_factory(conversation_id=cid)

    resp = client.get(f"/api/conversations/{cid}/workspace/reports/report.html")

    assert resp.status_code == 200
    assert resp.text == "<h1>ok</h1>"
    assert resp.headers["content-type"].startswith("text/html")


def test_root_serves_index_html_when_present(client_factory, tmp_path):
    cid = uuid4()
    (tmp_path / "index.html").write_text("<title>root</title>")
    client = client_factory(conversation_id=cid)

    resp_no_slash = client.get(
        f"/api/conversations/{cid}/workspace", follow_redirects=False
    )
    # FastAPI's default redirect_slashes points the no-trailing-slash form
    # at the trailing-slash form, but our endpoint is registered without a
    # trailing slash, so this should hit the route directly.
    assert resp_no_slash.status_code == 200
    assert resp_no_slash.text == "<title>root</title>"


def test_directory_serves_index_html(client_factory, tmp_path):
    cid = uuid4()
    sub = tmp_path / "site"
    sub.mkdir()
    (sub / "index.html").write_text("<title>sub</title>")
    client = client_factory(conversation_id=cid)

    resp = client.get(f"/api/conversations/{cid}/workspace/site/")
    assert resp.status_code == 200
    assert resp.text == "<title>sub</title>"


def test_directory_without_index_returns_404(client_factory, tmp_path):
    cid = uuid4()
    (tmp_path / "site").mkdir()
    client = client_factory(conversation_id=cid)

    resp = client.get(f"/api/conversations/{cid}/workspace/site/")
    assert resp.status_code == 404


def test_missing_file_returns_404(client_factory, tmp_path):
    cid = uuid4()
    client = client_factory(conversation_id=cid)

    resp = client.get(f"/api/conversations/{cid}/workspace/missing.txt")
    assert resp.status_code == 404


def test_path_traversal_is_rejected(client_factory, tmp_path):
    cid = uuid4()
    # Place a sibling file outside the workspace dir
    outside = tmp_path.parent / "outside.txt"
    outside.write_text("secret")

    workspace = tmp_path / "ws"
    workspace.mkdir()
    client = client_factory(conversation_id=cid, workspace_dir=workspace)

    # ``../outside.txt`` would escape the workspace root.
    resp = client.get(
        f"/api/conversations/{cid}/workspace/../outside.txt",
        # Don't let the test client normalize ".." away before sending.
        follow_redirects=False,
    )
    # Either the URL never reaches our handler (Starlette/HTTPX may strip
    # ".." segments) or our handler rejects it explicitly. Both outcomes
    # mean the secret file was *not* served.
    assert resp.status_code in {400, 404}
    assert "secret" not in resp.text


def test_unknown_conversation_returns_404(client_factory, tmp_path):
    cid = uuid4()
    other = uuid4()
    client = client_factory(conversation_id=cid)

    resp = client.get(f"/api/conversations/{other}/workspace/anything.txt")
    assert resp.status_code == 404


def test_symlink_pointing_outside_workspace_is_rejected(client_factory, tmp_path):
    """A symlink whose target sits outside the workspace must not be served."""
    cid = uuid4()
    outside = tmp_path.parent / "secret.txt"
    outside.write_text("secret data")

    workspace = tmp_path / "ws"
    workspace.mkdir()
    symlink = workspace / "link"
    symlink.symlink_to(outside)

    client = client_factory(conversation_id=cid, workspace_dir=workspace)

    resp = client.get(f"/api/conversations/{cid}/workspace/link")

    # ``resolve()`` follows the symlink, so the resolved path lands outside
    # the workspace root and the handler rejects it.
    assert resp.status_code == 400
    assert "secret data" not in resp.text


def test_symlink_pointing_inside_workspace_is_served(client_factory, tmp_path):
    """A symlink whose target stays inside the workspace is still served."""
    cid = uuid4()
    workspace = tmp_path / "ws"
    workspace.mkdir()
    target = workspace / "real.txt"
    target.write_text("hello via symlink")
    link = workspace / "alias.txt"
    link.symlink_to(target)

    client = client_factory(conversation_id=cid, workspace_dir=workspace)

    resp = client.get(f"/api/conversations/{cid}/workspace/alias.txt")
    assert resp.status_code == 200
    assert resp.text == "hello via symlink"


def test_non_local_workspace_returns_404(tmp_path):
    """A conversation backed by a non-local workspace cannot be served."""
    from openhands.sdk.workspace.remote.base import RemoteWorkspace

    cid = uuid4()
    app = FastAPI()
    add_domain_error_handler(app)
    app.include_router(workspace_router, prefix="/api")
    app.dependency_overrides[check_workspace_session] = lambda: ANONYMOUS

    event_service = AsyncMock(spec=EventService)
    event_service.stored = SimpleNamespace(
        workspace=RemoteWorkspace(
            host="https://example.invalid", working_dir="/workspace"
        )
    )
    conversation_service = AsyncMock(spec=ConversationService)

    async def _get_event_service(found_cid: UUID):
        return event_service if found_cid == cid else None

    conversation_service.get_event_service.side_effect = _get_event_service
    app.dependency_overrides[get_conversation_service] = lambda: conversation_service
    config = Config(session_api_keys=[], workspace_root=tmp_path)
    app.dependency_overrides[get_server_context] = lambda: SimpleNamespace(
        config=config, stores=ServerStores.from_config(config)
    )
    client = TestClient(app, raise_server_exceptions=False)

    resp = client.get(f"/api/conversations/{cid}/workspace/anything.txt")

    assert resp.status_code == 404
    assert "not local" in resp.json()["detail"].lower()


@pytest.mark.parametrize("url_path", ["site/", "site", ""])
def test_symlinked_index_html_outside_workspace_is_rejected(
    client_factory, tmp_path, url_path
):
    """A directory's ``index.html`` symlinked outside the workspace is not served."""
    cid = uuid4()
    outside = tmp_path / "outside.html"
    outside.write_text("secret data")

    workspace = tmp_path / "ws"
    index_dir = workspace / "site" if url_path else workspace
    index_dir.mkdir(parents=True)
    (index_dir / "index.html").symlink_to(outside)

    client = client_factory(conversation_id=cid, workspace_dir=workspace)

    suffix = f"/{url_path}" if url_path else ""
    resp = client.get(
        f"/api/conversations/{cid}/workspace{suffix}", follow_redirects=False
    )
    assert resp.status_code == 400
    assert "secret data" not in resp.text


def test_workspace_outside_serving_root_serves_nothing(tmp_path, client_factory):
    """A stored working directory outside the serving root cannot publish files."""
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    outside.mkdir()
    (outside / "index.html").write_text("<h1>secret</h1>")
    (outside / "a.txt").write_text("secret")
    cid = uuid4()
    client = client_factory(conversation_id=cid, workspace_dir=outside)

    assert client.get(f"/api/conversations/{cid}/workspace/a.txt").status_code == 403
    assert client.get(f"/api/conversations/{cid}/workspace").status_code == 403


def test_workspace_protected_path_is_not_served(tmp_path, client_factory, monkeypatch):
    """A conversation whose workspace holds HOME cannot serve ``~/.ssh``."""
    home = tmp_path / "home"
    (home / ".ssh").mkdir(parents=True)
    (home / ".ssh" / "id_qa").write_text("key")
    (home / "page.html").write_text("<p>ok</p>")
    monkeypatch.setenv("HOME", str(home))
    cid = uuid4()
    client = client_factory(conversation_id=cid, workspace_dir=home)

    assert (
        client.get(f"/api/conversations/{cid}/workspace/.ssh/id_qa").status_code == 403
    )
    page = client.get(f"/api/conversations/{cid}/workspace/page.html")
    assert page.status_code == 200
    assert page.headers["content-type"].startswith("text/html")
    assert "content-disposition" not in page.headers


def test_workspace_symlink_outside_serving_root_is_refused(
    tmp_path, tmp_path_factory, client_factory
):
    outside = tmp_path_factory.mktemp("unserved") / "notes.txt"
    outside.write_text("outside workspace")
    (tmp_path / "alias.txt").symlink_to(outside)
    cid = uuid4()
    client = client_factory(conversation_id=cid)

    response = client.get(f"/api/conversations/{cid}/workspace/alias.txt")
    assert response.status_code in (400, 403)


def test_a_conversation_outside_the_root_gets_a_plain_refusal(
    client_factory, tmp_path_factory
):
    """Conversations may run anywhere; their files are refused in plain words."""
    outside = tmp_path_factory.mktemp("outside")
    (outside / "index.html").write_text("<p>private</p>")
    cid = uuid4()
    client = client_factory(conversation_id=cid, workspace_dir=outside)

    for url in (
        f"/api/conversations/{cid}/workspace",
        f"/api/conversations/{cid}/workspace/index.html",
    ):
        resp = client.get(url)
        assert resp.status_code == 403
        assert resp.json()["detail"] == CONVERSATION_OUTSIDE_WORKSPACE
