# Primary ordinary recipe status

This appendix indexes routine recipe branches that recorded a non-pass status in the primary runs on Server and SDK main `cf225ff663cabecc1b180abe4b7bc9167dd28429dd1813e0ab2602ffb5dd2cca`. Server locations are source-map lines at that commit when they appear in the ledger. Plan positions count the ordered recipe entries, including preconditions. SDK locations are recipe bullet numbers within the primary family. A row is the result of that branch even if another branch for the same ID passed. A `fail` also covers a failed prerequisite or an assertion inherited from an earlier failed step. The status alone does not establish a product regression.

[Coverage](COVERAGE.md) records superseding replays and unavailable infrastructure. The [prioritized follow-up](FOLLOW-UP.md) explains the most useful next checks. This appendix omits sensitive recipe identifiers and raw payloads. Those branches remain subject to private triage or their original capability gate. Recipes with no identified sub-feature also remain represented in the family totals.

## Server API

| Family | Pinned map location | Recorded status | Recipe IDs |
| --- | --- | --- | --- |
| F03 | line 463 | fail | `F03.init-child-launcher` |
| F04 | line 203 | fail | `F04.create-settings` |
| F04 | line 221 | fail | `F04.create-inline-agent` |
| F04 | line 236 | fail | `F04.create-agent-profile` |
| F04 | line 250 | fail | `F04.create-validation` |
| F04 | line 298 | fail | `F04.create-idempotent` |
| F04 | line 313 | fail | `F04.create-initial-message-run-false` |
| F04 | line 334 | fail | `F04.create-parent` |
| F04 | line 350 | fail | `F04.create-worktree` |
| F04 | line 363 | fail | `F04.create-observability` |
| F04 | line 377 | fail | `F04.create-observability-precedence` |
| F04 | line 447 | fail | `F04.run-real` |
| F04 | line 466 | fail | `F04.final-response` |
| F04 | line 480 | fail | `F04.title-llm-profile` |
| F04 | line 504 | fail | `F04.get` |
| F04 | line 521 | fail | `F04.batch-get` |
| F04 | line 539 | fail | `F04.batch-get-limit` |
| F04 | line 547 | fail | `F04.search-page` |
| F04 | line 568 | fail | `F04.search-filter` |
| F04 | line 592 | fail | `F04.patch-title` |
| F04 | line 604 | fail | `F04.patch-tags` |
| F04 | line 623 | fail | `F04.patch-errors` |
| F04 | line 637 | fail | `F04.patch-whitespace-title` |
| F04 | line 649 | fail | `F04.patch-unknown-id` |
| F04 | line 659 | fail | `F04.delete` |
| F04 | line 697 | fail | `F04.delete-unknown-id` |
| F04 | line 713 | fail | `F04.restart-persist` |
| F04 | line 731 | fail | `F04.read-no-hydrate` |
| F04 | line 750 | fail | `F04.child-start` |
| F04 | line 807 | fail | `F04.child-unborn` |
| F04 | line 851 | fail | `F04.child-capacity` |
| F04 | line 870 | fail | `F04.create-initial-sender` |
| F04 | line 903 | fail | `F04.child-task-sender` |
| F04 | line 922 | fail | `F04.patch-tags-while-running` |
| F04 | line 959 | fail | `F04.search-at-scale` |
| F04 | line 1095 | fail | `F04.archive` |
| F05 | line 189 | fail | `F05.run-queued` |
| F05 | line 209 | fail | `F05.run-finished-noop` |
| F05 | line 225 | fail | `F05.run-new-input` |
| F05 | line 237 | fail | `F05.pause-idle` |
| F05 | line 253 | fail | `F05.pause-repeat` |
| F05 | line 260 | fail | `F05.run-resume-paused` |
| F05 | line 272 | fail | `F05.interrupt-idle` |
| F05 | line 282 | fail | `F05.run-error` |
| F05 | line 300 | fail | `F05.pause-terminal` |
| F05 | line 315 | fail | `F05.run-error-responsive` |
| F05 | line 357 | fail | `F05.unknown-id-pause` |
| F05 | line 371 | fail | `F05.control-errors` |
| F05 | line 393 | fail | `F05.run-conflict` |
| F05 | line 408 | fail | `F05.pause-running` |
| F05 | line 422 | fail | `F05.pause-running-get` |
| F05 | line 441 | fail | `F05.pause-running-release` |
| F05 | line 457 | fail | `F05.interrupt-running` |
| F05 | line 477 | fail | `F05.run-after-interrupt` |
| F05 | line 489 | fail | `F05.pause-tool-step` |
| F05 | line 514 | fail | `F05.interrupt-tool-call` |
| F05 | line 539 | fail | `F05.run-capacity` |
| F05 | line 557 | fail | `F05.stuck-detected` |
| F05 | line 581 | fail | `F05.stuck-rerun` |
| F05 | line 599 | fail | `F05.stuck-new-input` |
| F05 | line 612 | fail | `F05.max-iterations-stop` |
| F05 | line 635 | fail | `F05.max-iterations-resume` |
| F05 | line 654 | fail | `F05.restart-running-graceful` |
| F05 | line 668 | fail | `F05.restart-keeps-status` |
| F05 | line 685 | fail | `F05.restart-hard-running` |
| F05 | line 705 | fail | `F05.restart-hard-tool-call` |
| F05 | line 744 | fail | `F05.pause-running-crash` |
| F06 | line 137 | fail | `F06.send-no-run` |
| F06 | line 160 | fail | `F06.search-page` |
| F06 | line 184 | fail | `F06.search-validation` |
| F06 | line 193 | fail | `F06.search-filters` |
| F06 | line 212 | fail | `F06.search-kind-short` |
| F06 | line 230 | fail | `F06.search-time-window` |
| F06 | line 247 | fail | `F06.count` |
| F06 | line 258 | fail | `F06.get-one` |
| F06 | line 273 | fail | `F06.unknown-event` |
| F06 | line 291 | fail | `F06.batch-get` |
| F06 | line 301 | fail | `F06.batch-post` |
| F06 | line 354 | fail | `F06.send-validation` |
| F06 | line 425 | fail | `F06.ws-snapshot` |
| F06 | line 437 | fail | `F06.ws-handshake` |
| F06 | line 481 | fail | `F06.ws-replay-all` |
| F06 | line 493 | fail | `F06.ws-replay-since` |
| F06 | line 508 | fail | `F06.ws-bad-frame` |
| F06 | line 527 | fail | `F06.ws-send` |
| F06 | line 548 | fail | `F06.send-run`, `F06.ws-live` |
| F06 | line 592 | fail | `F06.search-timestamp-order` |
| F06 | line 626 | fail | `F06.send-resets-finished` |
| F06 | line 641 | fail | `F06.restart-persist` |
| F06 | line 697 | fail | `F06.send-while-running` |
| F06 | line 732 | fail | `F06.ws-streaming-deltas` |
| F06 | line 758 | fail | `F06.send-sender-conversation` |
| F06 | line 790 | fail | `F06.send-sender-errors` |
| F06 | line 809 | fail | `F06.send-during-tool-call` |
| F06 | line 842 | fail | `F06.send-queue` |
| F06 | line 871 | fail | `F06.send-queue-now` |
| F06 | line 915 | fail | `F06.send-interrupt` |
| F07 | line 117 | fail | `F07.sync-first` |
| F07 | line 129 | fail | `F07.snapshot-transient` |
| F07 | line 142 | fail | `F07.full-replay` |
| F07 | line 160 | fail | `F07.seq-on-disk` |
| F07 | line 167 | fail | `F07.resume-cursor` |
| F07 | line 180 | fail | `F07.error-frame` |
| F07 | line 196 | fail | `F07.error-non-json` |
| F07 | line 290 | fail | `F07.live-durable` |
| F07 | line 368 | fail | `F07.send-message` |
| F07 | line 384 | fail | `F07.restart-resume` |
| F07 | line 399 | fail | `F07.progress-frames` |
| F07 | line 438 | fail | `F07.progress-not-replayed` |
| F07 | line 452 | fail | `F07.snapshot-compact-stats` |
| F07 | line 518 | fail | `F07.item-aborted` |
| F07 | line 721 | fail | `F07.sync-first-during-run` |
| F09 | plan entry 29 | blocked | `F09.acp-effort-codex` |
| F09 | plan entry 48 | blocked | `F09.model-router-run` |
| F09 | plan entry 49 | blocked | `F09.model-router-before-first-run` |
| F09 | line 195 | fail | `F09.switch-llm` |
| F09 | line 216 | fail | `F09.switch-llm-ws` |
| F09 | line 237 | fail | `F09.switch-llm-errors` |
| F09 | line 270 | fail | `F09.switch-llm-provider-connection` |
| F09 | line 296 | fail | `F09.switch-profile` |
| F09 | line 316 | fail | `F09.switch-profile-errors` |
| F09 | line 337 | xfail | `F09.switch-profile-edited` |
| F09 | line 362 | fail | `F09.switch-llm-registered-usage-id` |
| F09 | line 386 | fail | `F09.switch-llm-before-first-run` |
| F09 | line 407 | fail | `F09.switch-llm-mid-run` |
| F09 | line 429 | fail | `F09.switch-llm-mid-run-get` |
| F09 | line 463 | fail | `F09.acp-model-native` |
| F09 | line 520 | fail | `F09.acp-model-live` |
| F09 | line 566 | fail | `F09.acp-model-live-unknown` |
| F09 | line 587 | fail | `F09.acp-model-live-timeout` |
| F09 | line 604 | fail | `F09.acp-effort-native` |
| F09 | line 636 | fail | `F09.acp-model-id-bare` |
| F09 | line 655 | fail | `F09.acp-effort-live` |
| F09 | line 672 | fail | `F09.acp-effort-unoffered` |
| F09 | line 684 | fail | `F09.acp-effort-model-switch` |
| F09 | line 705 | fail | `F09.acp-effort-live-timeout` |
| F09 | line 735 | fail | `F09.ts-client` |
| F09 | line 803 | fail | `F09.ts-client-acp-effort` |
| F09 | line 838 | fail | `F09.load-plugin` |
| F09 | line 868 | fail | `F09.load-plugin-hook-runs` |
| F09 | line 879 | fail | `F09.load-plugin-errors` |
| F09 | line 919 | fail | `F09.load-plugin-twice` |
| F09 | line 934 | fail | `F09.load-plugin-sdk` |
| F09 | line 969 | fail | `F09.restart-persist` |
| F09 | line 1235 | fail | `F09.ts-client-model-router` |
| F10 | line 131 | fail | `F10.fork-whole` |
| F10 | line 158 | fail | `F10.fork-named` |
| F10 | line 171 | fail | `F10.fork-from-event` |
| F10 | line 184 | fail | `F10.fork-metrics` |
| F10 | line 196 | fail | `F10.fork-independent` |
| F10 | line 214 | fail | `F10.fork-errors` |
| F10 | line 273 | fail | `F10.fork-run-memory` |
| F10 | line 298 | fail | `F10.navigate-event` |
| F10 | line 311 | fail | `F10.navigate-branch` |
| F10 | line 332 | fail | `F10.navigate-empty` |
| F10 | line 346 | fail | `F10.navigate-errors` |
| F10 | line 362 | fail | `F10.navigate-final-response` |
| F10 | line 377 | fail | `F10.condense-llm` |
| F10 | line 395 | fail | `F10.condense-no-condenser` |
| F10 | line 413 | fail | `F10.condense-status` |
| F10 | line 425 | fail | `F10.condense-llm-failure` |
| F10 | line 439 | fail | `F10.condense-pending-action` |
| F10 | line 470 | fail | `F10.condense-errors` |
| F10 | line 479 | fail | `F10.ask-agent` |
| F10 | line 510 | fail | `F10.ask-agent-errors` |
| F10 | line 520 | fail | `F10.ask-agent-running` |
| F10 | line 545 | fail | `F10.ask-agent-unknown` |
| F10 | line 555 | fail | `F10.restart-persist` |
| F10 | line 578 | fail | `F10.restart-cold-calls` |
| F10 | line 591 | fail | `F10.ask-agent-usage-saved` |
| F11 | line 169 | fail | `F11.goal-validation` |
| F11 | line 208 | fail | `F11.goal-stop-noop` |
| F11 | line 217 | fail | `F11.goal-resume-none` |
| F11 | line 225 | fail | `F11.goal-complete` |
| F11 | line 241 | fail | `F11.goal-ws` |
| F11 | line 248 | fail | `F11.goal-in-place` |
| F11 | line 259 | fail | `F11.goal-followup` |
| F11 | line 272 | fail | `F11.goal-capped` |
| F11 | line 284 | fail | `F11.goal-resume-finished` |
| F11 | line 294 | fail | `F11.goal-busy` |
| F11 | line 310 | fail | `F11.goal-stop` |
| F11 | line 327 | fail | `F11.goal-superseded` |
| F11 | line 340 | fail | `F11.goal-superseded-socket` |
| F11 | line 352 | fail | `F11.goal-interrupt-run` |
| F11 | line 365 | fail | `F11.goal-busy-run` |
| F11 | line 378 | fail | `F11.goal-resume` |
| F11 | line 395 | fail | `F11.goal-restart-resume` |
| F11 | line 409 | fail | `F11.goal-run-error` |
| F11 | line 424 | fail | `F11.goal-judge-error` |
| F11 | line 438 | fail | `F11.goal-capacity` |
| F11 | line 466 | fail | `F11.goal-delete-active` |
| F11 | line 483 | fail | `F11.goal-cap-overrun` |
| F11 | line 510 | fail | `F11.goal-restart-active` |
| F14 | line 147 | fail | `F14.upload-download` |
| F14 | line 166 | fail | `F14.upload-errors` |
| F14 | line 179 | fail | `F14.upload-onto-directory` |
| F14 | line 195 | fail | `F14.upload-size` |
| F14 | line 253 | fail | `F14.upload-atomic` |
| F14 | line 284 | fail | `F14.download-errors` |
| F14 | line 347 | fail | `F14.mkdir` |
| F14 | line 387 | fail | `F14.subdirs` |
| F14 | line 402 | fail | `F14.subdirs-pagination` |
| F14 | line 417 | fail | `F14.subdirs-errors` |
| F14 | line 428 | fail | `F14.subdirs-case-pagination` |
| F14 | line 465 | fail | `F14.archive-format-doc` |
| F14 | line 492 | fail | `F14.trajectory` |
| F14 | line 518 | fail | `F14.trajectory-concurrent` |
| F14 | line 631 | fail | `F14.sdk-workspace` |
| F14 | line 674 | fail | `F14.restart` |
| F14 | line 694 | fail | `F14.trajectory-init-path` |
| F15 | plan entry 29 | blocked | `F15.repo-search-github` |
| F15 | plan entry 37 | blocked | `F15.pr-status-github` |
| F15 | line 176 | fail | `F15.changes` |
| F15 | line 188 | fail | `F15.changes-statuses` |
| F15 | line 205 | fail | `F15.changes-base` |
| F15 | line 236 | fail | `F15.changes-ref` |
| F15 | line 253 | fail | `F15.changes-nested-repo` |
| F15 | line 271 | fail | `F15.changes-repo-below-path` |
| F15 | line 289 | fail | `F15.changes-special-names` |
| F15 | line 316 | fail | `F15.changes-subdir-paths` |
| F15 | line 342 | fail | `F15.non-repo` |
| F15 | line 366 | fail | `F15.diff` |
| F15 | line 385 | fail | `F15.diff-commit` |
| F15 | line 407 | fail | `F15.diff-errors` |
| F15 | line 426 | fail | `F15.diff-whitespace` |
| F15 | line 453 | fail | `F15.diff-deleted-file` |
| F15 | line 468 | fail | `F15.commits` |
| F15 | line 488 | fail | `F15.commit-changes` |
| F15 | line 589 | fail | `F15.sdk-workspace` |
| F15 | line 625 | fail | `F15.ts-client` |
| F15 | line 670 | fail | `F15.agent-changes` |
| F15 | line 742 | fail | `F15.repo-search-timeout` |
| F15 | line 936 | fail | `F15.pr-status-state` |
| F15 | line 1115 | fail | `F15.pr-status-provider-errors` |
| F15 | line 1146 | fail | `F15.pr-status-timeout` |
| F16 | plan entry 19 | blocked | `F16.vscode-url-shape` |
| F16 | plan entry 21 | blocked | `F16.vscode-folder-encoding` |
| F16 | plan entry 25 | blocked | `F16.vscode-running` |
| F16 | plan entry 26 | blocked | `F16.vscode-ai-chat-off` |
| F16 | line 153 | fail | `F16.root-index` |
| F16 | line 162 | fail | `F16.file-bytes` |
| F16 | line 174 | fail | `F16.content-types` |
| F16 | line 188 | fail | `F16.dir-index` |
| F16 | line 202 | fail | `F16.range` |
| F16 | line 209 | fail | `F16.live-content` |
| F16 | line 276 | fail | `F16.workspace-dir-missing` |
| F16 | line 306 | fail | `F16.worktree-served` |
| F16 | line 344 | fail | `F16.agent-artifact` |
| F16 | line 361 | fail | `F16.restart` |
| F16 | line 372 | fail | `F16.vscode-disabled` |
| F16 | line 418 | fail | `F16.vscode-enabled-status` |
| F16 | line 464 | fail | `F16.vscode-url-not-running` |
| F16 | line 525 | fail | `F16.vscode-url-after-init` |
| F17 | line 186 | fail | `F17.add-workspaces` |
| F17 | line 199 | fail | `F17.wire-format` |
| F17 | line 219 | fail | `F17.idempotent-add` |
| F17 | line 233 | fail | `F17.delete-workspace` |
| F17 | line 258 | fail | `F17.noop-write-untouched` |
| F17 | line 279 | fail | `F17.paths-opaque` |
| F17 | line 351 | fail | `F17.add-parents` |
| F17 | line 368 | fail | `F17.parent-children` |
| F17 | line 383 | fail | `F17.delete-parent` |
| F17 | line 399 | fail | `F17.lists-independent` |
| F17 | line 415 | fail | `F17.persist-restart` |
| F17 | line 451 | fail | `F17.concurrent-adds` |
| F17 | line 484 | fail | `F17.shared-dir` |
| F17 | line 529 | fail | `F17.ts-client` |
| F17 | line 541 | fail | `F17.corrupted-file` |
| F17 | line 567 | fail | `F17.future-schema` |
| F17 | line 602 | fail | `F17.io-error` |
| F17 | line 630 | fail | `F17.noop-write-readonly` |
| F17 | line 664 | fail | `F17.persistence-location` |
| F18 | line 297 | fail | `F18.agent-schema` |
| F18 | line 311 | fail | `F18.conversation-schema` |
| F18 | line 645 | fail | `F18.ts-client` |
| F18 | line 686 | fail | `F18.experimental-features` |
| F18 | line 718 | fail | `F18.experimental-switch` |
| F18 | line 752 | fail | `F18.experimental-file-changes` |
| F18 | line 777 | fail | `F18.upgrade-from-release` |
| F18 | line 809 | fail | `F18.corrupted-files` |
| F19 | line 464 | fail | `F19.test-stdio` |
| F19 | line 477 | fail | `F19.test-tool-errors` |
| F19 | line 502 | fail | `F19.test-timeout` |
| F19 | line 987 | fail | `F19.disabled-server` |
| F19 | line 1019 | fail | `F19.conversation-tool` |
| F19 | line 1038 | fail | `F19.conversation-tool` |
| F19 | line 1058 | fail | `F19.conversation-tool` |
| F19 | line 1152 | fail | `F19.restart` |
| F19 | line 1172 | fail | `F19.conversation-mcp-add` |
| F19 | line 1200 | fail | `F19.conversation-mcp-add-before-init` |
| F19 | line 1226 | fail | `F19.conversation-mcp-add-errors` |
| F19 | line 1266 | fail | `F19.conversation-mcp-add-restart` |
| F19 | line 1289 | fail | `F19.conversation-mcp-slow-start` |
| F19 | line 1309 | fail | `F19.conversation-mcp-late-failure` |
| F20 | line 251 | fail | `F20.save` |
| F20 | line 322 | fail | `F20.not-found` |
| F20 | line 333 | fail | `F20.name-rules` |
| F20 | line 359 | fail | `F20.corrupt-files` |
| F20 | line 391 | fail | `F20.store-busy` |
| F20 | line 418 | fail | `F20.store-busy-responsive` |
| F20 | line 450 | fail | `F20.profile-limit` |
| F20 | line 472 | fail | `F20.validate-live` |
| F20 | line 489 | fail | `F20.validate-rejects` |
| F20 | line 562 | fail | `F20.validate-quota-exhausted` |
| F20 | line 603 | fail | `F20.validate-unreachable-bounded` |
| F20 | line 622 | fail | `F20.validate-hang-bounded` |
| F20 | line 650 | fail | `F20.activate` |
| F20 | line 666 | fail | `F20.activate-conversation` |
| F20 | line 679 | fail | `F20.activate-acp` |
| F20 | line 697 | fail | `F20.sdk-get-llm` |
| F20 | line 708 | fail | `F20.ts-client` |
| F20 | line 722 | fail | `F20.activate-dangling-provider` |
| F20 | line 747 | fail | `F20.activate-linked-provider` |
| F20 | line 779 | fail | `F20.sdk-get-llm-linked` |
| F20 | line 824 | fail | `F20.persist-restart` |
| F20 | line 840 | fail | `F20.rename` |
| F20 | line 858 | fail | `F20.rename-errors` |
| F20 | line 883 | fail | `F20.delete` |
| F21 | line 173 | fail | `F21.lazy-seed` |
| F21 | line 344 | fail | `F21.not-found` |
| F21 | line 366 | fail | `F21.activate` |
| F21 | line 382 | fail | `F21.activate-corrupt-settings` |
| F21 | line 465 | fail | `F21.delete` |
| F21 | line 491 | fail | `F21.delete-active-acp-reset` |
| F21 | line 518 | fail | `F21.materialize-valid` |
| F21 | line 567 | fail | `F21.materialize-draft` |
| F21 | line 642 | fail | `F21.conversation-start` |
| F21 | line 706 | fail | `F21.launch-additions` |
| F21 | line 745 | fail | `F21.sandbox-metadata` |
| F21 | line 799 | fail | `F21.sandbox-grouping-strategy` |
| F21 | line 888 | fail | `F21.ts-client` |
| F21 | line 958 | fail | `F21.restart` |
| F21 | line 973 | fail | `F21.acp-skill-sourcing` |
| F21 | line 1115 | fail | `F21.ts-payload-types` |
| F22 | line 287 | fail | `F22.activate` |
| F22 | line 305 | fail | `F22.route-classes` |
| F22 | line 338 | fail | `F22.route-direct` |
| F22 | line 357 | fail | `F22.route-missing-profile` |
| F22 | line 384 | fail | `F22.persist-restart` |
| F22 | line 414 | fail | `F22.delete-active-clears` |
| F22 | line 431 | fail | `F22.acp-clears-pointer` |
| F22 | line 450 | fail | `F22.activate-acp` |
| F22 | line 479 | fail | `F22.corrupt-files` |
| F22 | line 504 | fail | `F22.corrupt-settings` |
| F22 | line 559 | fail | `F22.store-busy` |
| F22 | line 595 | fail | `F22.store-busy-responsive` |
| F22 | line 637 | fail | `F22.limit` |
| F22 | line 660 | fail | `F22.ts-client` |
| F23 | line 243 | fail | `F23.catalog-ts-client` |
| F23 | line 258 | fail | `F23.conn-create` |
| F23 | line 317 | fail | `F23.conn-create-validation` |
| F23 | line 367 | fail | `F23.linked-run` |
| F23 | line 395 | fail | `F23.conn-update` |
| F23 | line 420 | fail | `F23.conn-update-validation` |
| F23 | line 522 | fail | `F23.persist-restart` |
| F23 | line 568 | fail | `F23.corrupt-file` |
| F23 | line 590 | fail | `F23.store-busy` |
| F23 | line 670 | fail | `F23.conn-delete` |
| F23 | line 712 | fail | `F23.acp-discovery-errors` |
| F23 | line 776 | fail | `F23.acp-discovery-live` |
| F24 | line 504 | fail | `F24.device-start-offline` |
| F25 | plan entry 3 | blocked | `F25.public-repo` |
| F25 | plan entry 4 | blocked | `F25.marketplace-public` |
| F25 | plan entry 16 | blocked | `F25.install-github` |
| F25 | plan entry 17 | blocked | `F25.install-documented-sources` |
| F25 | plan entry 28 | blocked | `F25.conversation-activation` |
| F25 | plan entry 29 | blocked | `F25.invoke-skill` |
| F25 | line 779 | fail | `F25.ts-client` |
| F26 | line 191 | fail | `F26.catalog-project` |
| F26 | line 218 | fail | `F26.catalog-user-precedence` |
| F26 | line 251 | fail | `F26.install-local` |
| F26 | line 307 | fail | `F26.install-agent-plugins` |
| F26 | line 332 | fail | `F26.install-git` |
| F26 | line 350 | fail | `F26.install-repo-root-name` |
| F26 | line 365 | fail | `F26.install-conflict` |
| F26 | line 381 | fail | `F26.install-errors` |
| F26 | line 410 | fail | `F26.install-github` |
| F26 | line 430 | fail | `F26.install-documented-source` |
| F26 | line 454 | fail | `F26.enable-disable` |
| F26 | line 478 | fail | `F26.name-errors` |
| F26 | line 500 | fail | `F26.refresh` |
| F26 | line 536 | fail | `F26.self-heal` |
| F26 | line 566 | fail | `F26.refresh-unfetchable` |
| F26 | line 594 | fail | `F26.uninstall` |
| F26 | line 617 | fail | `F26.conversation-ambient` |
| F26 | line 647 | fail | `F26.conversation-disabled` |
| F26 | line 676 | fail | `F26.conversation-resume-disabled` |
| F26 | line 736 | fail | `F26.restart-persist` |
| F26 | line 757 | fail | `F26.marketplace-local` |
| F26 | line 803 | fail | `F26.marketplace-cache` |
| F26 | line 826 | fail | `F26.ts-client` |
| F26 | line 874 | fail | `F26.marketplace-disabled` |
| F26 | line 907 | fail | `F26.marketplace-public` |
| F27 | plan entry 29 | blocked | `F27.browser-playwright-path` |
| F27 | plan entry 30 | blocked | `F27.browser-probe` |
| F27 | line 314 | fail | `F27.child-conversation-tool` |
| F27 | line 348 | fail | `F27.hooks-project` |
| F27 | line 361 | fail | `F27.hooks-formats` |
| F27 | line 376 | fail | `F27.hooks-absent` |
| F27 | line 393 | fail | `F27.hooks-invalid` |
| F27 | line 425 | fail | `F27.subagents-project` |
| F27 | line 443 | fail | `F27.subagents-user` |
| F27 | line 459 | fail | `F27.subagents-precedence` |
| F27 | line 474 | fail | `F27.subagents-invalid` |
| F27 | line 489 | fail | `F27.subagents-bad-skill` |
| F27 | line 511 | fail | `F27.hooks-conversation` |
| F27 | line 534 | xfail | `F27.hooks-conversation` |
| F27 | line 557 | fail | `F27.hooks-not-automatic` |
| F27 | line 570 | fail | `F27.hooks-block` |
| F27 | line 627 | fail | `F27.client-tool-call` |
| F27 | line 684 | fail | `F27.agent-definitions` |
| F27 | line 711 | fail | `F27.custom-tool-modules` |
| F27 | line 756 | fail | `F27.tool-schema-keywords` |
| F27 | line 815 | fail | `F27.import-modules` |
| F27 | line 865 | fail | `F27.custom-tool-missing-on-resume` |
| F27 | line 928 | fail | `F27.browser-disabled-launch` |
| F27 | line 953 | fail | `F27.browser-disabled` |
| F27 | line 969 | fail | `F27.server-info-browser-disabled` |
| F28 | line 690 | fail | `F28.ts-client` |
| F28 | line 876 | fail | `F28.restart-persistence` |
| F28 | line 897 | fail | `F28.uninstall` |
| F30 | line 129 | fail | `F30.models-list` |
| F30 | line 199 | fail | `F30.chat-basic` |
| F30 | line 227 | fail | `F30.inner-gateway-run` |
| F30 | line 243 | fail | `F30.active-agent-profile` |
| F30 | line 289 | fail | `F30.chat-system-suffix` |
| F30 | line 312 | fail | `F30.chat-latest-user-only` |
| F30 | line 328 | fail | `F30.chat-stream` |
| F30 | line 364 | fail | `F30.chat-reuse-header` |
| F30 | line 397 | fail | `F30.chat-reuse-after-restart` |
| F30 | line 415 | fail | `F30.chat-header-new-id` |
| F30 | line 436 | fail | `F30.chat-reuse-keeps-llm` |
| F30 | line 468 | fail | `F30.chat-usage-per-request` |
| F30 | line 506 | fail | `F30.chat-reuse-concurrent` |
| F30 | line 552 | fail | `F30.direct-event-during-turn-409` |
| F30 | line 600 | fail | `F30.chat-reuse-direct-run-409` |
| F30 | line 639 | fail | `F30.chat-reuse-paused` |
| F30 | line 672 | fail | `F30.chat-agent-tools` |
| F30 | line 732 | fail | `F30.corrupt-settings-409` |
| F30 | line 762 | fail | `F30.observability-headers` |
| F30 | line 870 | fail | `F30.chat-run-limit-429` |
| F30 | line 901 | fail | `F30.chat-reuse-run-limit-429` |
| F30 | line 1053 | fail | `F30.responses-basic` |
| F30 | line 1087 | fail | `F30.responses-stateless-replay` |
| F30 | line 1152 | fail | `F30.openai-sdk` |
| F31 | line 239 | fail | `F31.crash-tool-call` |
| F31 | line 272 | fail | `F31.crash-parallel-tool-calls` |
| F31 | line 323 | fail | `F31.state-survives-restarts` |
| F31 | line 575 | fail | `F31.idle-eviction` |
| F31 | line 609 | fail | `F31.eviction-skips-busy` |
| F31 | line 633 | fail | `F31.create-capacity` |
| F31 | line 784 | fail | `F31.storage-retention` |
| F31 | line 904 | fail | `F31.search-unreadable-record` |
| F32 | line 129 | fail | `F32.events-post` |
| F32 | line 158 | fail | `F32.conversation-created` |
| F32 | line 170 | fail | `F32.events-full-state` |
| F32 | line 214 | fail | `F32.events-no-deltas` |
| F32 | line 227 | fail | `F32.buffer-size` |
| F32 | line 247 | fail | `F32.buffer-stranded` |
| F32 | line 262 | fail | `F32.flush-on-close` |
| F32 | line 290 | fail | `F32.flush-delay` |
| F32 | line 325 | fail | `F32.backpressure` |
| F32 | line 389 | fail | `F32.slow-receiver` |
| F32 | line 416 | fail | `F32.env-config` |
| F32 | line 469 | fail | `F32.telemetry-conversation` |
| F32 | line 517 | fail | `F32.telemetry-usage-buckets` |
| F32 | line 528 | fail | `F32.telemetry-conversation-failed` |
| F32 | line 703 | fail | `F32.deferred-init` |
| F33 | line 291 | fail | `F33.workspace-exec` |
| F33 | line 359 | fail | `F33.workspace-background` |
| F33 | line 387 | fail | `F33.workspace-files` |
| F33 | line 422 | fail | `F33.workspace-git` |
| F33 | line 445 | fail | `F33.workspace-settings` |
| F33 | line 474 | fail | `F33.async-workspace` |
| F33 | line 527 | fail | `F33.conversation-create` |
| F33 | line 551 | fail | `F33.conversation-create-request` |
| F33 | line 598 | fail | `F33.conversation-create-profile` |
| F33 | line 681 | fail | `F33.workspace-runtime-lifecycle` |
| F33 | line 771 | fail | `F33.conversation-callbacks`, `F33.conversation-run`, `F33.conversation-stats` |
| F33 | line 808 | fail | `F33.conversation-stop-hook` |
| F33 | line 861 | fail | `F33.client-tools` |
| F33 | line 924 | fail | `F33.conversation-streaming` |
| F33 | line 969 | fail | `F33.conversation-streaming-state` |
| F33 | line 981 | fail | `F33.completion-logs` |
| F33 | line 1022 | fail | `F33.conversation-attach` |
| F33 | line 1066 | fail | `F33.conversation-attach-large` |
| F33 | line 1134 | fail | `F33.conversation-state-reread` |
| F33 | line 1174 | fail | `F33.conversation-ask-title` |
| F33 | line 1212 | fail | `F33.conversation-fork` |
| F33 | line 1247 | fail | `F33.conversation-fork-branch` |
| F33 | line 1296 | fail | `F33.conversation-plugins-tag` |
| F33 | line 1358 | fail | `F33.conversation-pause` |
| F33 | line 1393 | fail | `F33.conversation-interrupt` |
| F33 | line 1449 | fail | `F33.conversation-run-timeout` |
| F33 | line 1484 | fail | `F33.conversation-run-join-long-tool` |
| F33 | line 1536 | fail | `F33.conversation-stuck` |
| F33 | line 1613 | fail | `F33.conversation-run-error` |
| F33 | line 1644 | fail | `F33.ws-unavailable` |
| F33 | line 1713 | fail | `F33.conversation-reconnect` |
| F33 | line 1757 | fail | `F33.conversation-reconnect-callbacks` |
| F33 | line 1825 | fail | `F33.conversation-restart` |
| F33 | line 1857 | fail | `F33.custom-tool-module` |
| F33 | line 1985 | fail | `F33.custom-tool-module-unimportable` |
| F33 | line 2023 | fail | `F33.conversation-close` |
| F34 | line 265 | fail | `F34.server-client` |
| F34 | line 313 | fail | `F34.http-errors` |
| F34 | line 352 | fail | `F34.workspace-exec` |
| F34 | line 381 | fail | `F34.workspace-files` |
| F34 | line 414 | fail | `F34.workspace-binary-download` |
| F34 | line 472 | fail | `F34.workspace-git` |
| F34 | line 510 | fail | `F34.workspace-git-types` |
| F34 | line 545 | fail | `F34.bash-client` |
| F34 | line 594 | fail | `F34.bash-websocket` |
| F34 | line 626 | fail | `F34.workspace-session` |
| F34 | line 655 | fail | `F34.conversation-create` |
| F34 | line 686 | fail | `F34.conversation-run` |
| F34 | line 763 | fail | `F34.events-list` |
| F34 | line 800 | fail | `F34.events-unknown-id` |
| F34 | line 828 | fail | `F34.events-search-kind` |
| F34 | line 853 | fail | `F34.event-stream` |
| F34 | line 907 | fail | `F34.ws-callback-client` |
| F34 | line 938 | fail | `F34.conversation-controls` |
| F34 | line 961 | fail | `F34.manager` |
| F34 | line 1002 | fail | `F34.manager-batch-over-limit` |
| F34 | line 1040 | fail | `F34.manager-update-result` |
| F34 | line 1066 | fail | `F34.manager-create-options` |
| F34 | line 1099 | fail | `F34.manager-acp` |
| F34 | line 1135 | fail | `F34.conversation-branching` |
| F34 | line 1280 | fail | `F34.hooks-client` |
| F34 | line 1308 | fail | `F34.mcp-client` |
| F34 | line 1336 | fail | `F34.restart-reload` |
| F34 | line 1359 | fail | `F34.event-stream-reconnect` |
| F34 | line 1392 | fail | `F34.event-stream-reconnect-native` |
| F34 | line 1424 | fail | `F34.events-batch-post` |
| F34 | line 1455 | fail | `F34.load-plugin` |
| F34 | line 1491 | fail | `F34.git-commits` |
| F34 | line 1530 | fail | `F34.file-archive` |
| F34 | line 1547 | fail | `F34.init-client` |
| F34 | line 1638 | fail | `F34.version-gate-old` |
| F36 | plan entry 11 | blocked | `F36.start-member` |
| F36 | plan entry 13 | blocked | `F36.attention` |
| F36 | plan entry 14 | blocked | `F36.remove-conversation` |
| F36 | plan entry 16 | blocked | `F36.message-rest` |
| F36 | plan entry 17 | blocked | `F36.turn` |
| F36 | plan entry 18 | blocked | `F36.reaction` |
| F36 | plan entry 19 | blocked | `F36.resolved` |
| F36 | plan entry 20 | blocked | `F36.auto-resolve` |
| F36 | plan entry 21 | blocked | `F36.needs-you` |
| F36 | plan entry 22 | blocked | `F36.judge-failed` |
| F36 | plan entry 23 | blocked | `F36.pull-requests` |
| F36 | plan entry 24 | blocked | `F36.self-resolve` |
| F36 | plan entry 26 | blocked | `F36.artifacts-tool` |
| F36 | plan entry 28 | blocked | `F36.memory-tool` |
| F36 | plan entry 33 | blocked | `F36.tool-start-and-list` |
| F36 | plan entry 34 | blocked | `F36.wake` |
| F36 | plan entry 35 | blocked | `F36.read` |
| F36 | plan entry 36 | blocked | `F36.usage` |
| F36 | plan entry 37 | blocked | `F36.tool-message` |
| F36 | plan entry 38 | blocked | `F36.mention` |
| F36 | plan entry 39 | blocked | `F36.from-conversation` |
| F36 | plan entry 41 | blocked | `F36.restore` |
| F36 | plan entry 42 | blocked | `F36.flag-off-tools` |
| F36 | line 770 | fail | `F36.runtime-env` |
| F36 | line 793 | fail | `F36.delete` |
| F36 | line 994 | fail | `F36.corrupted-file` |
| F36 | line 1009 | fail | `F36.summaries` |
| F36 | line 1020 | fail | `F36.archive-record` |
| F37 | plan entry 5 | blocked | `F37.tool` |
| F37 | plan entry 6 | blocked | `F37.rest-default` |
| F37 | line 96 | fail | `F37.flag`, `F37.flag-gates` |
| F37 | line 119 | fail | `F37.rest` |
| F37 | line 131 | fail | `F37.rest-validation` |
| F37 | line 198 | fail | `F37.agent-sees-user-reactions` |
| F37 | line 230 | fail | `F37.rest-active-branch` |
| F37 | line 251 | fail | `F37.ts-client` |
| F37 | line 296 | fail | `F37.runtime-env` |
| F37 | line 318 | fail | `F37.rest-response-parent` |
| F38 | plan entry 3 | blocked | `F38.find` |
| F38 | plan entry 4 | blocked | `F38.read`, `F38.read-only` |
| F39 | plan entry 2 | blocked | `F39.tool` |
| F39 | line 59 | fail | `F39.flag-gates` |
| F39 | line 100 | fail | `F39.agent-sees`, `F39.miss` |
| F39 | line 130 | fail | `F39.reaction-quotes-edit` |
| F40 | line 100 | fail | `F40.flag-gates` |
| F40 | line 114 | fail | `F40.question-event` |
| F40 | line 133 | fail | `F40.answer-errors` |
| F40 | line 156 | fail | `F40.answer` |
| F40 | line 178 | fail | `F40.chat-reply` |
| F40 | line 192 | fail | `F40.stop-hook-waits` |
| F40 | line 216 | fail | `F40.goal-asked` |
| F40 | line 245 | fail | `F40.goal-abandoned-branch` |
| F40 | line 273 | fail | `F40.ts-client` |
| F40 | line 310 | fail | `F40.runtime-env` |
| F41 | line 516 | fail | `F41.ts-client` |
| F42 | plan entry 2 | blocked | `F42.asking` |
| F42 | plan entry 3 | blocked | `F42.resolved` |
| F42 | plan entry 4 | blocked | `F42.reopened` |
| F42 | plan entry 7 | blocked | `F42.client-tags` |
| F42 | plan entry 8 | blocked | `F42.live-on` |
| F42 | plan entry 9 | blocked | `F42.ts-client` |

