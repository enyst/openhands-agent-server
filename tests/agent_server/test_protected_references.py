"""Protected references travel through ordinary settings and profile APIs."""

import re
import time
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from openhands.agent_server.api import create_app
from openhands.agent_server.config import Config
from openhands.agent_server.local_secret_resolver import local_secret_resolution
from openhands.agent_server.persistence import ServerStores
from openhands.sdk.conversation import LocalConversation
from openhands.sdk.conversation.secret_registry import SecretRegistry
from openhands.sdk.llm import LLM
from openhands.sdk.profiles.agent_profile import OpenHandsAgentProfile
from openhands.sdk.secret import LookupSecret, egress
from openhands.tools.terminal import TerminalAction
from openhands.tools.terminal.impl import TerminalExecutor


GITHUB = "gate:v1:GITHUB_TOKEN:" + "a" * 43
OPENAI = "gate:v1:OPENAI_API_KEY:" + "b" * 43
CONNECTIONS = "/api/llm/provider-connections"
SECRETS = "/api/settings/secrets"


@pytest.fixture
def isolated(monkeypatch, tmp_path):
    monkeypatch.setenv("OH_PERSISTENCE_DIR", str(tmp_path))
    monkeypatch.delenv("OH_EGRESS_SOCKET", raising=False)
    config = Config(
        static_files_path=None,
        preload_tools=False,
        enable_vscode=False,
        secret_key=SecretStr("fixture"),
    )
    return TestClient(create_app(config)), ServerStores.from_config(config)


def test_lookup_does_not_fall_through_to_http(isolated, monkeypatch, tmp_path):
    client, stores = isolated
    data = {"name": "GITHUB_TOKEN", "value": GITHUB}
    assert client.put(SECRETS, json=data).status_code == 200
    assert client.put(SECRETS, json={**data, "value": "ordinary"}).status_code == 422
    assert client.put(SECRETS, json={**data, "value": OPENAI}).status_code == 422
    denied = client.get(
        SECRETS + "/GITHUB_TOKEN", headers={"X-Expose-Secrets": "plaintext"}
    )
    assert denied.status_code == 422
    assert GITHUB not in denied.text
    stores.secrets.set_secret("OTHER", "ordinary")
    with local_secret_resolution(lambda: stores.secrets):
        assert LookupSecret(url=SECRETS + "/OTHER").get_value() == "ordinary"
        lookup = LookupSecret(url=SECRETS + "/GITHUB_TOKEN")
        with pytest.raises(ValueError, match="gate"):
            lookup.get_value()
        registry = SecretRegistry(secret_sources={"GITHUB_TOKEN": lookup})
        with pytest.raises(ValueError, match="gate"):
            registry.get_all_secrets_as_env_vars()
        assert registry.mask_secrets_in_output("ordinary output") == "ordinary output"
        monkeypatch.setenv("OH_EGRESS_SOCKET", str(tmp_path / "missing.sock"))
        with pytest.raises(ValueError, match="gate"):
            lookup.get_value()


def test_connection_scope_and_downgrade(isolated):
    client, stores = isolated
    payload = {"display_name": "fixture", "provider": "openai", "api_key": OPENAI}
    assert (
        client.post(
            CONNECTIONS, json={**payload, "base_url": "https://example.invalid"}
        ).status_code
        == 422
    )
    response = client.post(CONNECTIONS, json=payload)
    assert response.status_code == 201
    assert OPENAI not in response.text
    connection = response.json()["id"]
    assert re.fullmatch(r"ohgate1-[0-9a-f]{32}", connection)
    assert client.get(CONNECTIONS).json() == [response.json()]
    assert (
        client.patch(
            CONNECTIONS + "/" + connection, json={"api_key": OPENAI[:-1] + "c"}
        ).status_code
        == 200
    )
    direct = client.post(
        CONNECTIONS, json={**payload, "api_key": "ordinary", "display_name": "direct"}
    )
    assert re.fullmatch(r"[0-9a-f]{32}", direct.json()["id"])
    for change in (
        {"api_key": "ordinary"},
        {"api_key": GITHUB},
        {"provider": "custom"},
    ):
        assert (
            client.patch(CONNECTIONS + "/" + connection, json=change).status_code == 422
        )
    assert (
        client.post(
            "/api/profiles/scoped",
            json={
                "llm": {
                    "model": "openai/gpt-4o-mini",
                    "provider_connection_id": connection,
                    "api_mode": "chat",
                    "stream": False,
                }
            },
        ).status_code
        == 201
    )
    llm = stores.llm_profiles.load("scoped", cipher=stores.cipher)
    with pytest.raises(ValueError, match="gate"):
        llm.completion(messages=[])


