---
name: verify-agent-server
description: Verify the standalone Python Agent Server over real loopback REST and WebSocket connections. Run a credential-free smoke check or check a read-only status endpoint against its contract.
---

# Verify the Agent Server

Use this skill after a change to the server's startup, health endpoints, build information, OpenAPI document, session handling, saved workspaces, or file transfers. The controller starts the checkout with `python -m openhands.agent_server`, waits for readiness, runs the checks, and stops its own process group. Each invocation gets a temporary working directory, home, persistence store, and generated session key.

Use the verification environment described in the [repository README](../../../README.md). The launcher uses `.venv/bin/python` at the repository root. To use an environment elsewhere, set `CONTROL_AGENT_SERVER_PYTHON` to its Python executable. Run these commands from the root of this checkout on macOS or Linux with Git installed.

```sh
export PATH="$PWD/.agents/skills/verify-agent-server/scripts:$PATH"
control-agent-server smoke
```

The smoke check verifies the response bodies of `/alive`, `/health`, and `/ready`, the build identity on `/server_info` and `/`, and the conversation operations in the published OpenAPI schema. It requests the conversation count with and without its generated session key. Over WebSocket it checks successful first-frame authentication and the documented 4001 close code for an incorrect key. These checks use the local runtime and require no provider account, model request, or Docker daemon.

The functional checks register a temporary Git repository and a plain directory, list them, re-add a duplicate, and remove one entry. They compare the REST responses with the saved registry and check that deleting the same entry twice returns 404. The file check uploads binary data into a new nested directory of the default workspace, downloads it as an attachment, overwrites it, and compares the stored and downloaded bytes after both writes. It then checks the workspace limit on download and archive. Paths outside every workspace root must answer 403, including `/proc/self/environ`, the server config, a missing file, `..` traversal, symlinks that leave the workspace, and a sibling directory that shares the prefix. A saved workspace must be readable only while it is saved. The server state and `~/.ssh` must stay protected inside a saved root, and an archive that would pack them is refused. All fixture paths are inside the run directory. [Functional contracts](references/functional-contracts.md)

To focus on one family, use `control-agent-server smoke --only status`, `control-agent-server smoke --only workspaces`, or `control-agent-server smoke --only files`.

## Check an individual response

Each `api` invocation starts a fresh server. Use `--auth none` for public routes and `--auth header` for the protected count endpoint. Repeated `--check` arguments inspect the same response body. The command exits zero only when the status and every field check match.

```sh
control-agent-server api GET /ready --auth none --expect 200 --check status eq ready
control-agent-server api GET /api/conversations/count --auth none --expect 401
control-agent-server api GET /server_info --check build_git_sha eq "$(git rev-parse HEAD)"
control-agent-server api GET /openapi.json --check 'paths./api/conversations.post.operationId' matches start_conversation
```

Save the JSON printed by `smoke` or `api` to keep evidence of the revision, expected status, field comparisons, and observed results. Server state is temporary. For a test of the controller's success and failure reporting, run `python -m pytest tests/verification` in the verification environment.

## Upstream scope

This is a standalone adaptation of OpenHands' named server verification skill. The launcher, HTTP field assertions, WebSocket probes, controller tests, and selected status checks come from the pinned SDK baseline. [Upstream skill](https://github.com/OpenHands/software-agent-sdk/tree/1647af0ad88c722efc912fd6ff3955c850f28182/.agents/skills/verify-agent-server) · [Upstream controller tests](https://github.com/OpenHands/software-agent-sdk/blob/1647af0ad88c722efc912fd6ff3955c850f28182/tests/cross/test_verify_agent_server_skill.py) · [Selected feature contracts](references/status-contracts.md)

The upstream feature map also covers model-backed conversations, full SDK and TypeScript clients, Docker, external integrations, and repository-wide maintenance. The standalone command covers the loopback probes above.
