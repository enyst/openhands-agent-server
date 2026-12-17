"""Ordinary status, initialization and static routes before worker initialization."""


import pytest
from fastapi import status
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from starlette.routing import Mount

from openhands.agent_server.api import create_app
from openhands.agent_server.config import Config


@pytest.fixture
def dormant_config(tmp_path, monkeypatch) -> Config:
    for key in ("OH_SESSION_API_KEYS_0", "SESSION_API_KEY", "OH_SECRET_KEY"):
        monkeypatch.delenv(key, raising=False)
    static_dir = tmp_path / "static"
    static_dir.mkdir()
    (static_dir / "index.html").write_text("<html></html>")
    return Config(
        deferred_init=True,
        conversations_path=tmp_path / "convs",
        bash_events_dir=tmp_path / "bash",
        static_files_path=static_dir,
    )


def test_open_while_dormant_paths_exist_and_answer(dormant_config):
    app = create_app(dormant_config)
    registered = {
        route.path for route in app.routes if isinstance(route, APIRoute | Mount)
    }
    served = ("/alive", "/health", "/ready", "/api/init", "/server_info")
    assert {*served, "/static"} <= registered

    with TestClient(app) as client:
        for path in (*served, "/static/index.html"):
            assert client.get(path).status_code == status.HTTP_200_OK
