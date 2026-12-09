"""Deleting host-local conversations, against a real server and real git."""

import subprocess
from collections.abc import Iterator
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from openhands.agent_server.api import create_app
from openhands.agent_server.config import Config
from openhands.agent_server.file_access import FileAccessPolicy


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def make_repo(repo: Path) -> Path:
    repo.mkdir(parents=True)
    git(repo, "init", "-q", "-b", "main")
    (repo / ".gitignore").write_text("node_modules/\n")
    (repo / "README.md").write_text("hi")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "init")
    return repo


def worktrees(repo: Path) -> list[str]:
    return [
        line.removeprefix("worktree ")
        for line in git(repo, "worktree", "list", "--porcelain").splitlines()
        if line.startswith("worktree ")
    ]


@pytest.fixture
def client(tmp_path, monkeypatch) -> Iterator[TestClient]:
    """A local-mode server configured by environment, as the CLI does."""
    for name, value in {
        "OH_CONVERSATION_RUNTIME": "local",
        "OH_CONVERSATIONS_PATH": str(tmp_path / "conversations"),
        "OH_CONVERSATION_WORKTREE_ROOT": str(tmp_path / "worktrees"),
        "OH_WORKSPACE_ROOT": str(tmp_path),
        "OH_PERSISTENCE_DIR": str(tmp_path / "persistence"),
        "OH_SECRET_KEY": "key",
    }.items():
        monkeypatch.setenv(name, value)
    with TestClient(create_app()) as client:
        yield client


