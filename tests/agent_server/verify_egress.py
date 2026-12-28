"""Run via the Experimental Node fixture with synthetic references on stdin."""

import asyncio
import json
import os
import re
import sys
import tempfile

import httpx
from fastapi.testclient import TestClient
from pydantic import SecretStr

from openhands.agent_server.api import create_app
from openhands.agent_server.config import Config
from openhands.agent_server.local_secret_resolver import local_secret_resolution
from openhands.agent_server.persistence import ServerStores
from openhands.sdk.agent import Agent
from openhands.sdk.conversation import LocalConversation
from openhands.sdk.conversation.secret_registry import SecretRegistry
from openhands.sdk.llm import Message, TextContent
from openhands.sdk.secret import LookupSecret
from openhands.tools.terminal import TerminalAction
from openhands.tools.terminal.impl import TerminalExecutor


def verify() -> None:
    data = json.load(sys.stdin)
    os.environ["OH_EGRESS_SOCKET"] = data["socket"]
    config = Config(static_files_path=None, secret_key=SecretStr("fixture"))
    client = TestClient(create_app(config))
    stores = ServerStores.from_config(config)
    secrets = "/api/settings/secrets"
    saved = client.put(secrets, json={"name": "GITHUB_TOKEN", "value": data["github"]})
    saved.raise_for_status()
    registry = SecretRegistry()
    registry.update_secrets(
        {"GITHUB_TOKEN": LookupSecret(url=secrets + "/GITHUB_TOKEN")}
    )
    with local_secret_resolution(lambda: stores.secrets):
        token = registry.get_secrets_as_env_vars("use $GITHUB_TOKEN")["GITHUB_TOKEN"]
        assert re.fullmatch("ohs1_[A-Za-z0-9_-]{43}", token)
        assert token not in registry.mask_secrets_in_output(token)
    with httpx.Client(
        transport=httpx.HTTPTransport(uds=data["socket"]), trust_env=False
    ) as gate:
        response = gate.get(
            "http://gate/github/user", headers={"Authorization": "Bearer " + token}
        )
        assert response.json() == {"login": "fixture"}

    conn = client.post(
        "/api/llm/provider-connections",
        json={
            "display_name": "fixture",
            "provider": "openai",
            "api_key": data["openai"],
        },
    )
    conn.raise_for_status()
    profile = {
        "model": "openai/gpt-4o-mini",
        "provider_connection_id": conn.json()["id"],
        "api_mode": "chat",
        "stream": False,
    }
    check = client.post("/api/profiles/scoped/validate", json={"llm": profile})
    assert check.json()["valid"]
    client.post("/api/profiles/scoped", json={"llm": profile}).raise_for_status()
    client.post("/api/profiles/scoped/activate").raise_for_status()
    llm = ServerStores.from_config(config).llm_profiles.load(
        "scoped", cipher=config.cipher
    )
    state = os.environ["OH_PERSISTENCE_DIR"]
    agent = Agent(llm=llm, tools=[])
    conversation = LocalConversation(
        agent=agent,
        workspace=state,
        persistence_dir=state,
        secrets=registry.secret_sources,
    )
    executor = TerminalExecutor(working_dir=state, terminal_type="subprocess")
    try:
        with local_secret_resolution(lambda: stores.secrets):
            action = TerminalAction(
                command=(
                    """printf 'Authorization: Bearer %s\\n' "$GITHUB_TOKEN" | """
                    """curl -q --noproxy '*' -fsS --unix-socket "$OH_EGRESS_SOCKET" """
                    """-H @- http://gate/github/user"""
                )
            )
            result = executor(action, conversation=conversation)
            assert result.exit_code == 0 and '"login":"fixture"' in result.text
            assert "ohs1_" not in result.text
            del os.environ["OH_EGRESS_SOCKET"]
            refused = executor(action, conversation=conversation)
            assert refused.is_error and "gate" in refused.text
            os.environ["OH_EGRESS_SOCKET"] = data["socket"]
    finally:
        executor.close()
        conversation.close()
    messages = [
        Message(role="system", content=[TextContent(text="Reply briefly.")]),
        Message(role="user", content=[TextContent(text="Hello")]),
    ]
    for result in (
        llm.completion(messages=messages),
        asyncio.run(llm.acompletion(messages=messages)),
    ):
        assert result.id == "chatcmpl-fixture"
    print("Settings, registry masking, GitHub GET and sync/async profile chat passed.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as state:
        os.environ["OH_PERSISTENCE_DIR"] = state
        verify()