## In-process SDK

| Family | Recipe bullet | Recorded status | Recipe IDs |
| --- | --- | --- | --- |
| S01 | 22 | blocked | `S01.ask-agent`, `S01.response-dispatch`, `S01.run-to-finish` |
| S01 | 23 | blocked | `S01.message-while-running`, `S01.parallel-tools`, `S01.structured-output`, `S01.stuck-detect` |
| S01 | 24 | blocked | `S01.iterative-refinement` |
| S01 | 25 | blocked | `S01.context-overflow`, `S01.run-to-finish` |
| S01 | 26 | blocked | `S01.image-input` |
| S02 | 4 | fail | `S02.responses-reasoning`, `S02.streaming` |
| S02 | 10 | blocked | `S02.error-mapping` |
| S02 | 26 | blocked | `S02.api-mode`, `S02.completion`, `S02.metrics`, `S02.streaming` |
| S02 | 27 | blocked | `S02.conversation-stats`, `S02.message-formatting`, `S02.metrics`, `S02.streaming` |
| S02 | 28 | blocked | `S02.error-mapping` |
| S02 | 29 | blocked | `S02.anthropic-thinking`, `S02.responses-reasoning` |
| S03 | 2 | fail | `S03.registry-stats-wiring` |
| S03 | 10 | fail | `S03.model-router-before-first-run` |
| S03 | 22 | blocked | `S03.registry-stats-wiring`, `S03.switch-profile` |
| S03 | 23 | blocked | `S03.fallback-transient`, `S03.profile-save-load`, `S03.registry-crud` |
| S03 | 24 | blocked | `S03.multimodal-router-images`, `S03.route-task-to-model`, `S03.switch-llm-tool`, `S03.switch-profile` |
| S03 | 25 | blocked | `S03.subscription-login` |
| S04 | 25 | fail | `S04.goal-asked-branch` |
| S04 | 26 | fail | `S04.interactive-terminal` |
| S04 | 32 | blocked | `S04.factory`, `S04.final-response`, `S04.resume` |
| S04 | 33 | blocked | `S04.async-callback`, `S04.pause`, `S04.persist-events`, `S04.resume`, `S04.visualizer-default` |
| S04 | 34 | blocked | `S04.arun-interrupt`, `S04.fork`, `S04.fork-branch`, `S04.goal-loop`, `S04.title-and-tags`, `S04.visualizer-custom` |
| S04 | 35 | blocked | `S04.interactive-terminal` |
| S04 | 36 | blocked | `S04.factory` |
| S05 | 8 | blocked | `S05.events-to-messages`, `S05.json-roundtrip`, `S05.openai-format` |
| S05 | 9 | blocked | `S05.json-roundtrip`, `S05.openai-format` |
| S05 | 10 | blocked | `S05.events-to-messages` |
| S06 | 10 | fail | `S06.soft-vs-hard`, `S06.summarizing-size` |
| S06 | 19 | blocked | `S06.agent-reset`, `S06.context-warnings` |
| S06 | 23 | blocked | `S06.agent-reset` |
| S06 | 24 | blocked | `S06.agent-reset` |
| S06 | 25 | blocked | `S06.manual-condense`, `S06.summarizing-size`, `S06.view-atomicity` |
| S06 | 26 | blocked | `S06.condenser-resume`, `S06.summarizing-size`, `S06.summary-llm-streaming` |
| S06 | 27 | blocked | `S06.memory-load`, `S06.memory-write-path` |
| S06 | 28 | blocked | `S06.context-skills`, `S06.context-suffixes` |
| S06 | 29 | blocked | `S06.context-overflow-request`, `S06.hard-reset`, `S06.soft-vs-hard`, `S06.summarizing-size` |
| S06 | 30 | blocked | `S06.view-atomicity` |
| S07 | 6 | fail | `S07.disabled-skills` |
| S07 | 8 | fail | `S07.marketplace-install` |
| S07 | 10 | fail | `S07.public-skills` |
| S07 | 12 | blocked | `S07.available-skills-prompt`, `S07.invoke-skill-autoattach`, `S07.invoke-skill-run` |
| S07 | 13 | blocked | `S07.keyword-trigger`, `S07.message-suffixes`, `S07.public-skills`, `S07.repo-skill-always-on` |
| S07 | 14 | blocked | `S07.agentskills-load`, `S07.agentskills-trigger`, `S07.invoke-skill-autoattach`, `S07.resources` |
| S07 | 15 | fail | `S07.installed-lifecycle` |
| S07 | 16 | blocked | `S07.marketplace-install` |
| S07 | 17 | blocked | `S07.available-skills-prompt`, `S07.invoke-skill-run` |
| S08 | 6 | fail | `S08.ambient-plugins`, `S08.conversation-attach` |
| S08 | 20 | blocked | `S08.conversation-attach`, `S08.fetch-cache`, `S08.installed-plugins`, `S08.resolved-refs` |
| S08 | 21 | blocked | `S08.agent-plugins-layout`, `S08.conversation-attach` |
| S09 | 4 | fail | `S09.startup-failure-tolerated` |
| S09 | 13 | fail | `S09.session-recovery` |
| S09 | 15 | fail | `S09.observation` |
| S09 | 16 | blocked | `S09.observation`, `S09.schema-conversion`, `S09.stdio-server` |
| S09 | 17 | blocked | `S09.filter-tools-regex`, `S09.observation`, `S09.stdio-server` |
| S10 | 3 | fail | `S10.command-exec` |
| S10 | 8 | blocked | `S10.command-exec`, `S10.post-tool-use`, `S10.stop-hook`, `S10.user-prompt-context` |
| S10 | 9 | blocked | `S10.agent-hook`, `S10.execution-events`, `S10.stop-hook` |
| S10 | 10 | blocked | `S10.prompt-hook` |
| S11 | 2 | fail | `S11.task-persistence`, `S11.task-resume` |
| S11 | 5 | blocked | `S11.task-observability` |
| S11 | 13 | blocked | `S11.delegation-visualizer`, `S11.task-resume`, `S11.task-run` |
| S11 | 14 | blocked | `S11.builtin-agents`, `S11.register-programmatic`, `S11.task-metrics` |
| S11 | 15 | blocked | `S11.definition-factory` |
| S12 | 4 | blocked | `S12.end-to-end-refinement`, `S12.result-on-events` |
| S12 | 5 | blocked | `S12.api-evaluate`, `S12.end-to-end-refinement` |
| S14 | 5 | fail | `S14.terminal-input-encoding` |
| S14 | 7 | fail | `S14.terminal-timeout` |
| S14 | 8 | fail | `S14.terminal-exec` |
| S14 | 13 | blocked | `S14.terminal-windows` |
| S14 | 17 | fail | `S14.glob` |
| S14 | 20 | blocked | `S14.file-editor-edit`, `S14.shared-working-dir`, `S14.terminal-exec` |
| S14 | 21 | blocked | `S14.apply-patch`, `S14.gemini-file-tools`, `S14.preset-gpt5-gemini` |
| S14 | 22 | blocked | `S14.apply-patch`, `S14.file-editor-edit`, `S14.file-editor-view`, `S14.gemini-file-tools`, `S14.terminal-exec`, `S14.terminal-interactive` |
| S15 | 1 | fail | `S15.action-routing`, `S15.cleanup`, `S15.interact`, `S15.navigate-and-read`, `S15.observation`, `S15.prompt-guidance`, `S15.recording-start-stop`, `S15.storage`, `S15.tabs`, `S15.toolset-create` |
| S15 | 2 | fail | `S15.tabs` |
| S15 | 3 | blocked | `S15.chromium-detection`, `S15.degrade-on-failure`, `S15.prompt-guidance` |
| S15 | 4 | fail | `S15.cleanup`, `S15.shared-executor` |
| S15 | 6 | fail | `S15.action-routing`, `S15.cleanup`, `S15.session-recovery` |
| S15 | 7 | blocked | `S15.recording-start-stop`, `S15.recording-storage` |
| S15 | 9 | blocked | `S15.interact`, `S15.navigate-and-read` |
| S15 | 10 | blocked | `S15.navigate-and-read`, `S15.recording-start-stop`, `S15.recording-storage` |
| S16 | 7 | blocked | `S16.plan-then-execute`, `S16.planning-agent` |
| S16 | 8 | blocked | `S16.oracle-consult` |
| S16 | 9 | blocked | `S16.tom-consult`, `S16.tom-sleeptime` |
| S16 | 10 | blocked | `S16.workflow-fan-out`, `S16.workflow-toolset` |
| S16 | 12 | blocked | `S16.reactions` |
| S16 | 14 | blocked | `S16.message-edit-event`, `S16.message-edit-tool` |
| S16 | 17 | blocked | `S16.ask-user-tool` |
| S17 | 4 | fail | `S17.schema-constraints` |
| S17 | 9 | blocked | `S17.custom-tool-definition`, `S17.tool-set` |
| S17 | 10 | blocked | `S17.client-tool-ack`, `S17.client-tools-conversation` |
| S18 | 2 | fail | `S18.async-remote`, `S18.remote-alive`, `S18.remote-client`, `S18.remote-command-exec`, `S18.remote-files-git` |
| S18 | 6 | fail | `S18.repos-and-skills` |
| S18 | 8 | blocked | `S18.conversation-binding`, `S18.remote-command-exec`, `S18.remote-settings` |
| S18 | 9 | blocked | `S18.docker-dev-build`, `S18.docker-lifecycle`, `S18.docker-start` |
| S18 | 10 | blocked | `S18.api-remote-lifecycle`, `S18.api-remote-start`, `S18.cloud-sandbox` |
| S18 | 11 | blocked | `S18.conversation-binding`, `S18.remote-command-exec`, `S18.workspace-factory` |
| S18 | 12 | blocked | `S18.agent-sandbox`, `S18.apptainer` |
| S19 | 1 | fail | `S19.condenser-settings`, `S19.retired-switches`, `S19.settings-create-agent`, `S19.settings-roundtrip`, `S19.settings-tools`, `S19.tool-concurrency-persona`, `S19.verification-settings` |
| S19 | 2 | fail | `S19.acp-settings`, `S19.apply-diff`, `S19.conversation-settings`, `S19.schema-export`, `S19.schema-migrations`, `S19.subscription-llm-settings`, `S19.validate-dispatch` |
| S19 | 3 | blocked | `S19.subscription-llm-settings` |
| S19 | 5 | blocked | `S19.acp-providers-catalog` |
| S19 | 6 | fail | `S19.persisted-baselines` |
| S19 | 7 | fail | `S19.persisted-baselines`, `S19.pypi-baseline-gate` |
| S19 | 12 | blocked | `S19.condenser-settings`, `S19.settings-create-agent`, `S19.settings-roundtrip`, `S19.settings-tools` |
| S20 | 12 | blocked | `S20.llm-span`, `S20.llm-span-content`, `S20.root-span`, `S20.step-and-tool-spans` |
| S20 | 13 | blocked | `S20.laminar-init`, `S20.root-span` |
| S21 | 5 | fail | `S21.npx-cache-warm` |
| S21 | 14 | blocked | `S21.provider-registry` |
| S21 | 15 | blocked | `S21.handshake-live`, `S21.provider-registry` |
| S21 | 16 | blocked | `S21.ask-agent`, `S21.live-turn`, `S21.step`, `S21.usage-cost` |
