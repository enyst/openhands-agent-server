"""Protected references travel through ordinary settings and profile APIs."""

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from openhands.agent_server.api import create_app
from openhands.agent_server.config import Config
from openhands.agent_server.local_secret_resolver import local_secret_resolution
from openhands.agent_server.persistence import ServerStores
from openhands.sdk.conversation.secret_registry import SecretRegistry
from openhands.sdk.llm import LLM
from openhands.sdk.secret import LookupSecret


GITHUB = "gate:v1:GITHUB_TOKEN:" + "a" * 43
OPENAI = "gate:v1:OPENAI_API_KEY:" + "b" * 43
CONNECTIONS = "/api/llm/provider-connections"
SECRETS = "/api/settings/secrets"


@pytest.fixture
def isolated(monkeypatch, tmp_path):
    monkeypatch.setenv("OH_PERSISTENCE_DIR", str(tmp_path))
    monkeypatch.delenv("OH_EGRESS_SOCKET", raising=False)
    config = Config(static_files_path=None, secret_key=SecretStr("fixture"))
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
