"""Common test fixtures and utilities."""

import os
import re
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import pytest_forked
from pytest_forked import serialize_report

from openhands.sdk.skills.skill import (
    PUBLIC_CATALOG_ENABLED_ENV,
    PUBLIC_SKILLS_ENABLED_ENV,
    PUBLIC_SKILLS_PATH_ENV,
    _invalidate_public_skills_cache,
)


# Settings that point an agent server at, or authenticate it to, a live
# deployment. A run inside an OpenHands sandbox inherits them from the sandbox.
_LIVE_DEPLOYMENT_ENV = re.compile(
    r"SESSION_API_KEY|OH_SESSION_API_KEYS_\d+|OH_WEBHOOKS(_\w+)?"
    r"|OH_CONVERSATIONS_PATH|OH_BASH_EVENTS_DIR|OH_INTERNAL_SERVER_URL"
    r"|OH_LLM_API_KEY_REFRESH_\w+"
)


def _serialize_forked_report(report: pytest.TestReport) -> dict[str, object]:
    data = serialize_report(report)
    # pytest 9.2 stores a NodeId in _id, which marshal cannot serialize.
    data["nodeid"] = report.nodeid
    data.pop("_id", None)
    return data


def pytest_configure(config: pytest.Config) -> None:
    pytest_forked.serialize_report = _serialize_forked_report
    # Before collection: some modules read the agent-server config at import.
    for name in [n for n in os.environ if _LIVE_DEPLOYMENT_ENV.fullmatch(n)]:
        del os.environ[name]


@pytest.fixture
def public_repo(tmp_path, monkeypatch):
    """Point the default public skills source at a local `github` + `public-only`
    repository, with both public-extension switches unset."""
    for name in ("github", "public-only"):
        skill_dir = tmp_path / "public" / "skills" / name
        skill_dir.mkdir(parents=True)
        (skill_dir / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: {name}\n---\nPUBLIC-{name}\n"
        )
    monkeypatch.setenv(PUBLIC_SKILLS_PATH_ENV, str(tmp_path / "public"))
    monkeypatch.delenv(PUBLIC_SKILLS_ENABLED_ENV, raising=False)
    monkeypatch.delenv(PUBLIC_CATALOG_ENABLED_ENV, raising=False)
    _invalidate_public_skills_cache()
    yield tmp_path / "public"
    _invalidate_public_skills_cache()


@pytest.fixture
def no_locale_env(monkeypatch):
    """Unset what tmux reads to choose UTF-8 output, and restore it afterwards.

    setenv before delenv makes monkeypatch record each original, so a value the
    code under test sets is removed too.
    """
    for name in ("LC_ALL", "LC_CTYPE", "LANG", "TMUX"):
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)


@pytest.fixture(autouse=True)
def suppress_logging(monkeypatch):
    """Suppress logging during tests to reduce noise."""
    mock_logger = MagicMock()
    monkeypatch.setattr("openhands.sdk.llm.llm.logger", mock_logger)


@pytest.fixture(autouse=True)
def restore_observability_latch():
    """Keep one test's tracing setup from changing how every later test behaves.

    ``should_enable_observability`` caches ``True`` in a module global that is
    never re-checked, and ``Laminar.shutdown()`` does not clear it. A test that
    brings lmnr up therefore leaves every later ``@observe`` building its real
    wrapper on first call — which silently breaks tests that trigger that lazy
    build themselves, and only when they share an xdist worker.
    """
    from openhands.sdk.observability import laminar

    previous = laminar._observability_enabled
    try:
        yield
    finally:
        laminar._observability_enabled = previous


@pytest.fixture
def sdk_workspace(monkeypatch):
    """Run upstream packaging checks inside the matching four-package workspace."""
    location = os.environ.get("OPENHANDS_SDK_WORKSPACE")
    if not location:
        pytest.skip("Set OPENHANDS_SDK_WORKSPACE to the upstream SDK checkout")
    workspace = Path(location).resolve()
    for name in (
        "openhands-sdk",
        "openhands-tools",
        "openhands-workspace",
        "openhands-agent-server",
    ):
        if not (workspace / name / "pyproject.toml").is_file():
            pytest.fail(f"Missing {name}/pyproject.toml under {workspace}")
    monkeypatch.chdir(workspace)
    return workspace
