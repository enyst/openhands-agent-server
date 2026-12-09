"""The global file download and archive routes only read workspace files."""

import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from openhands.agent_server.api import create_app
from openhands.agent_server.config import Config
from openhands.agent_server.conversation_service import ConversationService
from openhands.agent_server.file_access import (
    OUTSIDE_WORKSPACE,
    PROTECTED_PATH,
    FileAccessPolicy,
    workspace_roots,
)
from openhands.agent_server.init_router import InitRequest, _build_initialized_config
from openhands.agent_server.models import StartConversationRequest
from openhands.sdk import LLM, Agent
from openhands.sdk.errors import Forbidden, Invalid
from openhands.sdk.workspace import LocalWorkspace


@pytest.fixture
def layout(tmp_path, monkeypatch):
    """A server whose state, home and workspace all live under ``tmp_path``."""
    home = tmp_path / "home"
    workspace = tmp_path / "ws"
    outside = tmp_path / "outside"
    for d in (home, workspace, outside):
        d.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("OH_PERSISTENCE_DIR", str(tmp_path / "persist"))
    (workspace / "hello.txt").write_text("hello")
    (outside / "secret.txt").write_text("secret")
    config = Config(
        session_api_keys=[],
        workspace_root=workspace,
        conversations_path=tmp_path / "state" / "conversations",
        bash_events_dir=tmp_path / "state" / "bash_events",
    )
    client = TestClient(create_app(config), raise_server_exceptions=False)
    return SimpleNamespace(
        tmp=tmp_path,
        home=home,
        workspace=workspace,
        outside=outside,
        config=config,
        client=client,
    )


def _download(client: TestClient, path: Path | str):
    return client.get("/api/file/download", params={"path": str(path)})


def _archive(client: TestClient, path: Path | str):
    return client.get(
        "/api/file/archive", params={"path": str(path), "format": "tar.gz"}
    )


def test_download_inside_default_workspace(layout):
    response = _download(layout.client, layout.workspace / "hello.txt")
    assert response.status_code == 200
    assert response.content == b"hello"
    assert response.headers["content-length"] == "5"
    assert 'filename="hello.txt"' in response.headers["content-disposition"]


@pytest.mark.parametrize(
    "path",
    [
        "/proc/self/environ",
        "/etc/hostname",
        "/etc/passwd",
    ],
)
def test_download_outside_workspace_is_403(layout, path):
    response = _download(layout.client, path)
    assert response.status_code == 403
    assert response.json()["detail"] == OUTSIDE_WORKSPACE


def test_download_outside_workspace_does_not_reveal_existence(layout):
    present = _download(layout.client, layout.outside / "secret.txt")
    missing = _download(layout.client, layout.outside / "missing.txt")
    assert present.status_code == missing.status_code == 403


def test_download_dotdot_traversal_is_403(layout):
    path = f"{layout.workspace}/../outside/secret.txt"
    response = _download(layout.client, path)
    assert response.status_code == 403


def test_download_sibling_with_same_prefix_is_403(layout):
    sibling = layout.tmp / "ws-evil"
    sibling.mkdir()
    (sibling / "f.txt").write_text("x")
    assert _download(layout.client, sibling / "f.txt").status_code == 403


def test_download_symlink_escape_is_403(layout):
    link = layout.workspace / "link.txt"
    link.symlink_to(layout.outside / "secret.txt")
    assert _download(layout.client, link).status_code == 403

    dir_link = layout.workspace / "out"
    dir_link.symlink_to(layout.outside, target_is_directory=True)
    assert _download(layout.client, dir_link / "secret.txt").status_code == 403

    proc_link = layout.workspace / "env"
    proc_link.symlink_to("/proc/self/environ")
    assert _download(layout.client, proc_link).status_code == 403


def test_download_symlink_inside_workspace_is_served(layout):
    link = layout.workspace / "alias.txt"
    link.symlink_to(layout.workspace / "hello.txt")
    response = _download(layout.client, link)
    assert response.status_code == 200
    assert response.content == b"hello"


def test_download_errors_inside_workspace_keep_their_codes(layout):
    assert _download(layout.client, layout.workspace / "nope").status_code == 404
    assert _download(layout.client, layout.workspace).status_code == 400
    assert _download(layout.client, "relative.txt").status_code == 400


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs FIFOs")
def test_download_fifo_is_refused_without_blocking(layout):
    fifo = layout.workspace / "pipe"
    os.mkfifo(fifo)
    response = _download(layout.client, fifo)
    assert response.status_code == 400


