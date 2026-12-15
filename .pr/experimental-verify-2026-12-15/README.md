# Experimental Verify delta for 2026-12-15

| | Exact revision |
| --- | --- |
| Agent Server and SDK main tested | `c22e9505780d267b38b9e98db0047239096ff7e16babfbd7d56999f5e4159296` |
| Paired Canvas main | `9005c3826dcd8af4b3b95fa7b102606fe69d30add9bf69be53d700f120a7ca51` |
| Canvas build loaded | `03f40905add91f4e` |
| Server and SDK maintenance baseline held | `292b2a83e9cc5752d6e4b433a89f99c0c60dd532a0894fc7172f8c50948b78b3` |

The source-paired Canvas stack passed boot and compatibility smoke with Agent Server 1.67.0. The Server CLI used separate disposable Server runs from that same source pin. The SDK CLI imported the checkout's SDK and used a loopback Responses fixture with synthetic cached credentials. No live model budget was available for this run.

| Recipe | Expected and observed | Evidence |
| --- | --- | --- |
| `F01.alive`, `F01.health`, `F01.ready`, `F01.server-info` | Health checks passed. Server metadata reported the exact checkout revision and advertised `projects_archive_v1` and `subscription_custom_model_ids_v1`. | [Server ledger](server-replay.jsonl), [build and capabilities](server-info.json). |
| `F24.status-connected`, `F24.custom-model-profile` | With synthetic unexpired credentials, Server saved and read `openai/codex-custom-preview` with subscription auth and no stored API key. The ID was absent from the suggestions. | [Server ledger](server-replay.jsonl), [save response](server-custom-save.json), [read response](server-custom-read.json). |
| `S03.subscription-login`, `S03.subscription-requests` | Stock behavior still passes. A malformed model ID is rejected. A valid custom ID selects Responses, and the loopback provider receives the ID unchanged. | [SDK ledger](sdk-replay.jsonl), [SDK transcript](sdk-subscription-transcript.txt). |

Server #33 explains both subscription map changes. The suggestions remain checked against the SDK catalog. The new assertions also check exact capability flags, input validation and persistence. The F36 index omitted an existing coverage row. Its count is corrected.

The bootstrap delta touched 36 Server and 17 SDK families before expanding shared consumers. The contract diff found eleven new routes, with no removed or newly deprecated routes. Static Server route ownership and SDK map checks passed. The cases above are verified. Broader runtime evidence is incomplete, including cases whose setup requires a live model, an external account, or a service fixture. Both maintenance baselines stay held. No product-fix dependency.

## Additional checks and triage

All four offline REST recipes for Helper settings passed on the pinned Server. `F43.settings`, `F43.limit`, `F43.test-without-profile`, and `F43.no-reply` are recorded in the [Server ledger](server-replay.jsonl).

The SDK's `S04.goal-asked-branch` returned `GoalAsked` on both the pinned target and the bootstrap baseline in fresh synthetic runs. This matches the already mapped upstream issue. [Target and baseline receipts](goal-branch-comparison.jsonl).

The verifier CLI pre-commit checks passed. Its broader test suite reported 98 passes and three failures. A fixture tried to create a directory in the read-only operator home, and two helper lifecycle assertions failed. Those results do not establish a product regression.

`S06.summary-only-reset` passes in-process with the pinned product sources and the revised verifier. The protected prefix plus summary exceeds the threshold. The run recovers and finishes after two agent calls and two summaries, without repeated summary-only condensation. [SDK transcript](summary-only-transcript.txt).

The checkout-only rerun reproduced both helper lifecycle failures on the pinned main. The scripted persistence test passed after giving the fixture a writable persistence directory. Later Server launches timed out before readiness and the broad pass could not be completed.

Two newly closed upstream reports were rechecked. For `S08.strict-fetch`, an HTTP 502 on the loopback Git source maps to `source_unavailable` for pinned, unpinned and pinned preflight calls. The other `S08.strict-fetch` block timed out and remains unverified. For `S14.grep`, both ripgrep and the Python fallback search the supplied file and return the expected match. [HTTP 502 transcript](plugin-http-502-transcript.txt), [grep file replay](grep-file-replay.json).
