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

Any request carrying ``X-Expose-Secrets`` writes too, whatever its route.
Every inbound WebSocket frame other than an auth frame writes.

Each write that passes is appended as one JSON line to ``write_log_path``. A
write whose line cannot be saved is refused, so the log never misses one.
"""

import json
import logging
import os
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

from fastapi.routing import APIRoute, APIWebSocketRoute
from starlette.requests import HTTPConnection

from openhands.agent_server.auth import Principal, Role
from openhands.agent_server.config import Config
from openhands.sdk.errors import Forbidden, Unavailable


logger = logging.getLogger(__name__)

WEBSOCKET_METHOD: Final = "WS"

_READ_METHODS: Final = frozenset({"GET", "HEAD"})

_RUNTIME: Final = "/api/conversations/{runtime_conversation_id}"

READ_ROUTES: Final[frozenset[tuple[str, str]]] = frozenset(
    {
        ("POST", "/api/conversations/{conversation_id}/events/batch"),
        ("POST", "/api/skills"),
        ("POST", "/api/plugins"),
        ("POST", "/api/sub-agents"),
        ("POST", "/api/hooks"),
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


def _template_pattern(template: str) -> re.Pattern[str]:
    parts = re.split(r"(\{[^}]+\})", template)
    regex = "".join(
        (".+" if part.endswith(":path}") else "[^/]+")
        if part.startswith("{")
        else re.escape(part)
        for part in parts
    )
    # Any prefix: a proxy may mount these paths under its own (``/_docker``).
    return re.compile(f".*{regex}")


_WRITE_PATTERNS: Final = tuple(
    (method, _template_pattern(path)) for method, path in WRITE_ROUTES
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
    method = connection.scope["method"].upper()
    # Catch-all proxies (a Docker runtime's ``{tail:path}``) hide the real
    # route in their template, so the concrete path is checked too.
    path = connection.url.path
    if any(m == method and p.fullmatch(path) for m, p in _WRITE_PATTERNS):
        return Role.WRITE
    return route_role(method, route_path(connection))


def route_path(connection: HTTPConnection) -> str:
    """The template of the route serving this request, or its raw path."""
    route = connection.scope.get("route")
    if isinstance(route, APIRoute | APIWebSocketRoute):
        return route.path
    return connection.url.path


def authorize(config: Config, principal: Principal, connection: HTTPConnection) -> None:
    """Refuse a request ``principal`` may not make; log it if it writes.

    For a WebSocket this checks one inbound frame, so call it per frame.
    """
    if required_role(connection) is Role.READ:
        return
    if principal.role is not Role.WRITE:
        raise Forbidden("This needs write access")
    if config.write_log_path is None:
        return
    method = (
        WEBSOCKET_METHOD
        if connection.scope["type"] == "websocket"
        else connection.scope["method"]
    )
    try:
        append_write(
            config.write_log_path,
            principal,
            method,
            route_path(connection),
            connection.path_params,
        )
    except OSError as exc:
        logger.error("write_log_failed: %s", exc)
        raise Unavailable("The write could not be logged, so it was refused")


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
            "method": method,
            "route": route,
            "params": {name: str(value) for name, value in params.items()},
        },
        separators=(",", ":"),
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (line + "\n").encode()
    # O_APPEND: concurrent writers never interleave within a line. A short
    # write (disk full) is retried, and the next attempt raises.
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        while data:
            data = data[os.write(fd, data) :]
    finally:
        os.close(fd)
