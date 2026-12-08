# Testing the Python Agent Server

Run these commands from the root of this repository on macOS or Linux. The environment uses Python 3.13, Git and uv. Some terminal tests also require tmux. The first dependency install needs access to public package sources or a populated uv cache.

```sh
scripts/setup-test-env
```

If you already have the upstream commit locally, pass its checkout or bare repository to `scripts/setup-test-env /path/to/software-agent-sdk`. Setup reads that commit with `git archive`. The workspace under `.test-workspace/` combines the pinned companion packages with this checkout as its editable server. Keep that directory alongside `.venv/` while using the environment.

## Local checks

To collect every test, including opt-in groups, run `.venv/bin/python -m pytest --collect-only -q -o addopts=`. For a representative run, use a temporary home and a clean environment. This keeps local profiles and inherited deployment or provider settings out of the tests.

```sh
test_home=$(mktemp -d)
env -i HOME="$test_home" PATH="$PWD/.venv/bin:$PATH" LITELLM_LOCAL_MODEL_COST_MAP=True \
  .venv/bin/python -m pytest -q \
  tests/agent_server/test_event_router.py \
  tests/agent_server/test_projects_feature_flag.py \
  tests/agent_server/test_persisted_settings_migration.py \
  tests/agent_server/telemetry/test_telemetry_settings_migration.py \
  tests/agent_server/test_domain_errors.py \
  tests/agent_server/storage/test_reclaimer.py \
  tests/agent_server/test_openapi_contract.py \
  tests/agent_server/test_openapi_discriminator.py \
  tests/agent_server/test_conversation_tags.py \
  tests/agent_server/test_conversation_info_model.py \
  tests/cross/test_check_async_store_access.py \
  tests/cross/test_remote_conversation_live_server.py::test_health_endpoints_return_ok_json \
  tests/verification
```

The live health test and controller tests need loopback sockets. To exercise status, OpenAPI, HTTP and WebSocket sessions, workspace persistence, and file transfer against a fresh process, run the verification skill. To export and check the API schema locally, run the two Python scripts below.

```sh
.agents/skills/verify-agent-server/scripts/control-agent-server smoke
.venv/bin/python .github/scripts/export_agent_server_openapi.py --output "$test_home/openapi.json"
.venv/bin/python .github/scripts/check_agent_server_openapi_quality.py --schema "$test_home/openapi.json"
```

## Coverage and prerequisites

| Location | Coverage |
| --- | --- |
| `tests/agent_server/` | HTTP and WebSocket routes, conversations and events, persistence, settings, server-side extensions, telemetry, runtime, and storage. |
| `tests/cross/` | SDK/server conversation parity, leases, event delivery, the live server, HTTP error mapping, and the static check for blocking store I/O in async server code. |
| `tests/support/` and `tests/fixtures/openai_gateway/` | Local ACP and MCP servers, ask-user and marketplace fixtures, launch fakes, union models, and two provider-response fixtures. |
| `tests/verification/` | The standalone verification controller’s assertions, output handling, and WebSocket probes. |

Default pytest selection excludes these opt-in groups. Other default tests can use local subprocesses, sockets, and platform-specific tools.

| Marker | Requirements |
| --- | --- |
| `stress` | POSIX process and file-descriptor support. Run `.venv/bin/python -m pytest -m stress tests/agent_server/stress`. |
| `docker_live` | A running Docker daemon with a compatible Agent Server image. The storage scenarios use `OH_STORAGE_SCENARIO_IMAGE` to select the local image. |
| `sdk_workspace` | Set `OPENHANDS_SDK_WORKSPACE` to the full pinned SDK checkout for tests of the upstream build context and manifests. Run `.venv/bin/python -m pytest -m sdk_workspace`. |

## Upstream sources

The server suite and selected cross-package tests come from commit `1647af0ad88c722efc912fd6ff3955c850f28182`. The standalone fixtures resolve package paths from this checkout and confine live-server state to pytest temporary directories. The OpenAPI scripts and their schema allowlist retain their upstream paths. The upstream async store checker scans the server package at its standalone path. [Server tests](https://github.com/OpenHands/software-agent-sdk/tree/1647af0ad88c722efc912fd6ff3955c850f28182/tests/agent_server) · [Cross-package tests](https://github.com/OpenHands/software-agent-sdk/tree/1647af0ad88c722efc912fd6ff3955c850f28182/tests/cross) · [Shared test sources](https://github.com/OpenHands/software-agent-sdk/tree/1647af0ad88c722efc912fd6ff3955c850f28182/tests)

The shared helpers in `tests/support/` come from upstream’s `tests/sdk/agent/`, `tests/sdk/conversation/`, `tests/sdk/launch/`, `tests/sdk/mcp/`, `tests/sdk/utils/` and `tests/tools/ask_user/`. The standalone skill documents which upstream feature contracts its controller covers. [Verification skill](../.agents/skills/verify-agent-server/SKILL.md)

The upstream paid model evaluation, security-replay cases, and release-to-release API compatibility check are outside this suite. The latter uses upstream release tags, the monorepo and oasdiff. Docker image builds and PyInstaller packaging also remain upstream workspace operations.
