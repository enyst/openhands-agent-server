"""Agent keys (``ohk_…``) that a Canvas with member sign-in hands to agents.

Canvas swaps an agent key for a short-lived token on every request, reading it
from ``Authorization: Bearer``, also on a socket upgrade. It never reads a
socket frame, so clients send an agent key on the upgrade and in no frame. Any
other key is the server's own session key and keeps ``X-Session-API-Key`` and
first-frame socket auth.

This is the Python SDK's transport only (RemoteConversation, its socket client
and RemoteWorkspace). The TypeScript client has no such rule documented yet:
a TypeScript caller must send an agent key as ``Authorization: Bearer`` on
requests and socket upgrades itself, and never in a frame.
"""

from typing import Final


AGENT_KEY_PREFIX: Final = "ohk_"


def is_agent_key(api_key: str | None) -> bool:
    return bool(api_key and api_key.startswith(AGENT_KEY_PREFIX))


def api_key_headers(api_key: str | None) -> dict[str, str]:
    """The request header that carries ``api_key``."""
    if not api_key:
        return {}
    if is_agent_key(api_key):
        return {"Authorization": f"Bearer {api_key}"}
    return {"X-Session-API-Key": api_key}
