"""Tests for the OpenHands kinds read from a marketplace repository."""

import json
from pathlib import Path
from typing import Any

import pytest

from openhands.agent_server.marketplaces_catalog import CATALOG_READERS
from openhands.sdk.marketplace import MarketplaceRegistration
from openhands.sdk.marketplace.catalog import (
    MarketplaceCatalog,
    read_catalog,
)


def _write(path: Path, content: str | dict | list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content if isinstance(content, str) else json.dumps(content))


# Where OpenHands/extensions keeps the OpenHands kinds.
EXTENSIONS_CATALOGS = {
    "mcp": "integrations/catalog/*.json",
    "app": "apps/catalog.json",
    "automation": "automations/catalog/*/manifest.json",
}


def _declare(root: Path) -> None:
    _write(
        root / ".plugin" / "marketplace.json",
        {"name": "m", "owner": {"name": "M"}, "catalogs": EXTENSIONS_CATALOGS},
    )


def _read(root: Path) -> MarketplaceCatalog:
    registration = MarketplaceRegistration(name="m", source=str(root))
    return read_catalog(registration, root, readers=CATALOG_READERS)


def _by_id(catalog: MarketplaceCatalog) -> dict[str, Any]:
    return {entry.id: entry for entry in catalog.entries}


# -- MCP servers --------------------------------------------------------------


@pytest.mark.parametrize(
    ("options", "runs_code"),
    [
        ([], False),
        ([{"transport": {"kind": "shttp", "url": "https://x"}}], False),
        ([{"transport": {"kind": "stdio", "command": "uvx"}}], True),
        ([{"transport": {"kind": "shttp"}}, {"transport": {"kind": "stdio"}}], True),
        # Wrongly shaped options are ignored, never raised.
        (5, False),
        ("stdio", False),
        ([5, None], False),
        ([{"transport": "stdio"}], False),
        ([{"transport": None}], False),
    ],
)
def test_mcp_runs_code_only_with_a_stdio_option(
    tmp_path: Path, options, runs_code
) -> None:
    root = tmp_path / "repo"
    _declare(root)
    _write(
        root / "integrations" / "catalog" / "x.json",
        {"id": "x", "connectionOptions": options},
    )

    catalog = _read(root)

    assert catalog.errors == []
    assert _by_id(catalog)["mcp:x@m"].runs_code is runs_code


def test_mcp_text_fields(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    _declare(root)
    _write(
        root / "integrations" / "catalog" / "x.json",
        {
            "id": "x",
            "name": "X Server",
            "description": "Does X",
            "categories": ["dev", 5, ""],
            "keywords": ["dev", "x"],
        },
    )

    entry = _by_id(_read(root))["mcp:x@m"]

    assert (entry.title, entry.description, entry.tags) == (
        "X Server",
        "Does X",
        ["dev", "x"],
    )
    assert entry.manifest is not None and entry.manifest["name"] == "X Server"


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("{not json", "Cannot read JSON"),
        ('"text"', "Expected a JSON object"),
        ({"name": "No id"}, "Missing 'id'"),
        ({"id": ""}, "Missing 'id'"),
        ({"id": 5}, "Missing 'id'"),
    ],
)
def test_bad_integration_files_are_errors_and_others_still_load(
    tmp_path: Path, content, message
) -> None:
    root = tmp_path / "repo"
    _declare(root)
    _write(root / "integrations" / "catalog" / "bad.json", content)
    _write(root / "integrations" / "catalog" / "good.json", {"id": "good"})

    catalog = _read(root)

    assert [e.id for e in catalog.entries] == ["mcp:good@m"]
    (error,) = catalog.errors
    assert (error.kind, error.entry) == ("mcp", "integrations/catalog/bad.json")
    assert message in error.message


# -- Apps ---------------------------------------------------------------------


def test_apps_run_code_and_only_true_beta_is_a_tag(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    _declare(root)
    _write(
        root / "apps" / "catalog.json",
        [
            {"id": "a", "source": "./apps/a", "beta": True},
            {"id": "b", "source": "./apps/b", "beta": "yes"},
            {"id": "c", "source": "./apps/c"},
        ],
    )

    entries = _by_id(_read(root))

    assert [(e.tags, e.runs_code) for e in entries.values()] == [
        (["beta"], True),
        ([], True),
        ([], True),
    ]


# -- automation templates -----------------------------------------------------


@pytest.mark.parametrize(
    ("requires", "expected"),
    [
        ({"integrations": {"github": {}, "slack": {}}}, ["github", "slack"]),
        (
            {
                "integrations": {"github": {}},
                "builtInIntegrations": ["gitlab", "github"],
            },
            ["github", "gitlab"],
        ),
        # Wrongly shaped requirements are ignored, never raised.
        (["github"], []),
        ("github", []),
        ({"integrations": ["github"]}, []),
        ({"builtInIntegrations": "gitlab"}, []),
    ],
)
def test_template_requirements(tmp_path: Path, requires, expected) -> None:
    root = tmp_path / "repo"
    _declare(root)
    _write(
        root / "automations" / "catalog" / "t" / "manifest.json",
        {"id": "t", "requires": requires, "category": "ops"},
    )

    catalog = _read(root)

    assert catalog.errors == []
    entry = _by_id(catalog)["automation:t@m"]
    assert (entry.requires, entry.runs_code, entry.tags) == (expected, True, ["ops"])


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("{not json", "Cannot read JSON"),
        ('"text"', "Expected a JSON object"),
        ({}, "Missing 'id'"),
    ],
)
def test_bad_template_manifests_are_errors(tmp_path: Path, content, message) -> None:
    root = tmp_path / "repo"
    _declare(root)
    _write(root / "automations" / "catalog" / "bad" / "manifest.json", content)
    (root / "automations" / "catalog" / "no-manifest").mkdir(parents=True)

    catalog = _read(root)

    assert catalog.entries == []
    (error,) = catalog.errors
    assert (error.kind, error.entry) == (
        "automation",
        "automations/catalog/bad/manifest.json",
    )
    assert message in error.message