def start(client: TestClient, repo: Path, worktree: bool = True) -> tuple[UUID, Path]:
    response = client.post(
        "/api/conversations",
        json={
            "agent": {"kind": "Agent", "llm": {"model": "test"}, "tools": []},
            "workspace": {"kind": "LocalWorkspace", "working_dir": str(repo)},
            "worktree": worktree,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return UUID(body["id"]), Path(body["workspace"]["working_dir"])


def delete(client: TestClient, conversation_id: UUID) -> None:
    response = client.delete(f"/api/conversations/{conversation_id}")
    assert response.status_code == 200, response.text


def test_delete_removes_the_worktree_and_keeps_the_branch(client, tmp_path):
    repo = make_repo(tmp_path / "repo")
    conversation_id, worktree = start(client, repo)
    assert worktree != repo and str(worktree) in worktrees(repo)
    (worktree / "agent.py").write_text("work")
    git(worktree, "add", "agent.py")
    git(worktree, "commit", "-qm", "agent work")
    (worktree / "node_modules" / "dep").mkdir(parents=True)

    delete(client, conversation_id)

    assert not worktree.exists()
    assert not (tmp_path / "worktrees" / str(conversation_id)).exists()
    assert worktrees(repo) == [str(repo.resolve())]
    branch = f"openhands/{conversation_id}"
    assert git(repo, "log", "-1", "--format=%s", branch) == "agent work"
    # The user's own checkout is untouched.
    assert git(repo, "status", "--porcelain") == ""
    assert git(repo, "branch", "--show-current") == "main"


def test_uncommitted_work_goes_with_the_conversation(client, tmp_path):
    repo = make_repo(tmp_path / "repo")
    conversation_id, worktree = start(client, repo)
    (worktree / "draft.py").write_text("not committed")
    (worktree / "README.md").write_text("edited, not committed")

    delete(client, conversation_id)

    # Only what the agent committed survives, on its branch.
    branch = f"openhands/{conversation_id}"
    assert git(repo, "show", f"{branch}:README.md") == "hi"
    assert "draft.py" not in git(repo, "ls-tree", "--name-only", branch)
    assert not worktree.exists()


def test_delete_succeeds_when_the_source_repository_is_gone(client, tmp_path):
    repo = make_repo(tmp_path / "repo")
    conversation_id, worktree = start(client, repo)
    subprocess.run(["rm", "-rf", str(repo)], check=True)

    delete(client, conversation_id)

    assert not worktree.exists()
    assert client.get(f"/api/conversations/{conversation_id}").status_code == 404


def test_a_link_in_place_of_the_worktree_dir_is_not_followed(client, tmp_path):
    repo = make_repo(tmp_path / "repo")
    conversation_id, _ = start(client, repo)
    conversation_dir = tmp_path / "worktrees" / str(conversation_id)
    subprocess.run(["rm", "-rf", str(conversation_dir)], check=True)
    precious = tmp_path / "precious"
    make_repo(precious / "checkout")
    conversation_dir.symlink_to(precious, target_is_directory=True)

    delete(client, conversation_id)

    assert (precious / "checkout" / "README.md").read_text() == "hi"
    assert git(precious / "checkout", "status", "--porcelain") == ""


def test_deleting_one_conversation_leaves_other_worktrees_alone(client, tmp_path):
    repo = make_repo(tmp_path / "repo")
    users_own = tmp_path / "users-own"
    git(repo, "worktree", "add", "-q", "-b", "feature", str(users_own))
    deleted, deleted_worktree = start(client, repo)
    kept, kept_worktree = start(client, repo)
    (kept_worktree / "wip.py").write_text("in progress")

    delete(client, deleted)

    assert not deleted_worktree.exists()
    assert (kept_worktree / "wip.py").read_text() == "in progress"
    assert sorted(worktrees(repo)) == sorted(
        str(p.resolve()) for p in (repo, users_own, kept_worktree)
    )
    assert client.get(f"/api/conversations/{kept}").status_code == 200


def test_a_conversation_without_a_worktree_leaves_the_repository_alone(
    client, tmp_path
):
    repo = make_repo(tmp_path / "repo")
    (repo / "local.txt").write_text("user's file")
    conversation_id, workspace = start(client, repo, worktree=False)
    assert workspace.resolve() == repo.resolve()

    delete(client, conversation_id)

    assert (repo / "local.txt").read_text() == "user's file"
    assert (repo / "README.md").read_text() == "hi"
    assert worktrees(repo) == [str(repo.resolve())]


def test_a_fork_keeps_the_shared_worktree_until_it_is_deleted(client, tmp_path):
    repo = make_repo(tmp_path / "repo")
    source, worktree = start(client, repo)
    response = client.post(f"/api/conversations/{source}/fork", json={})
    assert response.status_code == 201, response.text
    fork = UUID(response.json()["id"])
    assert Path(response.json()["workspace"]["working_dir"]) == worktree
    (worktree / "wip.py").write_text("in progress")

    delete(client, source)

    # The fork works in its source's worktree, so it survives the source.
    assert (worktree / "wip.py").read_text() == "in progress"
    assert str(worktree) in worktrees(repo)

    delete(client, fork)

    assert not worktree.exists()
    assert worktrees(repo) == [str(repo.resolve())]
    assert git(repo, "rev-parse", "--verify", f"openhands/{source}")


def test_a_worktree_conversation_is_served_from_inside_the_root(client, tmp_path):
    repo = make_repo(tmp_path / "repo")
    conversation_id, worktree = start(client, repo)
    assert worktree.is_relative_to(tmp_path / "worktrees")
    (worktree / "page.html").write_text("<p>hi</p>")

    response = client.get(f"/api/conversations/{conversation_id}/workspace/page.html")

    assert response.status_code == 200, response.text
    assert response.text == "<p>hi</p>"


def test_a_new_conversation_outside_the_root_is_refused(client, tmp_path):
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    outside.mkdir()
    for working_dir in (outside, tmp_path / "conversations", "/etc"):
        response = client.post(
            "/api/conversations",
            json={
                "agent": {"kind": "Agent", "llm": {"model": "test"}, "tools": []},
                "workspace": {
                    "kind": "LocalWorkspace",
                    "working_dir": str(working_dir),
                },
            },
        )
        assert response.status_code == 400, (working_dir, response.text)
    assert (
        "workspace root"
        in client.post(
            "/api/conversations",
            json={
                "agent": {"kind": "Agent", "llm": {"model": "test"}, "tools": []},
                "workspace": {"kind": "LocalWorkspace", "working_dir": str(outside)},
            },
        ).json()["detail"]
    )


def test_forks_and_children_are_not_checked_against_the_root(
    client, tmp_path, monkeypatch
):
    repo = make_repo(tmp_path / "repo")
    source, _ = start(client, repo, worktree=False)
    # The root moves away from the source's folder. New conversations there
    # are refused; its fork and child copy its folder and still start.
    elsewhere = FileAccessPolicy(root=(tmp_path / "elsewhere").resolve(), protected=())
    monkeypatch.setattr(
        FileAccessPolicy, "from_config", classmethod(lambda cls, *_: elsewhere)
    )
    refused = client.post(
        "/api/conversations",
        json={
            "agent": {"kind": "Agent", "llm": {"model": "test"}, "tools": []},
            "workspace": {"kind": "LocalWorkspace", "working_dir": str(repo)},
        },
    )
    assert refused.status_code == 400, refused.text
    fork = client.post(f"/api/conversations/{source}/fork", json={})
    assert fork.status_code == 201, fork.text
    child = client.post(
        f"/api/conversations/{source}/children",
        json={"task": "hi", "isolation": "shared"},
    )
    assert child.status_code == 201, child.text


def test_the_default_layout_keeps_worktrees_inside_the_root():
    config = Config()
    assert config.workspace_path.resolve().is_relative_to(
        config.workspace_root.resolve()
    )
    assert config.conversation_worktree_root.resolve().is_relative_to(
        config.workspace_root.resolve()
    )


def test_a_relative_worktree_root_lands_beside_the_project(tmp_path, monkeypatch):
    """The default ``workspace/worktrees`` is relative to the server, not to
    the repository git runs in."""
    monkeypatch.chdir(tmp_path)
    for name, value in {
        "OH_CONVERSATION_RUNTIME": "local",
        "OH_CONVERSATIONS_PATH": str(tmp_path / "conversations"),
        "OH_PERSISTENCE_DIR": str(tmp_path / "persistence"),
        "OH_SECRET_KEY": "key",
    }.items():
        monkeypatch.setenv(name, value)
    repo = make_repo(tmp_path / "workspace" / "project" / "repo")
    with TestClient(create_app()) as client:
        conversation_id, worktree = start(client, repo)
        (tmp_path / worktree / "page.html").write_text("<p>wt</p>")
        page = client.get(f"/api/conversations/{conversation_id}/workspace/page.html")

    expected = tmp_path / "workspace" / "worktrees" / str(conversation_id) / "repo"
    assert worktree == expected
    assert str(expected) in worktrees(repo)
    assert not (repo / "workspace").exists()
    assert page.status_code == 200, page.text
