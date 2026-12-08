"""Verify REST and WebSocket features of a temporary local OpenHands Agent Server."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import secrets
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any, NamedTuple

import httpx
from websockets.exceptions import ConnectionClosed, InvalidStatus, WebSocketException
from websockets.sync.client import connect

REPO_ROOT = Path(__file__).resolve().parents[4]
COUNT = "/api/conversations/count"
ROUTES = ("/", "/alive", "/health", "/ready", "/server_info", "/openapi.json", COUNT)


class Run(NamedTuple):
    url: str
    session_key: str
    revision: str
    root: Path


def free_port(host: str = "127.0.0.1") -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def dig(value: Any, path: str) -> Any:
    """Follow a dotted path (`items.0.id`) through dicts and lists."""
    current = value
    for part in [p for p in path.split(".") if p]:
        if isinstance(current, list) and part.lstrip("-").isdigit():
            index = int(part)
            if -len(current) <= index < len(current):
                current = current[index]
                continue
            return None
        if isinstance(current, dict) and part in current:
            current = current[part]
            continue
        return None
    return current


def ws_url(run: Run, path: str) -> str:
    return (
        run.url.replace("http://", "ws://", 1).replace("https://", "wss://", 1) + path
    )


def ws_probe(run: Run, path: str, auth: str) -> dict[str, Any]:
    """Open a socket, authenticate, and report whether it stayed open."""
    result: dict[str, Any] = {"path": path, "auth": auth}
    try:
        with connect(
            ws_url(run, path), open_timeout=5, close_timeout=2, proxy=None
        ) as ws:
            if auth != "none":
                key = run.session_key if auth == "first-frame" else "qa-wrong-key"
                ws.send(json.dumps({"type": "auth", "session_api_key": key}))
            try:
                ws.recv(timeout=1.5)
                result["open"] = True
            except TimeoutError:
                result["open"] = True
    except ConnectionClosed as exc:
        result["open"] = False
        result["close_code"] = exc.rcvd.code if exc.rcvd else None
    except InvalidStatus as exc:
        result["open"] = False
        result["handshake_status"] = exc.response.status_code
    except (OSError, WebSocketException) as exc:
        result["open"] = False
        result["error"] = f"{type(exc).__name__}: {exc}"
    return result


CHECK_OPS = (
    "eq",
    "ne",
    "lt",
    "le",
    "gt",
    "ge",
    "contains",
    "not-contains",
    "matches",
    "exists",
    "missing",
    "len-eq",
    "len-ge",
)


def _as_number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _as_text(value: Any) -> str:
    return value if isinstance(value, str) else json.dumps(value, default=str)


def evaluate_check(body: Any, spec: Sequence[str]) -> dict[str, Any]:
    """One `--check FIELD OP [VALUE]` assertion against a JSON body."""
    if len(spec) < 2 or spec[1] not in CHECK_OPS:
        raise ValueError(
            f"--check needs FIELD OP [VALUE] with OP in {', '.join(CHECK_OPS)}",
        )
    path, op = spec[0], spec[1]
    expected = spec[2] if len(spec) > 2 else ""
    actual = body if path in (".", "") else dig(body, path)
    present = actual is not None or path in (".", "")
    ok: bool
    if op == "exists":
        ok = present
    elif op == "missing":
        ok = not present
    elif op in ("eq", "ne"):
        same = _as_text(actual) == expected or (
            _as_number(actual) is not None
            and _as_number(actual) == _as_number(expected)
        )
        ok = same if op == "eq" else not same
    elif op in ("lt", "le", "gt", "ge"):
        a, b = _as_number(actual), _as_number(expected)
        ok = (
            a is not None
            and b is not None
            and {"lt": a < b, "le": a <= b, "gt": a > b, "ge": a >= b}[op]
        )
    elif op in ("contains", "not-contains"):
        if isinstance(actual, list):
            found = any(_as_text(item) == expected for item in actual) or any(
                expected in _as_text(item) for item in actual
            )
        else:
            found = actual is not None and expected in _as_text(actual)
        ok = found if op == "contains" else not found
    elif op == "matches":
        ok = actual is not None and re.search(expected, _as_text(actual)) is not None
    else:
        size = len(actual) if isinstance(actual, list | dict | str) else None
        target = _as_number(expected)
        ok = (
            size is not None
            and target is not None
            and (size == target if op == "len-eq" else size >= target)
        )
    shown = _as_text(actual)
    return {
        "check": " ".join(spec),
        "ok": ok,
        "actual": shown if len(shown) <= 200 else shown[:200] + "…",
    }


def check_api(
    client: httpx.Client,
    path: str,
    *,
    expect: int = 200,
    session_key: str | None = None,
    checks: Sequence[Sequence[str]] = (),
) -> dict[str, Any]:
    headers = {"X-Session-API-Key": session_key} if session_key else {}
    response = client.get(path, headers=headers)
    fields = [evaluate_check(response.json(), spec) for spec in checks]
    return {
        "path": path,
        "status": response.status_code,
        "expected_status": expect,
        "checks": fields,
        "ok": response.status_code == expect and all(field["ok"] for field in fields),
    }


def status_checks(client: httpx.Client, run: Run) -> list[dict[str, Any]]:
    results = [
        check_api(client, path, checks=[("status", "eq", status)])
        for path, status in (("/alive", "ok"), ("/health", "ok"), ("/ready", "ready"))
    ]
    info_checks = [
        ("build_git_sha", "eq", run.revision),
        ("conversation_runtime", "eq", "local"),
        ("version", "exists"),
        ("sdk_version", "exists"),
    ]
    results.append(check_api(client, "/server_info", checks=info_checks))
    results.append(check_api(client, "/", checks=[info_checks[0]]))
    results.append(
        check_api(
            client,
            "/openapi.json",
            checks=[
                (
                    "paths./api/conversations.post.operationId",
                    "matches",
                    "start_conversation",
                ),
                ("paths./api/conversations/{conversation_id}/pause", "exists"),
            ],
        )
    )
    results.append(check_api(client, COUNT, expect=401))
    results.append(check_api(client, COUNT, session_key=run.session_key))
    path = "/sockets/bash-events"
    accepted = ws_probe(run, path, "first-frame")
    results.append({**accepted, "ok": accepted["open"]})
    rejected = ws_probe(run, path, "bad")
    results.append({**rejected, "ok": rejected.get("close_code") == 4001})
    return results


def workspace_checks(client: httpx.Client, run: Run) -> list[dict[str, Any]]:
    route = "/api/workspaces"
    headers = {"X-Session-API-Key": run.session_key}
    empty = {"workspaces": [], "workspaceParents": []}
    store = run.root / "state/workspaces.json"
    initial = client.get(route, headers=headers)
    results = [
        {
            "feature": "F17.list-empty",
            "status": initial.status_code,
            "ok": initial.status_code == 200
            and initial.json() == empty
            and not store.exists(),
        }
    ]

    repo = run.root / "fixture-repo"
    plain = run.root / "fixture-directory"
    plain.mkdir()
    subprocess.run(
        ["git", "init", "--quiet", "--template=", str(repo)],
        check=True,
        env={"PATH": os.environ["PATH"], "HOME": str(run.root / "home")},
    )
    items = [
        {"id": str(path), "name": path.name, "path": str(path)}
        for path in (repo, plain)
    ]
    expected = {"workspaces": items, "workspaceParents": []}
    added = client.post(route, json={"workspaces": items}, headers=headers)
    listed = client.get(route, headers=headers)
    stored = json.loads(store.read_text()) if store.is_file() else {}
    results.append(
        {
            "feature": "F17.add-workspaces",
            "post_status": added.status_code,
            "get_status": listed.status_code,
            "ok": added.status_code == listed.status_code == 200
            and added.json() == listed.json() == expected
            and store.is_file()
            and stat.S_IMODE(store.stat().st_mode) == 0o600
            and stored == {"schema_version": 1, **expected},
        }
    )

    duplicate = {**items[0], "id": "second-id", "name": "second name"}
    repeated = client.post(
        route, headers=headers, json={"workspaces": [duplicate, duplicate]}
    )
    results.append(
        {
            "feature": "F17.idempotent-add",
            "status": repeated.status_code,
            "ok": repeated.status_code == 200 and repeated.json() == expected,
        }
    )

    removed = client.delete(route, headers=headers, params={"path": str(repo)})
    remaining = client.get(route, headers=headers)
    after = {"workspaces": [items[1]], "workspaceParents": []}
    stored = json.loads(store.read_text()) if store.is_file() else {}
    results.append(
        {
            "feature": "F17.delete-workspace",
            "delete_status": removed.status_code,
            "get_status": remaining.status_code,
            "ok": removed.status_code == remaining.status_code == 200
            and removed.json() == {"deleted": True}
            and remaining.json() == after
            and stored == {"schema_version": 1, **after},
        }
    )
    missing = client.delete(route, headers=headers, params={"path": str(repo)})
    results.append(
        {
            "feature": "F17.delete-not-found",
            "status": missing.status_code,
            "ok": missing.status_code == 404,
        }
    )
    return results


def file_checks(client: httpx.Client, run: Run) -> list[dict[str, Any]]:
    # The server runs in the run directory, so its default workspace is
    # ``workspace/project`` there; downloads only read inside a workspace.
    workspace = run.root / "workspace/project"
    target = workspace / "transfer/a/b/blob.bin"
    params = {"path": str(target)}
    headers = {"X-Session-API-Key": run.session_key}
    results = []
    for label, content in (
        ("initial upload", bytes(range(256)) * 280),
        ("overwrite", b"second version\n"),
    ):
        upload = client.post(
            "/api/file/upload",
            headers=headers,
            params=params,
            files={"file": (target.name, content, "application/octet-stream")},
        )
        download = client.get("/api/file/download", headers=headers, params=params)
        attachment = download.headers.get("content-disposition")
        results.append(
            {
                "feature": "F14.upload-download",
                "step": label,
                "upload_status": upload.status_code,
                "download_status": download.status_code,
                "downloaded_bytes": len(download.content),
                "ok": upload.status_code == download.status_code == 200
                and upload.json().get("success") is True
                and download.headers.get("content-type") == "application/octet-stream"
                and attachment == 'attachment; filename="blob.bin"'
                and target.is_file()
                and target.read_bytes() == download.content == content,
            }
        )
    results.extend(workspace_guard_checks(client, run, workspace))
    return results


def _get_file(
    client: httpx.Client, run: Run, path: Path | str, route: str = "download"
) -> httpx.Response:
    params = {"path": str(path)}
    if route == "archive":
        params["format"] = "tar.gz"
    return client.get(
        f"/api/file/{route}",
        headers={"X-Session-API-Key": run.session_key},
        params=params,
    )


def _guard_result(
    feature: str, step: str, response: httpx.Response, status: int, detail: str | None
) -> dict[str, Any]:
    body: Any = None
    with contextlib.suppress(ValueError):
        body = response.json()
    observed = body.get("detail") if isinstance(body, dict) else None
    return {
        "feature": feature,
        "step": step,
        "status": response.status_code,
        "detail": observed,
        "ok": response.status_code == status and (detail is None or observed == detail),
    }


def workspace_guard_checks(
    client: httpx.Client, run: Run, workspace: Path
) -> list[dict[str, Any]]:
    """Download and archive read only inside workspace roots."""
    outside_detail = "Path is outside the workspace"
    protected_detail = "Path is not available for download"
    headers = {"X-Session-API-Key": run.session_key}
    outside = run.root / "outside"
    outside.mkdir(exist_ok=True)
    (outside / "secret.txt").write_text("outside\n")
    sibling = Path(f"{workspace}-sibling")
    sibling.mkdir(exist_ok=True)
    (sibling / "x.txt").write_text("sibling\n")
    (workspace / "inside.txt").write_text("inside\n")
    links = {
        "symlink to an outside file": (
            workspace / "out-link.txt",
            outside / "secret.txt",
        ),
        "symlink to an outside directory": (workspace / "out-dir", outside),
        "symlink to /proc/self/environ": (
            workspace / "environ",
            Path("/proc/self/environ"),
        ),
    }
    for link, destination in links.values():
        link.symlink_to(destination)
    (workspace / "in-link.txt").symlink_to(workspace / "inside.txt")

    results = []
    refused = {
        "/proc/self/environ": "/proc/self/environ",
        "the server config file": run.root / "config.json",
        "an outside file": outside / "secret.txt",
        "a missing outside file": outside / "missing.txt",
        "dot-dot traversal": f"{workspace}/../../outside/secret.txt",
        "a sibling sharing the prefix": sibling / "x.txt",
        "symlink to an outside file": workspace / "out-link.txt",
        "symlink to an outside directory": workspace / "out-dir/secret.txt",
        "symlink to /proc/self/environ": workspace / "environ",
    }
    for step, path in refused.items():
        results.append(
            _guard_result(
                "F14.workspace-guard",
                f"download {step}",
                _get_file(client, run, path),
                403,
                outside_detail,
            )
        )
    inside = _get_file(client, run, workspace / "in-link.txt")
    results.append(
        {
            "feature": "F14.workspace-guard",
            "step": "download a symlink that stays inside",
            "status": inside.status_code,
            "ok": inside.status_code == 200 and inside.content == b"inside\n",
        }
    )
    for step, path in (
        ("an outside directory", outside),
        ("a symlinked outside directory", workspace / "out-dir"),
        ("/etc", "/etc"),
    ):
        results.append(
            _guard_result(
                "F14.workspace-guard",
                f"archive {step}",
                _get_file(client, run, path, "archive"),
                403,
                outside_detail,
            )
        )

    # A saved workspace is a root while it is saved.
    saved = run.root / "saved"
    saved.mkdir(exist_ok=True)
    (saved / "s.txt").write_text("saved\n")
    before = _get_file(client, run, saved / "s.txt")
    client.post(
        "/api/workspaces",
        headers=headers,
        json={"workspaces": [{"id": str(saved), "name": "saved", "path": str(saved)}]},
    )
    during = _get_file(client, run, saved / "s.txt")
    archived = _get_file(client, run, saved, "archive")
    client.delete("/api/workspaces", headers=headers, params={"path": str(saved)})
    after = _get_file(client, run, saved / "s.txt")
    results.append(
        {
            "feature": "F14.workspace-roots",
            "step": "save, read, archive and remove a workspace",
            "statuses": [
                before.status_code,
                during.status_code,
                archived.status_code,
                after.status_code,
            ],
            "ok": (before.status_code, during.status_code, archived.status_code)
            == (403, 200, 200)
            and during.content == b"saved\n"
            and after.status_code == 403,
        }
    )

    # Inside a root, the server's state and HOME credentials stay protected.
    home = run.root / "home"
    (home / ".ssh").mkdir(exist_ok=True)
    (home / ".ssh/id_qa").write_text("key\n")
    (home / "plain.txt").write_text("plain\n")
    state = run.root / "state"
    state.mkdir(exist_ok=True)
    (state / "qa-state.json").write_text("{}\n")
    client.post(
        "/api/workspaces",
        headers=headers,
        json={
            "workspaces": [
                {"id": str(home), "name": "home", "path": str(home)},
                {"id": str(state), "name": "state", "path": str(state)},
            ]
        },
    )
    try:
        for step, path in (
            ("~/.ssh in a saved HOME", home / ".ssh/id_qa"),
            ("the persistence directory", state / "qa-state.json"),
        ):
            results.append(
                _guard_result(
                    "F14.protected-paths",
                    f"download {step}",
                    _get_file(client, run, path),
                    403,
                    protected_detail,
                )
            )
        plain = _get_file(client, run, home / "plain.txt")
        results.append(
            {
                "feature": "F14.protected-paths",
                "step": "download an ordinary file in a saved HOME",
                "status": plain.status_code,
                "ok": plain.status_code == 200 and plain.content == b"plain\n",
            }
        )
        results.append(
            _guard_result(
                "F14.protected-paths",
                "archive a saved HOME that holds ~/.ssh",
                _get_file(client, run, home, "archive"),
                403,
                protected_detail,
            )
        )
    finally:
        for path in (home, state):
            client.delete(
                "/api/workspaces", headers=headers, params={"path": str(path)}
            )
    return results


SMOKE_CHECKS = {
    "status": status_checks,
    "workspaces": workspace_checks,
    "files": file_checks,
}


def stop_server(process: subprocess.Popen[bytes]) -> None:
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()


@contextmanager
def local_server() -> Iterator[tuple[Run, httpx.Client]]:
    revision = subprocess.check_output(
        ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], text=True
    ).strip()
    with tempfile.TemporaryDirectory(prefix="ohv-", dir="/tmp") as directory:
        root = Path(directory)
        home = root / "home"
        home.mkdir()
        config = root / "config.json"
        config.write_text(json.dumps({"enable_vscode": False, "preload_tools": False}))
        session_key = secrets.token_urlsafe(24)
        secret_key = secrets.token_urlsafe(32)
        run_id = "verify-" + secrets.token_hex(8)
        env = {
            "PATH": os.environ["PATH"],
            "HOME": str(home),
            "LANG": os.environ.get("LANG", "C.UTF-8"),
            "TMUX_TMPDIR": str(root),
            "TMPDIR": str(root),
            "PYTHONPATH": str(REPO_ROOT),
            "PYTHONDONTWRITEBYTECODE": "1",
            "OH_PERSISTENCE_DIR": str(root / "state"),
            "OH_SESSION_API_KEYS_0": session_key,
            "OH_SECRET_KEY": secret_key,
            "OH_TELEMETRY_EXPORTER": "none",
            "OPENHANDS_BUILD_GIT_SHA": revision,
            "OPENHANDS_BUILD_GIT_REF": run_id,
            "OPENHANDS_AGENT_SERVER_CONFIG_PATH": str(config),
            "LITELLM_LOCAL_MODEL_COST_MAP": "True",
            "DO_NOT_TRACK": "1",
        }
        source = subprocess.check_output(
            [
                sys.executable,
                "-c",
                "import importlib.util; print(importlib.util.find_spec('openhands.agent_server').origin)",
            ],
            cwd=root,
            env=env,
            text=True,
        ).strip()
        if Path(source).resolve() != REPO_ROOT / "openhands/agent_server/__init__.py":
            raise RuntimeError(
                f"Interpreter resolved the server outside this checkout: {source}"
            )

        port = free_port()
        run = Run(f"http://127.0.0.1:{port}", session_key, revision, root)
        log_path = root / "server.log"
        with (
            log_path.open("wb") as log,
            httpx.Client(base_url=run.url, timeout=10, trust_env=False) as client,
        ):
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "openhands.agent_server",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                ],
                cwd=root,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            try:
                deadline = time.monotonic() + 120
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        tail = log_path.read_text(errors="replace").splitlines()[-15:]
                        detail = (
                            "\n".join(tail)
                            .replace(session_key, "<redacted>")
                            .replace(secret_key, "<redacted>")
                        )
                        raise RuntimeError(f"Server exited during startup.\n{detail}")
                    try:
                        if client.get("/ready", timeout=2).status_code == 200:
                            identity = client.get("/server_info").json()
                            if identity.get("build_git_ref") != run_id:
                                raise RuntimeError(
                                    "The listener belongs to a different process."
                                )
                            break
                    except httpx.TransportError:
                        pass
                    time.sleep(0.25)
                else:
                    raise RuntimeError("Timed out waiting for /ready.")
                yield run, client
            finally:
                stop_server(process)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, prog="control-agent-server")
    commands = parser.add_subparsers(dest="command", required=True)
    smoke = commands.add_parser("smoke", help="Run the REST and WebSocket smoke suite.")
    smoke.add_argument(
        "--only", choices=SMOKE_CHECKS, help="Run a single feature family."
    )
    api = commands.add_parser(
        "api", help="Check one read-only route on a fresh server."
    )
    api.add_argument("method", choices=["GET"])
    api.add_argument("path", choices=ROUTES)
    api.add_argument("--expect", type=int, default=200)
    api.add_argument("--auth", choices=["none", "header"], default="header")
    api.add_argument("--check", action="append", nargs="+", default=[], metavar="TERM")
    args = parser.parse_args(argv)
    try:
        with local_server() as (run, client):
            if args.command == "smoke":
                selected = (
                    [SMOKE_CHECKS[args.only]] if args.only else SMOKE_CHECKS.values()
                )
                results = [row for probe in selected for row in probe(client, run)]
            else:
                results = [
                    check_api(
                        client,
                        args.path,
                        expect=args.expect,
                        session_key=run.session_key if args.auth == "header" else None,
                        checks=args.check,
                    )
                ]
            report = {
                "ok": all(row["ok"] for row in results),
                "revision": run.revision,
                "checks": results,
            }
        print(json.dumps(report, indent=2).replace(run.session_key, "<redacted>"))
        return 0 if report["ok"] else 1
    except (
        OSError,
        RuntimeError,
        subprocess.SubprocessError,
        ValueError,
        httpx.HTTPError,
    ) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1


if __name__ == "__main__":

    def interrupt(signum: int, frame: Any) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt)
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
