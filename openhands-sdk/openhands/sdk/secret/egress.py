"""Client for the front user's explicit Unix-socket credential gate."""

import os
import re
from typing import Any

import httpx

from openhands.sdk.errors import Unprocessable


SCOPE = "gate:v1"
SLOTS = ("GITHUB_TOKEN", "OPENAI_API_KEY")
CONNECTION_PREFIX = "ohgate1-"
_CHAT = "http://gate/openai/v1/chat/completions"
_MINT = "http://gate/mint"


class GateError(Unprocessable):
    """Terminal failure. Never retry through a different credential source."""


def protected(value: str | None) -> bool:
    return bool(value and value.startswith("gate:v1:"))


def supports_slot(name: str) -> bool:
    """Recognize host grant names. Only the trusted gate can issue a lease."""
    return name in SLOTS or bool(re.fullmatch(r"OH_HOST_[A-Z][A-Z0-9_]{0,31}", name))


def check_reference(value: str | None, name: str) -> None:
    if not supports_slot(name) or not re.fullmatch(
        rf"gate:v1:{name}:[A-Za-z0-9_-]{{43}}", value or ""
    ):
        raise GateError("Invalid gate reference for this credential.")


def _socket() -> str:
    path = os.environ.get("OH_EGRESS_SOCKET", "")
    if not path.startswith("/") or "\x00" in path:
        raise GateError("Protected credentials require a local gate socket.")
    return path


def _auth(value: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {value}"}


def _check(response: httpx.Response) -> httpx.Response:
    if response.status_code != 200 or response.headers.get("X-OpenHands-Gate") != "1":
        raise GateError(
            "Credential gate refused the request. Check scope and registration."
        )
    return response


def is_lease(value: str | None) -> bool:
    return bool(re.fullmatch(r"ohs1_[A-Za-z0-9_-]{43}", value or ""))


def _token(response: httpx.Response) -> str:
    value = _check(response).text
    if not is_lease(value):
        raise GateError("Invalid gate response.")
    return value


def mint(reference: str, name: str) -> str:
    check_reference(reference, name)
    try:
        with httpx.Client(
            transport=httpx.HTTPTransport(uds=_socket(), trust_env=False),
            trust_env=False,
        ) as client:
            return _token(client.post(_MINT, headers=_auth(reference)))
    except (httpx.HTTPError, OSError) as exc:
        raise GateError("Credential gate unavailable.") from exc


def _body(messages: list[dict[str, Any]], kwargs: dict[str, Any]) -> dict[str, Any]:
    allowed = {
        "tools",
        "tool_choice",
        "temperature",
        "top_p",
        "stop",
        "max_tokens",
        "max_completion_tokens",
        "response_format",
        "parallel_tool_calls",
    }
    options = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
    if "max_tokens" in options:
        options["max_completion_tokens"] = options.pop("max_tokens")
    return {"model": "gpt-4o-mini", "messages": messages, **options}


def chat(
    reference: str,
    messages: list[dict[str, Any]],
    kwargs: dict[str, Any],
    request_timeout: int | None,
) -> dict[str, Any]:
    token = mint(reference, "OPENAI_API_KEY")
    try:
        with httpx.Client(
            transport=httpx.HTTPTransport(uds=_socket(), trust_env=False),
            trust_env=False,
            timeout=request_timeout or 90,
        ) as client:
            return _check(
                client.post(_CHAT, headers=_auth(token), json=_body(messages, kwargs))
            ).json()
    except (httpx.HTTPError, OSError) as exc:
        raise GateError("Credential gate unavailable.") from exc


async def achat(
    reference: str,
    messages: list[dict[str, Any]],
    kwargs: dict[str, Any],
    request_timeout: int | None,
) -> dict[str, Any]:
    check_reference(reference, "OPENAI_API_KEY")
    try:
        async with httpx.AsyncClient(
            transport=httpx.AsyncHTTPTransport(uds=_socket(), trust_env=False),
            trust_env=False,
            timeout=request_timeout or 90,
        ) as client:
            token = _token(
                await client.post(_MINT, headers=_auth(reference), timeout=5)
            )
            return _check(
                await client.post(
                    _CHAT, headers=_auth(token), json=_body(messages, kwargs)
                )
            ).json()
    except (httpx.HTTPError, OSError) as exc:
        raise GateError("Credential gate unavailable.") from exc
