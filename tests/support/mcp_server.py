import asyncio
import logging
import socket
import threading
import time
from typing import Literal

import httpx
from fastmcp import FastMCP


logger = logging.getLogger(__name__)


MCPTransport = Literal["http", "streamable-http", "sse"]


def _find_free_port() -> int:
    """Find an available port on localhost."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("", 0))
        return s.getsockname()[1]


def _wait_for_port(port: int, timeout: float = 5.0, interval: float = 0.1) -> None:
    """Wait for a port to become available by polling with HTTP requests."""
    max_attempts = int(timeout / interval)
    for _ in range(max_attempts):
        try:
            # Try HTTP request since MCP servers use HTTP
            with httpx.Client(timeout=interval) as client:
                client.get(f"http://127.0.0.1:{port}/")
                return
        except httpx.ConnectError:
            pass
        except (httpx.TimeoutException, httpx.HTTPStatusError):
            # Any response (even errors) means server is up
            return
        except Exception:
            # Any other response means server is up
            return
        time.sleep(interval)
    raise RuntimeError(f"Server failed to start on port {port} within {timeout}s")


class MCPTestServer:
    """Helper class to manage MCP test servers for testing."""

    def __init__(self, name: str = "test-server"):
        self.mcp = FastMCP(name)
        self.port: int | None = None
        self._server_thread: threading.Thread | None = None

    def add_tool(self, func):
        """Add a tool to the server."""
        return self.mcp.tool()(func)

    def start(self, transport: MCPTransport = "http") -> int:
        """Start the server and return the port."""
        self.port = _find_free_port()
        path = "/sse" if transport == "sse" else "/mcp"
        startup_error: list[Exception] = []

        async def run_server():
            assert self.port is not None
            await self.mcp.run_http_async(
                host="127.0.0.1",
                port=self.port,
                transport=transport,
                show_banner=False,
                path=path,
            )

        def server_thread_target():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(run_server())
            except Exception as e:
                logger.error(f"MCP test server failed: {e}")
                startup_error.append(e)
            finally:
                loop.close()

        self._server_thread = threading.Thread(target=server_thread_target, daemon=True)
        self._server_thread.start()

        # Wait for server to be ready by polling the port
        _wait_for_port(self.port)

        # Check if server thread failed during startup
        if startup_error:
            raise startup_error[0]

        return self.port

    def stop(self):
        """Stop the server and clean up resources."""
        if self._server_thread is not None:
            # Daemon thread will clean up automatically when process exits
            self._server_thread = None
        self.port = None
