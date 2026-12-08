# OpenHands Agent Server

The Python Agent Server exposes OpenHands conversations, events, and workspaces over REST and WebSocket. The [server guide](openhands/agent_server/README.md) covers configuration and usage.

This repository starts an independent Git history with the contents of `openhands-agent-server/` at the repository root. The upstream baseline is [OpenHands/software-agent-sdk@1647af0ad88c722efc912fd6ff3955c850f28182](https://github.com/OpenHands/software-agent-sdk/commit/1647af0ad88c722efc912fd6ff3955c850f28182). [Browse the original package](https://github.com/OpenHands/software-agent-sdk/tree/1647af0ad88c722efc912fd6ff3955c850f28182/openhands-agent-server).

## Run the baseline

The package requires Python 3.12 or newer and declares dependencies on `openhands-sdk` and `openhands-tools`. Upstream resolves both from the same Git revision through its uv workspace and root lockfile. To run that combination, use a separate checkout of the baseline with uv installed.

```sh
git clone https://github.com/OpenHands/software-agent-sdk.git
cd software-agent-sdk
git switch --detach 1647af0ad88c722efc912fd6ff3955c850f28182
uv sync --frozen --all-packages
uv run --no-sync python -m openhands.agent_server --host 127.0.0.1
```

## Test this checkout

From the repository root, install the pinned test environment with Git and uv. The setup script installs this checkout as the server alongside the SDK, Tools and Workspace packages from the baseline above. It keeps the upstream lockfile and companion sources under `.test-workspace/` for the editable installs.

```sh
scripts/setup-test-env
.venv/bin/python -m pytest --collect-only -q
.agents/skills/verify-agent-server/scripts/control-agent-server smoke
```

The test guide covers running a credential-free selection, using a local SDK checkout for setup, and opting into Docker, stress and packaging tests. The verification skill exercises a real loopback server and cleans up its temporary state. [Test guide](tests/README.md) · [Verification skill](.agents/skills/verify-agent-server/SKILL.md)

The upstream Docker and PyInstaller builds still depend on the monorepo layout and its build inputs.

The source is distributed under the [upstream MIT license](LICENSE).
