"""Contract checks adapted from the upstream verification CLI tests."""

import importlib.util
import json
import sys
import threading
from contextlib import contextmanager, suppress
from http import HTTPStatus
from pathlib import Path

import httpx
import pytest
from websockets.exceptions import ConnectionClosed
from websockets.sync.server import serve

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".agents/skills/verify-agent-server/scripts/control_agent_server.py"


def _load():
    spec = importlib.util.spec_from_file_location("control_agent_server", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["control_agent_server"] = module
    spec.loader.exec_module(module)
    return module


cas = _load()


@pytest.fixture
def api_server(monkeypatch, tmp_path):
    run = cas.Run(
        "http://127.0.0.1", "fixture-session-key", "fixture-revision", tmp_path
    )

    def get_info(request):
        return httpx.Response(
            200,
            json={
                "status": "ok",
                "uptime": 12,
                "items": [{"id": "first"}, {"id": "second"}],
                "echo_key": request.headers.get("X-Session-API-Key"),
            },
        )

    @contextmanager
    def server():
        with httpx.Client(
            base_url=run.url, transport=httpx.MockTransport(get_info)
        ) as client:
            yield run, client

    monkeypatch.setattr(cas, "local_server", server)
    return run


def test_api_checks_pass_and_fail_on_the_json_body(api_server, capsys):
    code = cas.main(
        [
            "api",
            "GET",
            "/server_info",
            "--check",
            "status",
            "eq",
            "ok",
            "--check",
            "uptime",
            "lt",
            "13",
            "--check",
            "items",
            "len-eq",
            "2",
            "--check",
            "missing.field",
            "missing",
        ]
    )
    assert code == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    code = cas.main(["api", "GET", "/server_info", "--check", "uptime", "gt", "13"])
    assert code == 1
    assert json.loads(capsys.readouterr().out)["checks"][0]["checks"][0]["ok"] is False


def test_session_key_never_reaches_output(api_server, capsys):
    assert (
        cas.main(["api", "GET", "/server_info", "--check", "echo_key", "exists"]) == 0
    )
    output = capsys.readouterr().out
    assert api_server.session_key not in output
    assert "<redacted>" in output


@pytest.mark.parametrize("refused", [True, False])
def test_ws_probe_distinguishes_handshake_failure_from_open(refused, tmp_path):
    def greet(ws):
        ws.send(json.dumps({"kind": "Greeting", "text": "hello"}))
        with suppress(ConnectionClosed):
            ws.recv(timeout=5)

    def handshake(connection, request):
        if refused:
            return connection.respond(HTTPStatus.SERVICE_UNAVAILABLE, "busy")
        return None

    with serve(greet, "127.0.0.1", 0, process_request=handshake) as server:
        worker = threading.Thread(target=server.serve_forever)
        worker.start()
        try:
            url = f"http://127.0.0.1:{server.socket.getsockname()[1]}"
            result = cas.ws_probe(
                cas.Run(url, "fixture", "revision", tmp_path), "/hello", "none"
            )
            assert result["open"] is (not refused)
            if refused:
                assert result["handshake_status"] == 503
                assert "close_code" not in result
        finally:
            server.shutdown()
            worker.join(timeout=5)
