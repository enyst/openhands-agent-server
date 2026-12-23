"""Which role a request needs, and the log of every write that passes.

There are two roles and no owners: a reader may call every route that only
reads, a writer may call every route. :mod:`openhands.agent_server.auth`
decides who the caller is; this module decides whether that caller may do what
it asked.

Each endpoint declares that it only reads, next to its route::

    @router.get("/settings/secrets")
    @reads
    async def list_secrets(...): ...

An endpoint that does not say so writes, whatever its HTTP method: a new route
is closed to readers until someone marks it on purpose. So a ``GET`` that
returns a plaintext secret or a credential, reads any file on the host, or
acts with a stored third-party login is simply left unmarked, and a ``POST``
that only asks, such as a batch read, is marked. The declaration sits on the
endpoint function, not on a path, so it holds wherever the endpoint is
mounted (the conversation runtime routes reuse the same endpoints) and does
not depend on how FastAPI names an included route's path.

Any request carrying ``X-Expose-Secrets`` writes too, whatever its endpoint.
Docker runtime endpoints are never marked: a deployment with member sign-in
does not use Docker runtimes, so every route into one needs write access.
Every inbound WebSocket frame other than an auth frame writes.

Once member tokens are trusted (``auth_public_keys``), each write that passes
is appended as one JSON line to ``auth_log.jsonl`` in the state folder
(``OH_PERSISTENCE_DIR``, by default ``~/.openhands``),
with the credential kind, the token's subject and display name (its ``name``
claim, so a member's writes read by name), the method, route and path
parameters. A caller with no subject (a project tool on the internal
credential) may name the conversation it acts for in
``X-OpenHands-Conversation``; the line keeps it as ``conversation``. An agent
that posts for a person outside this server (a Slack bridge) names them in
``X-OpenHands-On-Behalf-Of``; the line keeps both, the agent as the caller and
the person as ``on_behalf_of``. A write whose line cannot be saved is refused,
so the log never misses one.
"""

import json
import logging
import os
import re
import stat
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Final
from urllib.parse import parse_qsl

from fastapi.routing import APIRoute, APIWebSocketRoute
from starlette.requests import HTTPConnection

from openhands.agent_server.auth import Principal, Role
from openhands.agent_server.config import Config
from openhands.sdk.conversation.types import ACTING_CONVERSATION_HEADER
from openhands.sdk.errors import Forbidden, Unavailable, Unprocessable
from openhands.sdk.event import MessageAuthor
from openhands.sdk.utils.path import get_user_persistence_dir


logger = logging.getLogger(__name__)

WEBSOCKET_METHOD: Final = "WS"

ON_BEHALF_OF_HEADER: Final = "X-OpenHands-On-Behalf-Of"
# An outside person's id names their platform (``slack:U123``), so it can never
# be a member's or a conversation's.
_OUTSIDE_PERSON_ID: Final = re.compile(r"(?!member:|conversation:)[a-z0-9]+:\S{1,200}")

# The endpoint objects themselves, not an attribute on them: functools.wraps
# copies attributes, so a wrapper around a marked endpoint would read too.
_READ_ENDPOINTS: Final[set[Callable[..., object]]] = set()


def reads[EndpointT: Callable[..., object]](endpoint: EndpointT) -> EndpointT:
    """Declare that ``endpoint`` only reads, so a reader may call it.

    Mark only endpoints that change nothing, spend nothing, and return no
    secret value or credential. Unmarked endpoints need write access.
    Marking one opens its routes to readers: add them to
    ``tests/agent_server/reader_routes.txt``.
    """
    _READ_ENDPOINTS.add(endpoint)
    return endpoint


def endpoint_role(endpoint: Callable[..., object]) -> Role:
    """The role ``endpoint`` declared: read if marked with :func:`reads`,
    otherwise write."""
    return Role.READ if endpoint in _READ_ENDPOINTS else Role.WRITE


def required_role(connection: HTTPConnection) -> Role:
    """The role this request needs (see the module docstring)."""
    if connection.scope["type"] == "websocket":
        return Role.WRITE
    if connection.headers.get("X-Expose-Secrets", "").strip():
        return Role.WRITE
    route = connection.scope.get("route")
    if not isinstance(route, APIRoute):
        return Role.WRITE
    return endpoint_role(route.endpoint)


def route_path(connection: HTTPConnection) -> str:
    """The template of the route serving this request, or its raw path.

    Only the write log uses it: roles never depend on a path.
    """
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
            conversation=acting_conversation(principal, connection),
        )
    except OSError as exc:
        logger.error("write_log_failed: %s", exc)
        raise Unavailable("The write could not be logged, so it was refused")


def with_on_behalf_of(principal: Principal, connection: HTTPConnection) -> Principal:
    """``principal``, with the outside person it says this request is for.

    The header is URL-encoded (``id=slack%3AU123&name=Dana``), so any name fits
    in it. Only agents may send it: everyone else posts as themselves.
    """
    value = connection.headers.get(ON_BEHALF_OF_HEADER)
    if value is None:
        return principal
    if not principal.is_agent:
        raise Forbidden("Only an agent may post on someone's behalf")
    fields = dict(parse_qsl(value))
    person_id, name = fields.get("id", ""), fields.get("name", "").strip()
    if not _OUTSIDE_PERSON_ID.fullmatch(person_id) or not 0 < len(name) <= 200:
        raise Unprocessable(
            f"{ON_BEHALF_OF_HEADER} needs an id such as slack:U123 and a name"
        )
    return replace(principal, on_behalf_of=MessageAuthor(id=person_id, name=name))


def acting_conversation(principal: Principal, connection: HTTPConnection) -> str | None:
    """The conversation a caller without a subject says it acts for.

    Only for attribution: a member's own subject always wins, and nothing
    decides access by it.
    """
    if principal.subject:
        return None
    value = connection.headers.get(ACTING_CONVERSATION_HEADER, "").strip()
    return value[:64] or None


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
    *,
    conversation: str | None = None,
) -> None:
    """Append one line for a write. Never holds bodies, queries or headers
    other than the acting conversation and the person an agent posts for."""
    entry: dict[str, object] = {
        "time": datetime.now(UTC).isoformat(timespec="milliseconds"),
        "credential": principal.kind.value,
        "subject": principal.subject,
        "name": principal.name,
        "method": method,
        "route": route,
        "params": {name: str(value) for name, value in params.items()},
    }
    if conversation:
        entry["conversation"] = conversation
    if principal.on_behalf_of:
        entry["on_behalf_of"] = principal.on_behalf_of.model_dump()
    line = json.dumps(entry, separators=(",", ":"))
    data = (line + "\n").encode()
    # O_APPEND: concurrent writers never interleave within a line. A short
    # write (disk full) is retried, and the next attempt raises.
    with open_write_log(path) as fd:
        while data:
            data = data[os.write(fd, data) :]