def test_protected_paths_inside_a_workspace_are_403(layout):
    # A workspace that holds HOME, the server state and the persistence dir.
    roots_cfg = layout.config.model_copy(update={"workspace_root": layout.tmp})
    client = TestClient(create_app(roots_cfg), raise_server_exceptions=False)
    ssh = layout.home / ".ssh"
    ssh.mkdir()
    (ssh / "id_ed25519").write_text("key")
    conversations = layout.tmp / "state" / "conversations"
    conversations.mkdir(parents=True)
    (conversations / "meta.json").write_text("{}")
    persist = layout.tmp / "persist"
    persist.mkdir(exist_ok=True)
    (persist / "secrets.json").write_text("{}")

    for path in (
        ssh / "id_ed25519",
        conversations / "meta.json",
        persist / "secrets.json",
    ):
        response = _download(client, path)
        assert response.status_code == 403, path
        assert response.json()["detail"] == PROTECTED_PATH

    # The rest of the root is readable.
    assert _download(client, layout.outside / "secret.txt").status_code == 200
    # An archive of the root would pack the protected paths, so it is refused.
    response = _archive(client, layout.tmp)
    assert response.status_code == 403
    assert response.json()["detail"] == PROTECTED_PATH


def test_saved_workspace_is_not_a_root(layout):
    """Only the configured roots count; saving a workspace does not add one."""
    saved = layout.tmp / "saved"
    saved.mkdir()
    (saved / "a.txt").write_text("a")
    added = layout.client.post(
        "/api/workspaces",
        json={"workspaces": [{"id": str(saved), "name": "saved", "path": str(saved)}]},
    )
    assert added.status_code == 200
    assert _download(layout.client, saved / "a.txt").status_code == 403


def test_moved_root_is_served_and_the_old_one_is_not(layout):
    moved = layout.tmp / "moved"
    moved.mkdir()
    (moved / "a.txt").write_text("a")
    config = Config(
        session_api_keys=[],
        workspace_root=moved,
        conversations_path=layout.config.conversations_path,
        bash_events_dir=layout.config.bash_events_dir,
    )
    client = TestClient(create_app(config), raise_server_exceptions=False)
    response = _download(client, moved / "a.txt")
    assert response.status_code == 200
    assert response.content == b"a"
    assert _download(client, layout.workspace / "hello.txt").status_code == 403


def test_archive_inside_workspace(layout):
    response = _archive(layout.client, layout.workspace)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/gzip"


def test_archive_outside_workspace_is_403(layout):
    assert _archive(layout.client, layout.outside).status_code == 403
    assert _archive(layout.client, "/etc").status_code == 403
    assert _archive(layout.client, f"{layout.workspace}/..").status_code == 403
    # Missing outside paths are 403 too, not 404.
    assert _archive(layout.client, layout.outside / "nope").status_code == 403


def test_archive_symlinked_directory_escape_is_403(layout):
    link = layout.workspace / "out"
    link.symlink_to(layout.outside, target_is_directory=True)
    assert _archive(layout.client, link).status_code == 403


def test_open_file_refuses_a_final_symlink_swapped_in_after_the_check(
    layout, monkeypatch
):
    """The path is checked, then replaced by a symlink before it is opened."""
    target = layout.workspace / "swap.txt"
    target.symlink_to(layout.outside / "secret.txt")
    policy = FileAccessPolicy(roots=(layout.workspace.resolve(),), protected=())
    # Simulate the race: the check saw a regular file at this path.
    monkeypatch.setattr(policy.__class__, "check", lambda self, path: path)
    with pytest.raises(Forbidden):
        policy.open_file(target)


def test_open_file_rechecks_the_opened_file(layout, monkeypatch):
    """Where /proc says which file was opened, it must be inside a root."""
    if not Path("/proc/self/fd").exists():
        pytest.skip("needs /proc")
    policy = FileAccessPolicy(roots=(layout.workspace.resolve(),), protected=())
    outside = (layout.outside / "secret.txt").resolve()
    monkeypatch.setattr(policy.__class__, "check", lambda self, path: outside)
    with pytest.raises(Forbidden):
        policy.open_file(outside)


def test_one_workspace_root_holds_project_and_worktrees(tmp_path):
    config = Config(workspace_root=tmp_path / "root")
    assert config.workspace_path == tmp_path / "root" / "project"
    assert config.conversation_worktree_root == tmp_path / "root" / "worktrees"
    assert workspace_roots(config) == ((tmp_path / "root").resolve(),)


def test_default_layout_is_one_root():
    config = Config()
    assert config.workspace_root == Path("workspace")
    assert config.workspace_path == Path("workspace/project")
    assert config.conversation_worktree_root == Path("workspace/worktrees")
    assert workspace_roots(config) == (Path("workspace").resolve(),)


