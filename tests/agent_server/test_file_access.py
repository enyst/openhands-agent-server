"""The global file download and archive routes only read workspace files."""

import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from openhands.agent_server import file_access
from openhands.agent_server.api import create_app
from openhands.agent_server.config import Config
from openhands.agent_server.file_access import (
    OUTSIDE_WORKSPACE,
    PROTECTED_PATH,
    FileAccessPolicy,
    workspace_roots,
)
from openhands.agent_server.persistence import PersistedWorkspaces, WorkspaceItem
from openhands.sdk.errors import Forbidden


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
        workspace_path=workspace,
        conversations_path=tmp_path / "state" / "conversations",
        bash_events_dir=tmp_path / "state" / "bash_events",
        conversation_worktree_root=tmp_path / "worktrees",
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
    roots_cfg = layout.config.model_copy(update={"file_access_roots": [layout.tmp]})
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


def test_saved_workspace_is_a_root(layout):
    saved = layout.tmp / "saved"
    saved.mkdir()
    (saved / "a.txt").write_text("a")
    assert _download(layout.client, saved / "a.txt").status_code == 403

    added = layout.client.post(
        "/api/workspaces",
        json={"workspaces": [{"id": str(saved), "name": "saved", "path": str(saved)}]},
    )
    assert added.status_code == 200
    response = _download(layout.client, saved / "a.txt")
    assert response.status_code == 200
    assert response.content == b"a"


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


def test_workspace_roots_include_conversations_saved_and_configured(tmp_path):
    conv_dir = tmp_path / "conv"
    saved_dir = tmp_path / "saved"
    extra_dir = tmp_path / "extra"
    config = Config(
        workspace_path=tmp_path / "default",
        conversation_worktree_root=tmp_path / "worktrees",
        file_access_roots=[extra_dir],
    )
    store = SimpleNamespace(
        load=lambda: PersistedWorkspaces(
            workspaces=[WorkspaceItem(id="s", name="s", path=str(saved_dir))]
        )
    )
    context = SimpleNamespace(
        config=config,
        stores=SimpleNamespace(workspaces=store),
        conversation_service=SimpleNamespace(
            workspace_dirs=lambda: [str(conv_dir), "/"]
        ),
    )
    roots = workspace_roots(context)  # type: ignore[arg-type]
    assert set(roots) == {
        (tmp_path / "default").resolve(),
        (tmp_path / "worktrees").resolve(),
        extra_dir.resolve(),
        conv_dir.resolve(),
        saved_dir.resolve(),
    }
    # The filesystem root is never a workspace root.
    assert Path("/") not in roots


def test_unreadable_saved_workspaces_do_not_open_everything(tmp_path):
    def broken():
        raise RuntimeError("corrupt")

    context = SimpleNamespace(
        config=Config(workspace_path=tmp_path / "ws"),
        stores=SimpleNamespace(workspaces=SimpleNamespace(load=broken)),
        conversation_service=None,
    )
    roots = file_access.workspace_roots(context)  # type: ignore[arg-type]
    assert roots == (
        (tmp_path / "ws").resolve(),
        Path("/tmp/conversation-worktrees").resolve(),
    )
