# Ordinary recipe follow-up

This table prioritizes selected ordinary unresolved behaviors on the 2026-12-17 pinned builds. The [branch status appendix](RECIPE-STATUS.md) indexes the wider set of routine non-pass results. Some IDs belong to more than one recipe bullet. The table identifies the affected branch so a passing observation elsewhere does not close it. Model-backed work requires the prescribed provider fixture. Sensitive observations are handled in private triage.

## Server

| Recipe IDs | Status and next check |
| --- | --- |
| `F03.init-child-launcher` | Blocked on the model fixture. Deferred launch and authentication reached ready in the local setup. Replay the child completion. |
| `F04.create-settings`, `F04.create-inline-agent`, `F04.create-agent-profile`, `F04.run-real`, `F04.final-response`, `F04.search-page`, `F04.search-filter`, `F04.restart-persist` | Blocked at shared model setup. Recheck ordinary create, run, paging, and restart on new conversations. The focused archive/count replay covered its own filter only. |
| `F09.switch-llm-before-first-run`, `F09.switch-llm-mid-run`, `F09.switch-llm-mid-run-get`, `F09.acp-model-live`, `F09.acp-effort-live`, `F09.acp-effort-codex`, `F09.ts-client-acp-effort` | Blocked on prescribed model and ACP fixtures. The focused passes cover native reasoning effort, including a synthetic ACP compatibility test, and leave the live switches open. |
| `F17.noop-write-readonly` | Blocked on the immutable-file fixture capability. The other 24 focused bullets passed. |
| `F18.agent-schema`, `F18.experimental-features`, `F18.experimental-switch`, `F18.experimental-file-changes`, `F18.upgrade-from-release` | Needs recipe refresh and replay. Select the non-default condenser for its extra schema fields, refresh the feature inventory against the current catalog, and restore tag access for the released-Server comparison. |
| `F19.test-stdio`, `F19.test-tool-errors`, `F19.test-timeout` | Needs a fresh replay of the ordinary MCP process fixtures. |
| `F21.lazy-seed`, `F21.materialize-valid`, `F21.conversation-start`, `F21.ts-client`, `F21.restart` | Needs replay with the prescribed profile fixture for profile creation, selection, and persistence. |
| `F24.device-start-offline` | Blocked at the uncredentialed device-login challenge. Restore the prescribed fixture. |
| `F25.public-repo`, `F25.marketplace-public`, `F25.install-github`, `F25.install-documented-sources`, `F25.conversation-activation`, `F25.invoke-skill` | Blocked on real public repository or model fixtures. The focused TypeScript check used the declared local marketplace. |
| `F26.catalog-project`, `F26.catalog-user-precedence`, `F26.install-local`, `F26.refresh`, `F26.conversation-ambient` | Needs a fresh plugin fixture replay. Recheck catalog merge, local install and refresh, and agent-visible plugins. |
| `F27.hooks-project`, `F27.subagents-project`, `F27.subagents-user`, `F27.hooks-conversation`, `F27.agent-definitions` | Needs fresh ordinary hook, subagent, and agent-definition fixtures. |
| `F30.models-list`, `F30.chat-basic`, `F30.chat-stream`, `F30.chat-reuse-after-restart`, `F30.responses-basic`, `F30.responses-stateless-replay`, `F30.openai-sdk` | Blocked on the gateway model setup. Recheck the request shapes, streaming, restart, and SDK consumers. |
| `F32.events-post`, `F32.buffer-size`, `F32.flush-on-close`, `F32.slow-receiver`, `F32.telemetry-conversation`, `F32.telemetry-usage-buckets` | Needs fresh loopback webhook and model telemetry fixtures for batching, delivery, and usage. |
| `F34.server-client`, `F34.workspace-files`, `F34.workspace-git`, `F34.conversation-create`, `F34.conversation-run`, `F34.event-stream` | Needs source-built TypeScript and workspace replay, with a prescribed model for conversation turns. |
| `F36.start-member`, `F36.attention`, `F36.auto-resolve`, `F36.tool-start-and-list`, `F36.tool-message`, `F36.usage`, `F36.from-conversation` | Blocked on the model-backed Projects fixtures. The host switch, delete, corrupt-file, summary, and archive checks passed separately. |
| `F37.tool`, `F37.agent-sees-user-reactions`, `F37.ts-client`, `F38.find`, `F38.read` | Needs replay with the current reactions catalog or conversation-search fixtures. |
| `F39.agent-sees`, `F39.miss`, `F39.reaction-quotes-edit`, `F40.question-event`, `F40.answer`, `F40.chat-reply`, `F40.stop-hook-waits`, `F40.goal-asked`, `F40.ts-client` | Blocked on an agent turn that produces the event to consume. Named flags and the F40 runtime tool and route checks passed. |
| `F42.asking`, `F42.resolved`, `F42.reopened`, `F42.client-tags`, `F42.live-on`, `F42.ts-client` | Blocked on the prescribed live Inbox fixtures. Manual state and paging passed. |

## In-process SDK

| Recipe IDs | Status and next check |
| --- | --- |
| `S02.streaming`, `S02.responses-reasoning` | Needs replay. The combined scripted streaming and reasoning bullet failed. |
| `S03.registry-stats-wiring`, `S03.model-router-before-first-run` | Needs replay of the registry statistics and the first routed turn. |
| `S04.goal-asked-branch`, `S04.interactive-terminal` | Needs replay of asking inside a goal and of the interactive terminal exchange. |
| `S06.summarizing-size`, `S06.soft-vs-hard` | Needs replay at the scripted condenser boundaries. |
| `S07.disabled-skills`, `S07.marketplace-install`, `S07.public-skills`, `S07.installed-lifecycle`, `S08.conversation-attach`, `S08.ambient-plugins` | Needs replay with current local skill/plugin fixtures and public catalog access where declared. |
| `S09.startup-failure-tolerated`, `S09.session-recovery`, `S09.observation`, `S10.command-exec` | Needs fresh ordinary process fixtures for startup, recovery, observations, and command execution. |
| `S11.task-resume`, `S11.task-persistence`, `S17.schema-constraints` | The failed assertions overlap documented known behaviors in the task and tool-schema maps. Keep the pinned behavior visible when replaying. |
| `S14.terminal-input-encoding`, `S14.terminal-timeout`, `S14.terminal-exec`, `S14.glob` | Needs a fresh terminal and filesystem replay. |
| `S15.toolset-create`, `S15.navigate-and-read`, `S15.interact`, `S15.tabs`, `S15.storage`, `S15.observation`, `S15.shared-executor`, `S15.session-recovery`, `S15.cleanup` | Needs a working Chromium automation fixture. Three toolset construction units passed, while the full browser lifecycle remained unresolved. |
| `S18.repos-and-skills` | Needs an isolated fixture checkout for repo and Skills discovery. The separate remote file and git fixture passed. |
| `S21.npx-cache-warm` | Blocked during npm/ACP fixture setup. Recheck with the prescribed package cache and provider setup. |
