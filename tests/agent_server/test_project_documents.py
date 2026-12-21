"""Artifact versions, comments and channels over the projects routes."""

import io
import os
import shutil
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI

from openhands.agent_server.access import append_write
from openhands.agent_server.api import add_domain_error_handler
from openhands.agent_server.auth import CredentialKind, Principal
from openhands.agent_server.channels_router import channels_router
from openhands.agent_server.config import Config
from openhands.agent_server.conversation_registry import ConversationRegistry
from openhands.agent_server.conversation_service import ConversationService
from openhands.agent_server.dependencies import get_conversation_service
from openhands.agent_server.persistence import ServerStores
from openhands.agent_server.project_artifacts import ChannelGone, ProjectArtifactStore
from openhands.agent_server.project_comments import plain_text, quote_found
from openhands.agent_server.projects_router import projects_router
from tests.agent_server.conftest import install_test_context, update_test_context
from tests.agent_server.test_projects_router import _start


pytestmark = pytest.mark.projects_on

ACTING = "X-OpenHands-Conversation"


@pytest.fixture
def persistence_dir(tmp_path, monkeypatch) -> Iterator[Path]:
    path = tmp_path / "persist"
    monkeypatch.setenv("OH_PERSISTENCE_DIR", str(path))
    yield path


@pytest.fixture
def stores(persistence_dir) -> ServerStores:
    return ServerStores.from_config(Config())


@pytest.fixture
async def service(tmp_path, stores) -> AsyncIterator[ConversationService]:
    async with ConversationService(
        conversations_dir=tmp_path / "conversations", stores=stores
    ) as service:
        yield service


@pytest.fixture
async def client(service, stores, tmp_path) -> AsyncIterator[httpx.AsyncClient]:
    app = FastAPI()
    add_domain_error_handler(app)
    config = Config(
        static_files_path=None,
        session_api_keys=[],
        secret_key=None,
        workspace_path=tmp_path / "server-workspace",
    )
    registry = ConversationRegistry(config, stores)
    registry.configure_service(service)
    install_test_context(
        app, config, conversation_registry=registry, conversation_service=service
    )
    update_test_context(app, stores=stores)
    app.include_router(projects_router, prefix="/api")
    app.include_router(channels_router, prefix="/api")
    app.dependency_overrides[get_conversation_service] = lambda: service
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _project(client: httpx.AsyncClient, name: str = "P") -> str:
    return (await client.post("/api/projects", json={"name": name})).json()["id"]


async def _upload(client, pid, name, data, base_version=None) -> httpx.Response:
    form = {} if base_version is None else {"base_version": str(base_version)}
    return await client.post(
        f"/api/projects/{pid}/artifacts", files={"file": (name, data)}, data=form
    )


# Versions


@pytest.mark.asyncio
async def test_each_save_keeps_the_previous_version(client):
    pid = await _project(client)
    base = f"/api/projects/{pid}/artifacts/plan.md"

    first = await _upload(client, pid, "plan.md", b"one")
    second = await _upload(client, pid, "plan.md", b"two", base_version=1)

    assert first.json()["version"] == 1
    assert second.json()["version"] == 2
    versions = (await client.get(f"{base}/versions")).json()["versions"]
    assert [v["version"] for v in versions] == [2, 1]
    old = await client.get(f"{base}/versions/1")
    assert old.content == b"one"
    assert old.headers["x-artifact-version"] == "1"
    current = await client.get(base)
    assert (current.content, current.headers["x-artifact-version"]) == (b"two", "2")
    assert (await client.get(f"{base}/versions/7")).status_code == 404


@pytest.mark.asyncio
async def test_a_stale_save_is_refused_with_the_current_version(client):
    pid = await _project(client)
    await _upload(client, pid, "plan.md", b"one")
    await _upload(client, pid, "plan.md", b"two", base_version=1)

    stale = await _upload(client, pid, "plan.md", b"three", base_version=1)
    no_base = await _upload(client, pid, "plan.md", b"three")

    assert stale.status_code == 409
    assert stale.json()["detail"]["current"]["version"] == 2
    assert no_base.status_code == 409
    content = (await client.get(f"/api/projects/{pid}/artifacts/plan.md")).content
    assert content == b"two"


