"""The global file download and archive routes only read workspace files."""

import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from openhands.agent_server.api import create_app
from openhands.agent_server.config import Config
from openhands.agent_server.file_access import (
    OUTSIDE_WORKSPACE,
    PROTECTED_PATH,
    FileAccessPolicy,
)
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
        conversation_worktree_root=outside,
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


def test_download_range_without_descriptor_paths(layout, monkeypatch):
    monkeypatch.setattr(
        "openhands.agent_server.file_access._descriptor_path", lambda fd: None
    )
    response = layout.client.get(
        "/api/file/download",
        params={"path": layout.workspace / "hello.txt"},
        headers={"Range": "bytes=1-3"},
    )
    assert response.status_code == 206
    assert response.content == b"ell"
    assert response.headers["content-range"] == "bytes 1-3/5"


def test_download_outside_workspace_does_not_reveal_existence(layout):
    present = _download(layout.client, layout.outside / "secret.txt")
    missing = _download(layout.client, layout.outside / "missing.txt")
    assert present.status_code == missing.status_code == 403
    assert present.json()["detail"] == missing.json()["detail"] == OUTSIDE_WORKSPACE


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

    missing_link = layout.workspace / "missing.txt"
    missing_link.symlink_to(layout.outside / "missing.txt")
    assert _download(layout.client, missing_link).status_code == 403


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
    config = layout.config.model_copy(update={"workspace_root": layout.tmp})
    client = TestClient(create_app(config), raise_server_exceptions=False)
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
    """Saving a workspace outside the serving root does not authorize reads."""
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
    config = layout.config.model_copy(update={"workspace_root": moved})
    client = TestClient(create_app(config), raise_server_exceptions=False)
    response = _download(client, moved / "a.txt")
    assert response.status_code == 200
    assert response.content == b"a"
    assert _download(client, layout.workspace / "hello.txt").status_code == 403
    assert _download(client, layout.outside / "secret.txt").status_code == 403


def test_archive_inside_workspace(layout):
    response = _archive(layout.client, layout.workspace)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/gzip"


def test_archive_omits_headers_for_separate_git_directory(layout):
    # A Git worktree can keep its repository metadata outside the served tree.
    metadata = layout.outside / "repository.git"
    subprocess.run(
        [
            "git",
            "init",
            "--quiet",
            "--separate-git-dir",
            str(metadata),
            str(layout.workspace),
        ],
        check=True,
    )
    response = _archive(layout.client, layout.workspace)
    assert response.status_code == 200
    assert "x-archive-repo-root" not in response.headers
    assert "x-archive-branch" not in response.headers


def test_archive_reads_local_packed_branch(layout):
    workspace = layout.workspace
    subprocess.run(["git", "init", "-q", "-b", "fixture"], cwd=workspace, check=True)
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            "fixture",
        ],
        cwd=workspace,
        check=True,
    )
    head = (workspace / ".git/refs/heads/fixture").read_text().strip()
    subprocess.run(["git", "pack-refs", "--all"], cwd=workspace, check=True)
    response = _archive(layout.client, workspace)
    assert response.status_code == 200
    assert response.headers["x-archive-branch"] == "fixture"
    assert response.headers["x-archive-head-commit"] == head


def test_archive_outside_workspace_is_403(layout):
    assert _archive(layout.client, layout.outside).status_code == 403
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
    policy = FileAccessPolicy(root=layout.workspace.resolve(), protected=())
    # Simulate the race: the check saw a regular file at this path.
    monkeypatch.setattr(policy.__class__, "check", lambda self, path: path)
    with pytest.raises(Forbidden):
        policy.open_file(target)


def test_open_file_rechecks_the_opened_file(layout, monkeypatch):
    """Where /proc says which file was opened, it must be inside a root."""
    if not Path("/proc/self/fd").exists():
        pytest.skip("needs /proc")
    policy = FileAccessPolicy(root=layout.workspace.resolve(), protected=())
    outside = (layout.outside / "secret.txt").resolve()
    monkeypatch.setattr(policy.__class__, "check", lambda self, path: outside)
    with pytest.raises(Forbidden):
        policy.open_file(outside)


@pytest.mark.parametrize("root_field", ["workspace_root", "workspace_path"])
def test_filesystem_root_does_not_authorize_serving(layout, root_field):
    config = layout.config.model_copy(update={root_field: Path("/")})
    client = TestClient(create_app(config), raise_server_exceptions=False)
    assert _download(client, layout.workspace / "hello.txt").status_code == 403
    assert _archive(client, layout.workspace).status_code == 403
