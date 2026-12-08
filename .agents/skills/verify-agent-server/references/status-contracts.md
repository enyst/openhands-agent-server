# Upstream server status contracts

Selected entries retain the upstream feature IDs and wording. [Pinned feature map](https://github.com/OpenHands/software-agent-sdk/blob/1647af0ad88c722efc912fd6ff3955c850f28182/.agents/skills/verify-agent-server/references/feature-map/F01-server-status.md)

- `F01.alive`: `GET /alive` returns 200 `{"status": "ok"}` without a session key, while a protected route refuses the same key-less request.
- `F01.health`: `GET /health` returns 200 `{"status": "ok"}` without a session key.
- `F01.ready`: `GET /ready` returns 200 `{"status": "ready"}` once startup finished, without a session key.
- `F01.server-info`: `GET /server_info` reports package versions, `build_git_sha` equal to the served checkout, usable tools and capability flags, without a session key.
- `F01.root-info`: without static files, `GET /` returns the same server info document as `/server_info` (every field but the clocks).
- `F01.openapi`: `GET /openapi.json` serves the OpenAPI document with the conversation routes and without the WebSockets.

The standalone smoke samples the build identity, runtime, and version fields on the info routes and checks the published conversation paths. The detailed commands in the [local skill](../SKILL.md) exercise one response at a time.
