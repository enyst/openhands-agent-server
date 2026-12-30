import runpy
from pathlib import Path

import pytest


SKILL = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    ("environment", "available"),
    [
        ({}, False),
        ({"LLM_API_KEY": "fixture-key"}, False),
        ({"LLM_BASE_URL": "http://127.0.0.1:9"}, False),
        ({"DEEPSEEK_API_KEY": "fixture-key"}, True),
        ({"LLM_API_KEY": "fixture-key", "LLM_BASE_URL": "http://127.0.0.1:9"}, True),
    ],
)
def test_live_recipes_require_their_configured_deepseek_route(
    monkeypatch, environment, available
):
    for name in ("DEEPSEEK_API_KEY", "LLM_API_KEY", "LLM_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    for name, value in environment.items():
        monkeypatch.setenv(name, value)

    cli = runpy.run_path(str(SKILL / "scripts" / "control_agent_server.py"))
    capabilities = cli["machine_capabilities"]
    monkeypatch.setitem(
        capabilities.__globals__,
        "network_reachable",
        lambda _url: (False, "network disabled in test"),
    )
    machine = capabilities()
    bullets = cli["driving_bullets"](
        SKILL / "references" / "feature-map" / "F05-run-pause-interrupt.md"
    )
    blocked = cli["blocked_recipes"](bullets, machine)
    live_recipe = next(
        i for i, bullet in enumerate(bullets) if "F05.run-queued" in bullet.ids
    )
    idle_recipe = next(
        i for i, bullet in enumerate(bullets) if "F05.pause-idle" in bullet.ids
    )

    assert machine["deepseek"]["available"] is available
    assert blocked.get(live_recipe) == (None if available else ["deepseek"])
    assert idle_recipe not in blocked

    f03 = SKILL / "references" / "feature-map" / "F03-deferred-init.md"
    assert cli["family_needs"](f03) == ["git"]
    bullets = cli["driving_bullets"](f03)
    blocked = cli["blocked_recipes"](bullets, machine)
    child_recipe = next(
        i for i, bullet in enumerate(bullets) if "F03.init-child-launcher" in bullet.ids
    )
    direct_available = "DEEPSEEK_API_KEY" in environment
    assert machine["direct-deepseek"]["available"] is direct_available
    assert blocked == ({} if direct_available else {child_recipe: ["direct-deepseek"]})
