"""Short-lived Bearer credentials for host-scoped Python workspace clients."""

from collections.abc import Callable, Generator

import httpx


BearerProvider = Callable[[], str]


def current_bearer(provider: BearerProvider) -> str:
    try:
        token = provider()
    except Exception:
        raise RuntimeError("Workspace credential provider failed") from None
    if not isinstance(token, str) or not token.strip():
        raise ValueError("Workspace credential provider returned an empty credential")
    return token


class WorkspaceBearerAuth(httpx.Auth):
    def __init__(self, host: str, provider: BearerProvider):
        self.host = httpx.URL(host)
        self.provider = provider

    def auth_flow(
        self, request: httpx.Request
    ) -> Generator[httpx.Request, httpx.Response]:
        target = request.url
        if (target.scheme, target.host, target.port) != (
            self.host.scheme,
            self.host.host,
            self.host.port,
        ):
            raise ValueError(
                "Workspace credential provider requires its configured origin"
            )
        root = self.host.path.rstrip("/")
        if target.path != root and not target.path.startswith(root + "/"):
            raise ValueError(
                "Workspace credential provider requires its configured path"
            )
        request.headers["Authorization"] = f"Bearer {current_bearer(self.provider)}"
        yield request