@pytest.mark.asyncio
async def test_saving_the_same_bytes_makes_no_new_version(client):
    pid = await _project(client)
    await _upload(client, pid, "plan.md", b"one")

    again = await _upload(client, pid, "plan.md", b"one", base_version=1)

    assert again.status_code == 201
    assert again.json()["version"] == 1
    versions = (
        await client.get(f"/api/projects/{pid}/artifacts/plan.md/versions")
    ).json()["versions"]
    assert len(versions) == 1


def test_a_version_path_keeps_its_bytes_after_a_later_save(persistence_dir):
    store = ProjectArtifactStore(persistence_dir)
    pid = uuid4()
    store.save(pid, "plan.md", io.BytesIO(b"one"), source="user", base_version=None)
    record, path = store.get_version(pid, "plan.md", 1)  # type: ignore[misc]

    store.save(pid, "plan.md", io.BytesIO(b"two"), source="user", base_version=1)

    # A response that opens the file only now still sends version 1.
    assert (record.version, path.read_bytes()) == (1, b"one")
    _, current = store.get_version(pid, "plan.md", 2)  # type: ignore[misc]
    assert current.read_bytes() == b"two"


def test_a_file_without_a_numbered_copy_gets_one_before_it_is_sent(
    persistence_dir,
):
    store = ProjectArtifactStore(persistence_dir)
    pid = uuid4()
    store.save(pid, "plan.md", io.BytesIO(b"one"), source="user", base_version=None)
    # As saved before numbered copies existed.
    (store._versions_dir(pid, "plan.md") / "1").unlink()
    _, path = store.get_version(pid, "plan.md", 1)  # type: ignore[misc]

    store.save(pid, "plan.md", io.BytesIO(b"two"), source="user", base_version=1)

    assert path.read_bytes() == b"one"


def test_without_hard_links_the_numbered_copy_is_published_whole(
    persistence_dir, monkeypatch
):
    def no_links(*_):
        raise OSError("no hard links here")

    monkeypatch.setattr(os, "link", no_links)
    copied: list[Path] = []
    real_copy = shutil.copyfile

    def copy(source, target):
        copied.append(Path(target))
        return real_copy(source, target)

    monkeypatch.setattr(shutil, "copyfile", copy)
    store = ProjectArtifactStore(persistence_dir)
    pid = uuid4()

    store.save(pid, "plan.md", io.BytesIO(b"one"), source="user", base_version=None)

    _, path = store.get_version(pid, "plan.md", 1)  # type: ignore[misc]
    assert path.read_bytes() == b"one"
    # The bytes were copied beside the numbered path, never into it.
    assert copied and all(c != path for c in copied)
    assert sorted(p.name for p in path.parent.iterdir()) == ["1"]


def test_the_same_bytes_make_no_version_when_the_record_has_no_digest(
    persistence_dir,
):
    store = ProjectArtifactStore(persistence_dir)
    pid = uuid4()
    saved = store.save(
        pid, "plan.md", io.BytesIO(b"one"), source="user", base_version=None
    )
    _, meta = store._paths(pid, "plan.md")
    store._write_meta(meta, saved.model_copy(update={"sha256": None}))

    again = store.save(
        pid, "plan.md", io.BytesIO(b"one"), source="user", base_version=1
    )

    assert again.version == 1


def test_a_channel_deleted_before_the_lock_is_not_filed_into(persistence_dir):
    store = ProjectArtifactStore(persistence_dir)
    pid = uuid4()
    store.save(pid, "plan.md", io.BytesIO(b"one"), source="user", base_version=None)

    def gone(_: str) -> str | None:
        return None

    with pytest.raises(ChannelGone):
        store.set_channel(pid, "plan.md", "Docs", gone)
    with pytest.raises(ChannelGone):
        store.save(
            pid,
            "plan.md",
            io.BytesIO(b"two"),
            source="agent",
            base_version=1,
            channel="Docs",
            channel_exists=gone,
        )
    found = store.get(pid, "plan.md")
    assert found is not None
    assert (found[0].version, found[0].channel) == (1, None)


@pytest.mark.asyncio
async def test_an_agent_save_is_attributed_to_its_conversation(
    client, service, tmp_path
):
    pid = await _project(client)
    member = await _start(service, tmp_path, title="Writer", tags={"project": pid})
    (tmp_path / "workspace" / "plan.md").write_text("draft")

    saved = await client.post(
        f"/api/projects/{pid}/artifacts/from-conversation",
        json={"conversation_id": member.hex, "path": "plan.md"},
    )

    assert saved.status_code == 201
    assert saved.json()["by"] == f"conversation:{member.hex}"
    assert saved.json()["by_name"] == "Writer"