def test_gate_rejects_file_credentials_and_invalid_references(isolated):
    client, stores = isolated
    data = {"name": "GITHUB_TOKEN", "value": GITHUB}
    assert client.put(SECRETS, json={**data, "value": "gate:v1:bad"}).status_code == 422
    stores.secrets.set_secret("GITHUB_TOKEN", GITHUB)
    with pytest.raises(ValueError, match="gate"):
        stores.secrets.load_versioned_secret("GITHUB_TOKEN")


@pytest.mark.parametrize(
    "override",
    [
        {"model": "openai/other"},
        {"stream": True},
        {"api_mode": "responses"},
        {"base_url": "https://example.invalid"},
        {"api_key": None},
    ],
)
async def test_protected_chat_rejects_unsupported_configuration(override):
    llm = LLM(
        model="openai/gpt-4o-mini",
        api_key=SecretStr(OPENAI),
        api_mode="chat",
        stream=False,
        provider_connection_id="ohgate1-fixture",
    )
    with pytest.raises(ValueError, match="gate"):
        await llm.model_copy(update=override).acompletion(messages=[])


def test_bulk_updates_cannot_replace_protected_values(isolated):
    _, stores = isolated
    stores.secrets.set_secret("GITHUB_TOKEN", GITHUB)
    saved = stores.secrets.load()
    assert saved
    saved.custom_secrets["GITHUB_TOKEN"] = saved.custom_secrets[
        "GITHUB_TOKEN"
    ].model_copy(update={"secret": SecretStr("ordinary")})
    with pytest.raises(ValueError, match="gate"):
        stores.secrets.save(saved)


async def test_profile_preflight_one_token(isolated, monkeypatch):
    client, _ = isolated
    calls = []

    async def respond(self, url, **kwargs):
        calls.append(kwargs)
        if url.endswith("/mint"):
            return httpx.Response(
                200, headers={"X-OpenHands-Gate": "1"}, text="ohs1_" + "a" * 43
            )
        return httpx.Response(403)

    monkeypatch.setenv("OH_EGRESS_SOCKET", "/tmp/unused")
    monkeypatch.setattr(httpx.AsyncClient, "post", respond)
    conn = client.post(
        CONNECTIONS,
        json={"display_name": "fixture", "provider": "openai", "api_key": OPENAI},
    ).json()["id"]
    result = client.post(
        "/api/profiles/scoped/validate",
        json={
            "llm": {
                "model": "openai/gpt-4o-mini",
                "provider_connection_id": conn,
                "api_mode": "chat",
                "stream": False,
            }
        },
    )
    assert not result.json()["valid"]
    chat = calls[-1]["json"]
    assert chat["max_completion_tokens"] == 1
    assert "max_tokens" not in chat


def test_first_turn_through_conversation_api(isolated, tmp_path, monkeypatch):
    client, stores = isolated
    calls = []

    async def respond(self, url, **kwargs):
        headers = {"X-OpenHands-Gate": "1"}
        if url == "http://gate/mint":
            assert kwargs["headers"]["Authorization"] == "Bearer " + OPENAI
            return httpx.Response(200, headers=headers, text="ohs1_" + "a" * 43)
        assert url == "http://gate/openai/v1/chat/completions"
        calls.append(kwargs["json"])
        return httpx.Response(
            200,
            headers=headers,
            json={
                "id": "chatcmpl-fixture",
                "object": "chat.completion",
                "created": 1,
                "model": "gpt-4o-mini",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "Fixture reply."},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 5,
                    "completion_tokens": 2,
                    "total_tokens": 7,
                },
            },
        )

    monkeypatch.setenv("OH_EGRESS_SOCKET", "/tmp/unused")
    monkeypatch.setattr(httpx.AsyncClient, "post", respond)
    # Skip unrelated host service discovery and browser/display probes.
    monkeypatch.setattr(
        "openhands.agent_server.api._cleanup_stale_tmux_sessions", lambda: None
    )
    monkeypatch.setattr(
        "openhands.agent_server.server_details_router.list_usable_tools", lambda: []
    )
    monkeypatch.setattr(
        "openhands.agent_server.launch.is_tool_usable", lambda *_: False
    )
    with client:
        conn = client.post(
            CONNECTIONS,
            json={"display_name": "test", "provider": "openai", "api_key": OPENAI},
        ).json()["id"]
        profile = {
            "llm": {
                "model": "openai/gpt-4o-mini",
                "provider_connection_id": conn,
                "api_mode": "chat",
                "stream": False,
            }
        }
        assert client.post("/api/profiles/scoped/validate", json=profile).json()[
            "valid"
        ]
        assert client.post("/api/profiles/scoped", json=profile).status_code == 201
        client.post("/api/profiles/scoped/activate").raise_for_status()
        agent = OpenHandsAgentProfile(
            name="test", revision=1, llm_profile_ref="scoped", tools=[]
        )
        stores.agent_profiles.save(agent)
        calls.clear()
        response = client.post(
            "/api/conversations",
            json={
                "agent_profile_id": str(agent.id),
                "workspace": {"working_dir": str(tmp_path)},
                "initial_message": {
                    "role": "user",
                    "content": [{"type": "text", "text": "Say hello."}],
                },
            },
        )
        assert response.status_code == 201, response.text
        url = "/api/conversations/" + response.json()["id"]
        state = None
        for _ in range(200):
            state = client.get(url).json()["execution_status"]
            if state in ("finished", "error", "waiting_for_user"):
                break
            time.sleep(0.05)
        assert state in ("finished", "waiting_for_user")
        assert calls and "Say hello." in str(calls[0]["messages"])
        assert not calls[0].get("stream")


