# Bootstrap coverage handoff

The 2026-12-17 pass used the exact paired source pins in the [evidence index](README.md) and disposable fixtures. Both maintenance baselines remain at `292b2a83e9cc5752d6e4b433a89f99c0c60dd532a0894fc7172f8c50948b78b3`.

The Server capability probe marked 29 of 42 families as requiring a DeepSeek model fixture that was unavailable. The runner also lacked a VS Code fixture and filesystem privilege for one immutable-file assertion. The SDK primary run covered all 21 families and recorded 252 passing, 35 failed, and 84 blocked recipe bullets. These are execution results. Several Server families continued after missing setup and recorded its dependent assertions as failures. The rows below preserve that raw outcome, including failures superseded by focused replays.

The combined Server ledgers recorded 524 passing, 697 failed, 84 blocked, and 5 expected-failure attempts. These include repeated observations and focused replays.

## Recovered or confirmed in focused replays

| Scope | Result |
| --- | --- |
| F04 archive search and count | Confirmed both archive-filter states with disposable idle conversations. Model-backed lifecycle and event behavior still need their own replay. |
| F09 native reasoning effort, F18 conversation schema and TypeScript client | Confirmed with loopback fixtures, the real source-built clients, and in-process SDK tests. See [focused evidence](README.md). |
| F17 workspace-parent TypeScript client | Built the locked TypeScript source package and replayed the family. It passed 24 bullets. `F17.noop-write-readonly` still needs the capability to mark the fixture immutable. |
| F25 TypeScript skills client | Recovered the build and declared the local marketplace fixture before running the full client recipe. See [focused evidence](F25-typescript.json). |
| F28 Apps, F41 Marketplaces, F43 Helper | Full focused passes recorded 31, 18, and 4 passing bullets respectively. The F41 replay used the prepared TypeScript client. |
| F36 Projects | Resolved the stale positional flag check. The complete focused host override, delete, corrupt-file, summary, and archive sequence passed. See [focused evidence](F36-runtime-env.json). |
| F39 and F40 flags, F42 Inbox | Confirmed the currently supported reaction and decision/edit flag behavior with idle synthetic conversations. The Decision cards route and tool list matched their runtime configuration with the host flag on, off, and absent. See [F40 runtime assertions](F40-runtime-gates.json). F42 manual entry lifecycle and paging passed. Model-backed follow-ups remain open. |
| S18 remote workspace | The explicitly scoped served root fixed the ordinary transfer fixture. Synchronous and asynchronous upload and download passed, and the missing-file check was exercised. The separate repo and Skills ancestry fixture still needs an isolated source tree. |
| S19 persisted settings | The updated v11 assertions, 36 local fixtures, and eight released-package payloads passed. ACP examples and other blocked live branches still require their own fixtures. |

## Outstanding checks

The [prioritized recipe follow-up](FOLLOW-UP.md) explains the first checks to replay. The [branch status appendix](RECIPE-STATUS.md) indexes non-pass results by routine recipe ID, including branches that share an ID with a passing check.

- Restore the prescribed model fixture for the Server model-dependent families and the SDK live bullets. Do not select a different provider to fill the gap. These include F03 deferred-init child completion, model-backed F09 branches, F30 gateway behavior, and model-backed F32, F39, F40, and F42 coverage.
- Recheck F18 agent schema with the `agent_reset` condenser selected. The default summarizing condenser does not carry `warning_thresholds` or `emergency_summary`. Refresh the experimental settings inventory and migration recipes for the retired reactions switch and changed positions. Re-run the released-Server upgrade recipe with GitHub tag access.
- Re-run the interactive or hosted paths with the required infrastructure, including VS Code, the F24 device-login fixture, and live ACP and npm setup. F24's uncredentialed initial request returned a gateway timeout. S21 npm cache warming failed with a connection error.
- Re-run S15 in a Chromium environment with working automation. The longer in-process replay still timed out on the local site, sharing and executor-config checks, and did not establish browser lifecycle recovery. The prior baseline also failed the local-site fixture with no active browser target. Three BrowserToolSet unit checks passed for creation, shared executor, and schemas.
- Review the unresolved scripted SDK outcomes in S02–S04, S06–S11, S13–S14, S17–S18, and S21 on fresh, isolated fixtures. Prioritize structured streaming, scripted goal interaction, terminal timing and encoding, and browser lifetime. Separately track repo-path and public Skills fixture prerequisites. The task resume and tool schema recipes include documented known behavior. No new ordinary product regression was independently confirmed in this pass.

## Server primary family results