# Comments


async def _thread(client, pid, name="plan.md", quote="first line", **extra):
    return await client.post(
        f"/api/projects/{pid}/artifacts/{name}/comments",
        json={
            "body": "Say more",
            "anchor": {"quote": quote, "prefix": "", "suffix": ""},
            **extra,
        },
    )


@pytest.mark.asyncio
async def test_threads_and_replies_are_listed_together(client):
    pid = await _project(client)
    await _upload(client, pid, "plan.md", b"# Plan\n\nThe first line.\n")
    thread = (await _thread(client, pid)).json()

    reply = await client.post(
        f"/api/projects/{pid}/artifacts/plan.md/comments",
        json={"body": "Agreed", "parent_id": thread["id"]},
    )

    assert reply.status_code == 201
    listed = (
        await client.get(f"/api/projects/{pid}/artifacts/plan.md/comments")
    ).json()
    assert listed["artifact"]["version"] == 1
    [only] = listed["threads"]
    assert only["anchor"]["quote"] == "first line"
    assert only["version"] == 1
    assert [r["body"] for r in only["replies"]] == ["Agreed"]
    assert only["outdated"] is False


@pytest.mark.asyncio
async def test_only_markdown_takes_comments(client):
    pid = await _project(client)
    await _upload(client, pid, "data.csv", b"a,b\n")

    response = await _thread(client, pid, name="data.csv", quote="a")

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_a_reply_to_a_missing_comment_is_refused(client):
    pid = await _project(client)
    await _upload(client, pid, "plan.md", b"text")

    response = await client.post(
        f"/api/projects/{pid}/artifacts/plan.md/comments",
        json={"body": "?", "parent_id": "nope"},
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_an_agent_resolves_and_a_person_reopens(client, service, tmp_path):
    pid = await _project(client)
    agent = await _start(service, tmp_path, title="Editor", tags={"project": pid})
    await _upload(client, pid, "plan.md", b"The first line.")
    thread = (await _thread(client, pid)).json()
    url = f"/api/projects/{pid}/artifacts/plan.md/comments/{thread['id']}"

    resolved = await client.post(f"{url}/resolve", headers={ACTING: agent.hex})
    reopened = await client.post(f"{url}/reopen")

    assert resolved.json()["resolved_by"] == f"conversation:{agent.hex}"
    assert resolved.json()["resolved_by_name"] == "Editor"
    assert resolved.json()["resolved_at"] is not None
    assert reopened.json()["resolved_at"] is None
    assert reopened.json()["resolved_by"] is None


@pytest.mark.asyncio
async def test_a_thread_whose_quote_is_gone_is_outdated(client):
    pid = await _project(client)
    await _upload(client, pid, "plan.md", b"Keep **this part**.\n\nDrop that part.\n")
    kept = (await _thread(client, pid, quote="this part")).json()
    gone = (await _thread(client, pid, quote="Drop that part")).json()

    await _upload(client, pid, "plan.md", b"Keep *this* **part**.\n", base_version=1)

    threads = {
        t["id"]: t
        for t in (
            await client.get(f"/api/projects/{pid}/artifacts/plan.md/comments")
        ).json()["threads"]
    }
    assert threads[kept["id"]]["outdated"] is False
    assert threads[gone["id"]]["outdated"] is True


@pytest.mark.asyncio
async def test_deleting_an_artifact_deletes_its_versions_and_comments(client):
    pid = await _project(client)
    await _upload(client, pid, "plan.md", b"one")
    await _upload(client, pid, "plan.md", b"two", base_version=1)
    await _thread(client, pid, quote="two")

    await client.delete(f"/api/projects/{pid}/artifacts/plan.md")
    recreated = await _upload(client, pid, "plan.md", b"new")

    assert recreated.json()["version"] == 1
    listed = (
        await client.get(f"/api/projects/{pid}/artifacts/plan.md/comments")
    ).json()
    assert listed["threads"] == []


def test_plain_text_drops_inline_markdown():
    plain = plain_text("# Title\n\n- **Bold** and [a link](http://x) `code`\n")

    assert plain == "Title Bold and a link code"
    assert quote_found("Bold and a link", plain)
    assert not quote_found("Bold or a link", plain)


def test_an_underscore_inside_a_word_is_text():
    assert quote_found("order_id", plain_text("Use `order_id` here, _gently_."))
    assert not quote_found("order_id", plain_text("Use `orderid` here."))
    assert quote_found("gently", plain_text("Use it _gently_."))


def test_code_is_quoted_as_written():
    assert quote_found("_flag", plain_text("Set `_flag` and **go**."))
    assert not quote_found("_flag", plain_text("Set `flag` and **go**."))
    assert quote_found("a * b", plain_text("```\nx = a * b\n```\n"))
    crlf = "~~~\r\nset _flag\r\n~~~\r\n\r\nSome prose.\r\n"
    assert quote_found("_flag", plain_text(crlf))


# Channels


@pytest.mark.asyncio
async def test_channels_are_unique_ignoring_case(client):
    created = await client.post("/api/channels", json={"name": "Documents"})
    again = await client.post("/api/channels", json={"name": "documents"})
    invalid = await client.post("/api/channels", json={"name": "-bad"})

    assert created.status_code == 201
    assert again.status_code == 409
    assert invalid.status_code == 400
    listed = (await client.get("/api/channels")).json()["channels"]
    assert listed == [{"name": "Documents", "artifact_count": 0}]


@pytest.mark.asyncio
async def test_an_agent_files_into_an_existing_channel_only(client, service, tmp_path):
    pid = await _project(client, "Launch")
    member = await _start(service, tmp_path, tags={"project": pid})
    (tmp_path / "workspace" / "plan.md").write_text("draft")
    await client.post("/api/channels", json={"name": "Documents"})
    url = f"/api/projects/{pid}/artifacts/from-conversation"

    typo = await client.post(
        url,
        json={"conversation_id": member.hex, "path": "plan.md", "channel": "docs"},
    )
    filed = await client.post(
        url,
        json={"conversation_id": member.hex, "path": "plan.md", "channel": "documents"},
    )

    assert typo.status_code == 400
    assert typo.json()["detail"]["channels"] == ["Documents"]
    assert filed.json()["channel"] == "Documents"
    page = (await client.get("/api/channels/documents/artifacts")).json()
    assert page["channel"] == "Documents"
    [artifact] = page["artifacts"]
    assert (artifact["name"], artifact["project_name"]) == ("plan.md", "Launch")


@pytest.mark.asyncio
async def test_a_new_version_keeps_the_channel(client):
    pid = await _project(client)
    await client.post("/api/channels", json={"name": "strategy"})
    await _upload(client, pid, "plan.md", b"one")
    await client.put(
        f"/api/projects/{pid}/artifacts/plan.md/channel", json={"channel": "strategy"}
    )

    saved = await _upload(client, pid, "plan.md", b"two", base_version=1)

    assert saved.json()["channel"] == "strategy"


@pytest.mark.asyncio
async def test_deleting_a_channel_unfiles_its_artifacts(client):
    first, second = await _project(client, "A"), await _project(client, "B")
    await client.post("/api/channels", json={"name": "marketing"})
    for pid in (first, second):
        await _upload(client, pid, "brief.md", b"x")
        await client.put(
            f"/api/projects/{pid}/artifacts/brief.md/channel",
            json={"channel": "marketing"},
        )
    assert (await client.get("/api/channels")).json()["channels"] == [
        {"name": "marketing", "artifact_count": 2}
    ]

    assert (await client.delete("/api/channels/Marketing")).status_code == 200

    for pid in (first, second):
        [artifact] = (await client.get(f"/api/projects/{pid}/artifacts")).json()[
            "artifacts"
        ]
        assert artifact["channel"] is None
    assert (await client.get("/api/channels/marketing/artifacts")).status_code == 404


@pytest.mark.asyncio
async def test_setting_an_unknown_channel_is_refused(client):
    pid = await _project(client)
    await _upload(client, pid, "plan.md", b"x")

    response = await client.put(
        f"/api/projects/{pid}/artifacts/plan.md/channel", json={"channel": "nope"}
    )

    assert response.status_code == 400


# Write log


def test_the_write_log_names_the_acting_conversation(tmp_path: Path):
    log = tmp_path / "auth_log.jsonl"
    internal = Principal(CredentialKind.INTERNAL)

    append_write(
        log,
        internal,
        "POST",
        "/api/projects/{project_id}/artifacts/{name}/comments",
        {"name": "plan.md"},
        conversation="abc123",
    )

    assert '"conversation":"abc123"' in log.read_text()
    assert '"name":"plan.md"' in log.read_text()
