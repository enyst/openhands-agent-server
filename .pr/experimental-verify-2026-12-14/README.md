# Experimental Verify evidence for 2026-12-14

Agent Server main was `25a4f5283e1d8098050116fdabd1922ae298f7a3f3de14aaac1ba9d3e8dfe669`.
The paired Canvas main was `6e651c7406f2367395b84030d21ad6c65f4daf884aaf166e79552462a7331c9a`.
The compatibility smoke used the source-built pair with Canvas build `8456fac0a5cc5166`.
The corrected Server recipes below ran in separate disposable runs against the exact Server main pin. The SDK recipe used the same checkout's SDK with a scripted model.

| Recipes | Evidence |
| --- | --- |
| F18.experimental-features and F18.experimental-switch | All eight flags were listed and survived restart when enabled. The recipe restored each to off. |
| F36.summaries and F36.archive-record | Two idle projects appeared in creation order with zero work/attention counts. Repeated archive preserved the timestamp and memory of a separate record. |
| F42.flag, F42.user-resolve and F42.paging | With the feature on, manual resolve and reopen succeeded. Two one-item pages returned distinct fixtures in order from an opaque cursor. |
| F43.settings, F43.limit, F43.test-without-profile and F43.no-reply | The flag gated the routes. A valid limit persisted after restart. Invalid settings were refused. A missing profile and missing agent reply produced the documented empty outcomes. |
| S04.outward-text-filter | The user prompt was unchanged. A scripted plain reply and a FinishAction were filtered before delivery, and their persisted text matched the callback after reload. |

The corrected Server route ownership check and SDK map check passed. Server map validation still flags an existing parameterized F02 route recipe. The Inbox judge, live model use and other full-wave gaps hold both maintenance baselines at `292b2a83e9cc5752d6e4b433a89f99c0c60dd532a0894fc7172f8c50948b78b3`.

## Follow-up: model skips narrowed to the recipes that call a model

F36 and F42 no longer carry a family-wide `Needs: llm`; each model-backed recipe already names it on its own line. Without a key, the F36 preconditions now give the agent profile a placeholder model that is never called, so the coordinator and the other local recipes run. That exposed four stale F36 recipes, now matched to main: `DELETE /api/projects/{id}` needs `with_conversations=true` and deletes the coordinator too (#13), and `projects` is item 4 of the experimental list (also in F18.experimental-file-changes).

| Run, no model key | Result |
| --- | --- |
| `map run --file F42 --fresh --keep-going` | 3 pass (flag, user-resolve, paging), 6 blocked on `llm` or a recipe that needs it |
| `map run --file F36 --fresh --keep-going` | 21 pass, 0 fail, 23 blocked on `llm` |
| `map run --file F18 --only F18.experimental-file-changes --fresh` | 4 pass |

With the DeepSeek key, `map run --file F36 --only F36.coordinator,F36.delete,F36.unknown-project,F36.runtime-env --fresh` passed 8 of 8, so the keyed branch of the preconditions still works. `capabilities` without a key no longer lists F36 or F42 as blocked.