Each count is a recipe bullet, including preconditions. Known expected failures have their own column. Focused recovery is recorded above. A required model fixture can block an entire family even when its runnable branches pass.

| Family | Pass | Raw fail | Blocked | Expected fail | Missing family fixture or primary outcome |
| --- | ---: | ---: | ---: | ---: | --- |
| F01 | 13 | 0 | 0 | 0 | – |
| F02 | 23 | 2 | 0 | 0 | – |
| F03 | 24 | 1 | 0 | 1 | DeepSeek fixture |
| F04 | 2 | 40 | 0 | 0 | DeepSeek fixture |
| F05 | 2 | 32 | 0 | 0 | DeepSeek fixture |
| F06 | 3 | 33 | 0 | 0 | DeepSeek fixture |
| F07 | 8 | 20 | 0 | 0 | DeepSeek fixture |
| F08 | 0 | 28 | 1 | 0 | DeepSeek fixture |
| F09 | 16 | 32 | 3 | 1 | DeepSeek fixture |
| F10 | 1 | 27 | 0 | 0 | DeepSeek fixture |
| F11 | 1 | 25 | 0 | 0 | DeepSeek fixture |
| F12 | 4 | 28 | 0 | 0 | DeepSeek fixture |
| F13 | 30 | 0 | 0 | 0 | – |
| F14 | 7 | 23 | 0 | 0 | DeepSeek fixture |
| F15 | 6 | 29 | 2 | 0 | DeepSeek fixture |
| F16 | 0 | 21 | 4 | 1 | DeepSeek fixture |
| F17 | 5 | 20 | 0 | 0 | – |
| F18 | 32 | 8 | 0 | 0 | – |
| F19 | 10 | 34 | 0 | 0 | DeepSeek fixture |
| F20 | 5 | 33 | 0 | 0 | DeepSeek fixture |
| F21 | 18 | 18 | 0 | 0 | DeepSeek fixture |
| F22 | 11 | 15 | 0 | 0 | DeepSeek fixture |
| F23 | 12 | 18 | 0 | 0 | DeepSeek fixture |
| F24 | 11 | 1 | 0 | 0 | – |
| F25 | 33 | 1 | 6 | 0 | – |
| F26 | 2 | 26 | 0 | 0 | DeepSeek fixture |
| F27 | 9 | 23 | 2 | 1 | DeepSeek fixture |
| F28 | 28 | 3 | 0 | 0 | – |
| F29 | 27 | 1 | 0 | 0 | – |
| F30 | 8 | 28 | 0 | 0 | DeepSeek fixture |
| F31 | 16 | 10 | 0 | 1 | DeepSeek fixture |
| F32 | 14 | 17 | 0 | 0 | DeepSeek fixture |
| F33 | 0 | 42 | 0 | 0 | DeepSeek fixture |
| F34 | 0 | 39 | 0 | 0 | DeepSeek fixture |
| F36 | 16 | 5 | 24 | 0 | – |
| F37 | 0 | 10 | 2 | 0 | DeepSeek fixture |
| F38 | 1 | 1 | 2 | 0 | DeepSeek fixture |
| F39 | 0 | 3 | 1 | 0 | DeepSeek fixture |
| F40 | 0 | 11 | 0 | 0 | DeepSeek fixture |
| F41 | 17 | 1 | 0 | 0 | – |
| F42 | 3 | 0 | 6 | 0 | – |
| F43 | 4 | 0 | 0 | 0 | – |

## SDK primary family results

The rows below use the primary `sdk-map run --all` verdicts. The focused S15, S18, and S19 outcomes above were recorded separately.

| Family | Pass | Raw fail | Blocked |
| --- | ---: | ---: | ---: |
| S01 | 21 | 0 | 5 |
| S02 | 24 | 1 | 4 |
| S03 | 19 | 2 | 4 |
| S04 | 29 | 3 | 5 |
| S05 | 8 | 0 | 4 |
| S06 | 20 | 1 | 9 |
| S07 | 8 | 4 | 5 |
| S08 | 19 | 1 | 2 |
| S09 | 14 | 3 | 3 |
| S10 | 6 | 1 | 3 |
| S11 | 10 | 1 | 4 |
| S12 | 3 | 0 | 2 |
| S13 | 6 | 1 | 4 |
| S14 | 14 | 4 | 4 |
| S15 | 1 | 5 | 4 |
| S16 | 10 | 0 | 7 |
| S17 | 7 | 1 | 2 |
| S18 | 5 | 2 | 5 |
| S19 | 5 | 4 | 3 |
| S20 | 11 | 0 | 2 |
| S21 | 12 | 1 | 3 |