def test_description_edit_and_deleted_scope(isolated):
    client, stores = isolated
    data = {"name": "GITHUB_TOKEN", "value": GITHUB}
    assert client.put(SECRETS, json=data).json()["scope"] == "gate:v1"
    keep = {"name": "GITHUB_TOKEN", "value": "gate:v1:keep", "description": "edited"}
    assert client.put(SECRETS, json=keep).status_code == 200
    listing = client.get(SECRETS)
    item = listing.json()["secrets"][0]
    assert item["description"] == "edited" and item["scope"] == "gate:v1"
    assert GITHUB not in listing.text
    assert stores.secrets.get_for_local_resolution("GITHUB_TOKEN") == GITHUB
    assert client.delete(SECRETS + "/GITHUB_TOKEN").is_success
    assert client.put(SECRETS, json=keep).status_code == 422
    lookup = LookupSecret(url=SECRETS + "/GITHUB_TOKEN", scope=item["scope"])
    with (
        local_secret_resolution(lambda: stores.secrets),
        pytest.raises(egress.GateError),
    ):
        lookup.get_value()


def test_unavailable_store_blocks_command(isolated, monkeypatch, tmp_path):
    client, stores = isolated
    store = stores.secrets
    store.set_secret("GITHUB_TOKEN", GITHUB)
    monkeypatch.setenv("OH_EGRESS_SOCKET", str(tmp_path / "missing.sock"))
    monkeypatch.setattr(type(store), "load", lambda *args, **kwargs: None)
    assert client.get(SECRETS).status_code == 422
    lookup = LookupSecret(url=SECRETS + "/GITHUB_TOKEN")
    registry = SecretRegistry(secret_sources={"GITHUB_TOKEN": lookup})
    conversation = Mock(spec=LocalConversation)
    conversation.state.secret_registry = registry
    executor = TerminalExecutor(working_dir=str(tmp_path), terminal_type="subprocess")
    try:
        with local_secret_resolution(lambda: store):
            execute = Mock()
            monkeypatch.setattr(executor.session, "execute", execute)
            result = executor(
                TerminalAction(command='test -n "$GITHUB_TOKEN"'),
                conversation=conversation,
            )
            assert result.is_error and "gate" in result.text
            execute.assert_not_called()
    finally:
        executor.close()


def test_host_grant_lifecycle(isolated, monkeypatch):
    client, stores = isolated
    name = "OH_HOST_REPORTS"
    ref = f"gate:v1:{name}:" + "c" * 43
    data = {"name": name, "value": ref}
    assert client.put(SECRETS, json=data).status_code == 200
    listing = client.get(SECRETS)
    assert listing.json()["secrets"][0]["scope"] == egress.SCOPE
    assert ref not in listing.text
    assert client.get(f"{SECRETS}/{name}").status_code == 422
    for other in ("OH_HOST_FEED", "GITHUB_TOKEN", "OPENAI_API_KEY"):
        assert client.put(SECRETS, json={**data, "name": other}).status_code == 422
    assert client.put(SECRETS, json={**data, "value": "normal"}).status_code == 422
    lookup = LookupSecret(url=f"{SECRETS}/{name}", scope=egress.SCOPE)
    with local_secret_resolution(lambda: stores.secrets):
        with pytest.raises(egress.GateError):
            lookup.get_value()
        lease = "ohs1_" + "d" * 43
        mint = Mock(return_value=lease)
        monkeypatch.setattr(egress, "mint", mint)
        registry = SecretRegistry(secret_sources={name: lookup})
        assert registry.get_secrets_as_env_vars("use $OH_HOST_REPORTS")[name] == lease
        mint.assert_called_with(ref, name)
        assert lease not in registry.mask_secrets_in_output(lease)
        assert client.delete(f"{SECRETS}/{name}").is_success
        with pytest.raises(egress.GateError):
            lookup.get_value()


@pytest.mark.parametrize("name", ["OH_HOST_", "OH_HOST_lower", "OH_HOST_" + "A" * 33])
def test_host_slot_syntax(name):
    with pytest.raises(egress.GateError):
        egress.check_reference(f"gate:v1:{name}:" + "b" * 43, name)
