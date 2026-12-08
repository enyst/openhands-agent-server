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

To test edits from this repository, apply the changed files under `openhands-agent-server/` in that checkout and run `uv run --no-sync pytest tests/agent_server` from its root. The upstream Docker and PyInstaller builds also use the sibling `openhands-workspace` package and the monorepo layout. A standalone build would need its own dependency pins and build inputs.

The source is distributed under the [upstream MIT license](LICENSE).
