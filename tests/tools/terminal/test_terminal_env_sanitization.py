"""Agent terminals only receive credentials meant for task commands."""

import tempfile

import pytest
from rich.text import Text

from openhands.sdk.utils.internal_credential import internal_credential_headers
from openhands.tools.terminal.definition import TerminalAction, TerminalObservation
from openhands.tools.terminal.impl import TerminalExecutor
from openhands.tools.terminal.terminal import create_terminal_session


STRIPPED = {
    "OH_SESSION_API_KEYS_0": "session-key-for-test",
    "SESSION_API_KEY": "legacy-session-key-for-test",
    "OH_SECRET_KEY": "cipher-key-for-test",
    "OPENAI_API_KEY": "server-provider-key-for-test",
    "LLM_API_KEY": "server-llm-key-for-test",
    "OH_LLM_API_KEY_REFRESH_HEADERS": "server-refresh-header-for-test",
    "CLAUDE_CODE_OAUTH_TOKEN": "server-oauth-token-for-test",
}
KEPT = {
    "OH_WEBHOOKS_0_BASE_URL": "https://app.example.com/api/v1/webhooks",
    "TASK_API_KEY": "unrelated-task-key-for-test",
}
LIST_ENV_NAMES = "env | cut -d= -f1"


@pytest.fixture(autouse=True)
def agent_server_env(monkeypatch):
    for name, value in {**STRIPPED, **KEPT}.items():
        monkeypatch.setenv(name, value)


def _assert_sanitized(obs: TerminalObservation) -> None:
    assert obs.metadata.exit_code == 0
    names = set(Text.from_ansi(obs.text).plain.split())
    assert names & set(STRIPPED) == set()
    assert set(KEPT) - names == set()


@pytest.mark.parametrize("terminal_type", ["tmux", "subprocess"])
def test_terminal_session_does_not_expose_sanitized_env_vars(terminal_type):
    with tempfile.TemporaryDirectory() as work_dir:
        session = create_terminal_session(
            work_dir=work_dir, terminal_type=terminal_type
        )
        session.initialize()
        try:
            obs = session.execute(TerminalAction(command=LIST_ENV_NAMES))
        finally:
            session.close()

    _assert_sanitized(obs)


def test_pooled_terminal_does_not_expose_sanitized_env_vars():
    with tempfile.TemporaryDirectory() as work_dir:
        executor = TerminalExecutor(working_dir=work_dir, terminal_type="tmux")
        try:
            assert executor.is_pooled
            obs = executor(TerminalAction(command=LIST_ENV_NAMES))
        finally:
            executor.close()

    _assert_sanitized(obs)


def test_task_can_supply_its_own_model_key(tmp_path):
    session = create_terminal_session(
        work_dir=str(tmp_path),
        terminal_type="tmux",
        env={"OPENAI_API_KEY": "task-provider-key", "OH_SECRET_KEY": "still-stripped"},
    )
    try:
        session.initialize()
        obs = session.execute(
            TerminalAction(
                command='test "$OPENAI_API_KEY" = task-provider-key '
                '&& test -z "${OH_SECRET_KEY+x}" '
                "&& ! tmux show-environment -g OPENAI_API_KEY >/dev/null 2>&1"
            )
        )
    finally:
        session.close()
    assert obs.exit_code == 0


@pytest.mark.parametrize("terminal_type", ["tmux", "subprocess"])
def test_terminal_session_cannot_read_the_internal_credential(terminal_type):
    credential = internal_credential_headers()["X-Session-API-Key"]
    with tempfile.TemporaryDirectory() as work_dir:
        session = create_terminal_session(
            work_dir=work_dir, terminal_type=terminal_type
        )
        session.initialize()
        try:
            obs = session.execute(
                TerminalAction(
                    command="env; tr '\\0' '\\n' < /proc/self/environ; echo done"
                )
            )
        finally:
            session.close()

    output = Text.from_ansi(obs.text).plain
    assert "done" in output
    assert credential not in output
