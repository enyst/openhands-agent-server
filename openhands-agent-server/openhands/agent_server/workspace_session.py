"""Short-lived browser sessions for the workspace static-file routes.

Browsers cannot attach credential headers to ``<iframe src>`` or ``<img src>``
requests, so a caller that already holds a valid credential exchanges it for a
random token carried in an HttpOnly cookie. The token is only a lookup key into
this in-memory store: it is not derived from the caller's credential and is
honored by the workspace routes alone.
"""

import hashlib
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Final

from openhands.agent_server.auth import Principal


WORKSPACE_SESSION_TTL_SECONDS: Final = 60 * 60
WORKSPACE_SESSION_LIMIT: Final = 10_000


def _digest(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


@dataclass(frozen=True, slots=True)
class WorkspaceSession:
    token: str
    principal: Principal
    expires_at: float

    @property
    def max_age_seconds(self) -> int:
        return max(0, round(self.expires_at - time.time()))


class WorkspaceSessionStore:
    """Issued workspace sessions, keyed by the digest of their token.

    Each session remembers who minted it and never outlives that credential: a
    session minted with a token ends at the token's ``exp`` if that comes
    before the TTL. Sessions live as long as the process: a restart
    invalidates them and clients mint a new one. Only digests are held, so a
    memory dump does not yield usable cookies. At most ``limit`` sessions are
    kept; minting past it drops the oldest. Reads run in the threadpool (sync
    dependencies) while minting runs on the event loop, hence the lock.
    """

    def __init__(
        self,
        ttl_seconds: int = WORKSPACE_SESSION_TTL_SECONDS,
        limit: int = WORKSPACE_SESSION_LIMIT,
    ) -> None:
        self.ttl_seconds = ttl_seconds
        self.limit = limit
        self._sessions: dict[bytes, tuple[Principal, float]] = {}
        self._lock = threading.Lock()

    def create(self, principal: Principal) -> WorkspaceSession:
        token = secrets.token_urlsafe(32)
        expires_at = time.time() + self.ttl_seconds
        if principal.expires_at is not None:
            expires_at = min(expires_at, principal.expires_at)
        with self._lock:
            self._prune_expired()
            while len(self._sessions) >= self.limit:
                del self._sessions[next(iter(self._sessions))]
            self._sessions[_digest(token)] = (principal, expires_at)
        return WorkspaceSession(token, principal, expires_at)

    def lookup(self, token: str | None) -> Principal | None:
        """The principal that minted ``token``, or ``None`` if it is unknown
        or expired."""
        if not token:
            return None
        digest = _digest(token)
        with self._lock:
            entry = self._sessions.get(digest)
            if entry is None:
                return None
            principal, expires_at = entry
            if expires_at <= time.time():
                del self._sessions[digest]
                return None
            return principal

    def _prune_expired(self) -> None:
        now = time.time()
        expired = [d for d, (_, at) in self._sessions.items() if at <= now]
        for digest in expired:
            del self._sessions[digest]
