# Experimental Verify evidence for 2026-12-17

Exact Server and SDK main under test was `cf225ff663cabecc1b180abe4b7bc9167dd28429dd1813e0ab2602ffb5dd2cca`.
Paired Canvas main was `02803a7b9dbe78b385850db2eaa49a01da35bd30a0fc504fb4c5faf4794c4163` (loaded build `ee46ac638f217760`).
The source Server doctor confirmed the exact SHA, REST health and WebSocket startup. The focused Server recipes ran on fresh isolated Agent Server instances from that pin. The in-process SDK used that checkout's pinned uv environment and a scripted model.

| Recipe | Result | Evidence |
| --- | --- | --- |
| F09.reasoning-effort-native | Pass. An idle loopback placeholder started at medium, switched to high, preserved high after a 400 for an unsupported value, and cleared the native override with null. The fixture was deleted successfully. | [Recipe](F09-results.json) · [REST assertions](F09-api-checks.json) |
| F09 reasoning-effort clients | Pass. All three source-built TypeScript entry points changed or cleared the native value. An invalid Manager request returned 400 and preserved the last valid value. Four focused SDK and synthetic Server tests also passed. | [Results](F09-client-results.json) · [Loopback replay](F09-client-checks.mjs) |
| F18.conversation-schema | Pass. The eleven exact keys, including the budget setting, match the persisted defaults. | [Recipe](F18-results.json) |
| F18.ts-client | Pass. The source-built SettingsClient checks all eleven keys and exercises the settings and synthetic secret lifecycle with explicit fixtures. | [Recipe](F18-typescript.json) |
| F25.ts-client | Pass. The source-built SkillsClient runs its lifecycle and sync against the declared local marketplace fixture. | [Recipe](F25-typescript.json) |
| F36.runtime-env | Pass. The Projects switch is checked by key. The host can turn the routes off and on independently of the stored value. An unparsable host value disables the routes, and removing it restores the stored behavior. Delete, corrupted-file handling, summaries, and archive also passed in the same replay. | [Recipe](F36-runtime-env.json) |
| S19.settings-roundtrip, S19.schema-migrations | Pass. Current and v0 JSON use schema v11, v12 is rejected, and the v10 log preference migrates. The separate live example remains blocked. | [SDK ledger](S19-results.json) |
| S18.remote-files-git | Pass. Setting the fixture's served workspace root to its disposable directory makes both synchronous and asynchronous uploads and downloads work, and the missing-file check still passes. | [Workspace ledger](S18-remote-files.json) |
| S19.persisted-baselines, S19.pypi-baseline-gate | Pass. All eleven schema versions load from 36 local golden fixtures. The release comparison loaded eight additional payloads from the SDK and Server 1.67.0 packages. | [Fixture assertions](S19-persisted-fixtures.json) · [Release comparison](S19-pypi-fixtures.json) |

Server `map check` and `map coverage` and SDK `sdk-map check` passed for these map changes. The structural SDK repair keeps the existing local-program notes as subsections and refreshes the generated counts.

To repeat the TypeScript reasoning-effort check, build `clients/typescript` with its lock file, create the idle placeholder from F09.reasoning-effort-native, and run `control-agent-server exec --expect-output QA_NATIVE_EFFORT_CLIENTS_OK -- node "$PWD/.pr/experimental-verify-2026-12-17/F09-client-checks.mjs" "$EFFORT_ID"` from the source checkout. Delete the disposable conversation when done.

The [bootstrap coverage handoff](COVERAGE.md) lists the observed family results, recovered fixtures, and work still needed.

The bootstrap range still lacks required provider, hosted runtime, and other feature evidence. The deferred-init child-launch recipe needs the real DeepSeek credential and remains outside this change. The Server and SDK baselines both remain at `292b2a83e9cc5752d6e4b433a89f99c0c60dd532a0894fc7172f8c50948b78b3`. There is no dependency PR.
