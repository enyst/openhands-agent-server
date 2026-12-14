"""Which role a request needs, and the log of every write that passes.

There are two roles and no owners: a reader may call every route that only
reads, a writer may call every route. :mod:`openhands.agent_server.auth`
decides who the caller is; this module decides whether that caller may do what
it asked.

A route's role follows its HTTP method: ``GET`` and ``HEAD`` read, everything
else writes. The exceptions are listed below, by method and route path:

- :data:`READ_ROUTES`: requests that use a body to ask, and change nothing.
- :data:`WRITE_ROUTES`: ``GET`` routes that a reader must not call, because
  they return a plaintext secret or a credential, read any file on the host,
  or act with a stored third-party login.

Any request carrying ``X-Expose-Secrets`` writes too, whatever its route, and
so does every route into a Docker runtime: those are not classified, because
a deployment with member sign-in does not use Docker runtimes.
Every inbound WebSocket frame other than an auth frame writes.

Once member tokens are trusted (``auth_public_keys``), each write that passes
is appended as one JSON line to ``auth_log.jsonl`` in the state folder
(``OH_PERSISTENCE_DIR``, by default ``~/.openhands``),
with the credential kind, the token's subject and display name (its ``name``
claim, so a member's writes read by name), the method, route and path
parameters. A write whose line cannot be saved is refused, so the log never
misses one.
"""

import json
import logging
import os
import stat
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

from fastapi.routing import APIRoute, APIWebSocketRoute
from starlette.requests import HTTPConnection

from openhands.agent_server.auth import Principal, Role
from openhands.agent_server.config import Config
from openhands.sdk.errors import Forbidden, Unavailable
from openhands.sdk.utils.path import get_user_persistence_dir


logger = logging.getLogger(__name__)

WEBSOCKET_METHOD: Final = "WS"

_READ_METHODS: Final = frozenset({"GET", "HEAD"})
_DOCKER_RUNTIME_PACKAGE: Final = "openhands.agent_server.docker_runtime."

_RUNTIME: Final = "/api/conversations/{runtime_conversation_id}"

READ_ROUTES: Final[frozenset[tuple[str, str]]] = frozenset(
    {
        ("POST", "/api/conversations/{conversation_id}/events/batch"),
        # The workspace cookie keeps the role of the caller that minted it.
        ("POST", "/api/auth/workspace-session"),
        ("DELETE", "/api/auth/workspace-session"),
    }
)

WRITE_ROUTES: Final[frozenset[tuple[str, str]]] = frozenset(
    {
        # Any absolute path on the host.
        ("GET", "/api/file/download"),
        ("GET", "/api/file/archive"),
        ("GET", f"{_RUNTIME}/file/download"),
        ("GET", f"{_RUNTIME}/file/archive"),
        # Host folder names outside the workspace root; only the new
        # conversation and upload flows use it.
        ("GET", "/api/file/home"),
        ("GET", "/api/vscode/url"),
        ("GET", f"{_RUNTIME}/vscode/url"),
        ("GET", "/api/settings/secrets/{name}"),
        # Act with a stored Git token, marketplace token or ChatGPT login.
        ("GET", "/api/git/repositories/search"),
        ("GET", "/api/git/repositories/{owner}/{repo}/pull-requests/{number}"),
        ("GET", "/api/marketplaces/catalog"),
        ("GET", "/api/llm/subscription/openai/status"),
        # Carries the OAuth tokens and client secret the job obtained.
        ("GET", "/api/mcp/oauth/status/{job_id}"),
        # Reached only with an app backend session, which only a writer opens.
        *(
            (method, path)
            for method in ("GET", "HEAD")
            for path in (
                "/app-backends/{extension_name}",
                "/app-backends/{extension_name}/{path:path}",
            )
        ),
    }
)


def route_role(method: str, route_path: str) -> Role:
    """The role a request to ``route_path`` (the route's template, such as
    ``/api/conversations/{conversation_id}``) with ``method`` needs."""
    method = method.upper()
    if (method, route_path) in READ_ROUTES:
        return Role.READ
    if (method, route_path) in WRITE_ROUTES:
        return Role.WRITE
    return Role.READ if method in _READ_METHODS else Role.WRITE


def required_role(connection: HTTPConnection) -> Role:
    """The role this request needs (see the module docstring)."""
    if connection.scope["type"] == "websocket":
        return Role.WRITE
    if connection.headers.get("X-Expose-Secrets", "").strip():
        return Role.WRITE
    if _is_docker_runtime_route(connection):
        return Role.WRITE
    return route_role(connection.scope["method"], route_path(connection))


def _is_docker_runtime_route(connection: HTTPConnection) -> bool:
    """Docker runtimes are not classified for readers: with member sign-in
    they are not used, so every route into one needs write access."""
    route = connection.scope.get("route")
    return isinstance(route, APIRoute) and route.endpoint.__module__.startswith(
        _DOCKER_RUNTIME_PACKAGE
    )


def route_path(connection: HTTPConnection) -> str:
    """The full template of the route serving this request, or its raw path.

    Newer FastAPI versions give an included router's route without the
    prefixes it was included under (``/settings/secrets/{name}`` for
    ``/api/settings/secrets/{name}``), so the prefix is taken back from the
    request path, whichever version runs.
    """
    route = connection.scope.get("route")
    if not isinstance(route, APIRoute | APIWebSocketRoute):
        return connection.url.path
    params = {name: str(value) for name, value in connection.path_params.items()}
    tail = route.path_format.format(**params)
    path = connection.scope["path"].removeprefix(connection.scope.get("root_path", ""))
    prefix = path[: len(path) - len(tail)] if path.endswith(tail) else ""
    return prefix + route.path


def authorize(config: Config, principal: Principal, connection: HTTPConnection) -> None:
    """Refuse a request ``principal`` may not make; log it if it writes.

    For a WebSocket this checks one inbound frame, so call it per frame.
    """
    if required_role(connection) is Role.READ:
        return
    if principal.role is not Role.WRITE:
        raise Forbidden("This needs write access")
    if not config.auth_public_keys:
        return
    method = (
        WEBSOCKET_METHOD
        if connection.scope["type"] == "websocket"
        else connection.scope["method"]
    )
    try:
        append_write(
            auth_log_path(),
            principal,
            method,
            route_path(connection),
            connection.path_params,
        )
    except OSError as exc:
        logger.error("write_log_failed: %s", exc)
        raise Unavailable("The write could not be logged, so it was refused")


def auth_log_path() -> Path:
    return get_user_persistence_dir() / "auth_log.jsonl"


@contextmanager
def open_write_log(path: Path) -> Iterator[int]:
    """Open the regular audit file for append, creating it privately if needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    # A FIFO with no reader must not hang the server before fstat can check it.
    flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags, 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError("The write log must be a regular file")
        yield fd
    finally:
        os.close(fd)


def append_write(
    path: Path,
    principal: Principal,
    method: str,
    route: str,
    params: Mapping[str, object],
) -> None:
    """Append one line for a write. Never holds bodies, queries or headers."""
    line = json.dumps(
        {
            "time": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "credential": principal.kind.value,
            "subject": principal.subject,
            "name": principal.name,
            "method": method,
            "route": route,
            "params": {name: str(value) for name, value in params.items()},
        },
        separators=(",", ":"),
    )
    data = (line + "\n").encode()
    # O_APPEND: concurrent writers never interleave within a line. A short
    # write (disk full) is retried, and the next attempt raises.
    with open_write_log(path) as fd:
        while data:
            data = data[os.write(fd, data) :]