@pytest.mark.parametrize(
    "fields, message",
    [
        ({"workspace_path": "elsewhere"}, "workspace_path"),
        ({"conversation_worktree_root": "elsewhere"}, "conversation_worktree_root"),
        ({"workspace_path": "root/../elsewhere"}, "workspace_path"),
    ],
)
def test_layout_outside_the_root_refuses_to_start(tmp_path, fields, message):
    values = {"workspace_root": tmp_path / "root"}
    values.update({k: tmp_path / v for k, v in fields.items()})
    with pytest.raises(ValidationError, match=f"{message} .* must be inside"):
        Config(**values)


def test_filesystem_root_is_never_the_workspace_root():
    with pytest.raises(ValidationError, match="filesystem root"):
        Config(workspace_root=Path("/"), workspace_path=Path("/project"))


def test_container_worktree_root_is_a_second_root(tmp_path):
    """Only inside a docker runtime container, where worktrees keep host paths."""
    config = Config(
        workspace_root=tmp_path / "workspace",
        conversation_worktree_root=tmp_path / "host" / "worktrees",
        container_worktree_root=True,
    )
    assert set(workspace_roots(config)) == {
        (tmp_path / "workspace").resolve(),
        (tmp_path / "host" / "worktrees").resolve(),
    }


def test_init_cannot_move_worktrees_outside_the_root(tmp_path):
    base = Config(workspace_root=tmp_path / "root", deferred_init=True)
    request = InitRequest(conversation_worktree_root=tmp_path / "elsewhere")
    with pytest.raises(Invalid, match="conversation_worktree_root"):
        _build_initialized_config(base, request)


def _policy(tmp_path: Path, protected: tuple[Path, ...] = ()) -> FileAccessPolicy:
    return FileAccessPolicy(roots=((tmp_path / "root").resolve(),), protected=protected)


@pytest.mark.parametrize(
    "working_dir",
    ["root", "root/project", "root/a/b/c"],
)
def test_working_dir_inside_the_root_is_accepted(tmp_path, working_dir):
    policy = _policy(tmp_path)
    assert (
        policy.check_working_dir(tmp_path / working_dir)
        == (tmp_path / working_dir).resolve()
    )


@pytest.mark.parametrize(
    "working_dir",
    ["/", "/etc", "outside", "root-sibling", "root/../outside", "link-out"],
)
def test_working_dir_outside_the_root_is_400(tmp_path, working_dir):
    (tmp_path / "root").mkdir()
    (tmp_path / "outside").mkdir()
    (tmp_path / "root" / "link-out").symlink_to(tmp_path / "outside")
    policy = _policy(tmp_path)
    path = (
        tmp_path / "root" / "link-out"
        if working_dir == "link-out"
        else Path(working_dir)
        if working_dir.startswith("/")
        else tmp_path / working_dir
    )
    with pytest.raises(Invalid):
        policy.check_working_dir(path)


def test_working_dir_in_a_protected_path_is_400(tmp_path):
    protected = (tmp_path / "root" / ".ssh").resolve()
    policy = _policy(tmp_path, protected=(protected,))
    with pytest.raises(Invalid):
        policy.check_working_dir(protected / "keys")


def _start_request(working_dir: Path) -> StartConversationRequest:
    return StartConversationRequest(
        agent=Agent(llm=LLM(model="gpt-4o", usage_id="test-llm"), tools=[]),
        workspace=LocalWorkspace(working_dir=str(working_dir)),
    )


@pytest.mark.asyncio
async def test_conversation_starts_only_inside_the_root(tmp_path):
    root = tmp_path / "root"
    inside = root / "project"
    outside = tmp_path / "outside"
    for d in (inside, outside):
        d.mkdir(parents=True)
    policy = FileAccessPolicy(roots=(root.resolve(),), protected=())
    async with ConversationService(
        conversations_dir=tmp_path / "conversations",
        workspace_policy=lambda: policy,
    ) as service:
        info, _ = await service.start_conversation(_start_request(inside))
        assert info.workspace.working_dir == str(inside)
        for bad in (outside, Path("/"), root / ".." / "outside"):
            with pytest.raises(Invalid):
                await service.start_conversation(_start_request(bad))

        # Neither a child nor a fork of a conversation stored outside the root
        # (from before the limit) may start.
        legacy_policy = FileAccessPolicy(roots=(tmp_path.resolve(),), protected=())
        service.workspace_policy = lambda: legacy_policy
        legacy, _ = await service.start_conversation(_start_request(outside))
        service.workspace_policy = lambda: policy
        with pytest.raises(Invalid):
            await service.fork_conversation(legacy.id)
