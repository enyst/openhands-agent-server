from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from openhands.sdk.workspace.remote.async_remote_workspace import AsyncRemoteWorkspace
from openhands.sdk.workspace.remote.base import RemoteWorkspace
from openhands.sdk.workspace.workspace import Workspace


@pytest.fixture
def server() -> Iterator[tuple[str, list[tuple[str, str | None]]]]:
    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            received.append((self.path, self.headers.get("Authorization")))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"version":"fixture"}')

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as http:
        thread = Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{http.server_port}", received
        finally:
            http.shutdown()
            thread.join()


def test_remote_workspace_refreshes_on_each_request(server):
    host, received = server
    credentials = iter(["fixture-one", "fixture-two"])
    ws = Workspace(host=host, bearer_provider=credentials.__next__)
    assert isinstance(ws, RemoteWorkspace)
    try:
        assert ws.get_server_info() == ws.get_server_info() == {"version": "fixture"}
        assert received == [
            ("/server_info", "Bearer fixture-one"),
            ("/server_info", "Bearer fixture-two"),
        ]
        assert "bearer_provider" not in ws.model_dump()
        with pytest.raises(ValueError, match="Deferred secret lookups"):
            ws.get_secrets()
    finally:
        ws.reset_client()


@pytest.mark.asyncio
async def test_async_workspace_refreshes_on_each_request(server):
    host, received = server
    credentials = iter(["fixture-one", "fixture-two"])
    ws = AsyncRemoteWorkspace(
        host=host, working_dir="workspace", bearer_provider=credentials.__next__
    )
    try:
        await ws.get_server_info()
        await ws.get_server_info()
        assert received == [
            ("/server_info", "Bearer fixture-one"),
            ("/server_info", "Bearer fixture-two"),
        ]
    finally:
        await ws.reset_client()
