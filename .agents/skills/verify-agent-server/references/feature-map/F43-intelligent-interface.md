# Intelligent interface helper

The server stores the Helper's saved LLM profile and daily spending limit,
and reports the Helper's status and usage. The test route checks whether the
selected profile answers. Clients request suggestions for the most recent
agent reply in a conversation.

Source: `openhands-agent-server/openhands/agent_server/intelligent_ui.py`, `openhands-agent-server/openhands/agent_server/intelligent_ui_router.py`

Routes: `GET /api/settings/intelligent-ui`, `PATCH /api/settings/intelligent-ui`, `POST /api/settings/intelligent-ui/test`, `POST /api/conversations/{conversation_id}/suggested-replies`

## Sub-features

- `F43.settings`: with Intelligent interface enabled on a fresh server, settings show the Helper off, its daily limit at 0.25, zero use today and this week, and the available profile choices.
- `F43.limit`: a non-negative daily limit persists after restart. A negative limit or unknown profile is rejected without changing it.
- `F43.test-without-profile`: testing with no profile selected returns `ok: false`, with the Helper still off and no use recorded.
- `F43.no-reply`: a conversation that has never received an agent message returns an empty list of suggestions and no event ID.

## How to get to it (agent POV)

- Read or patch `/api/settings/intelligent-ui`. Patch `helper_profile` with a saved profile name or `null` to turn it off. Send only the fields being changed.
- `POST /api/settings/intelligent-ui/test` tests the selected profile and returns its updated status.
- `POST /api/conversations/{conversation_id}/suggested-replies` returns suggestions and the agent message's event ID when there is a reply to answer.

## Driving it with control-agent-server

Preconditions: a fresh isolated run has passed `doctor`.

- **Feature gate and fresh settings (`F43.settings`).**
  ```sh
  control-agent-server api GET /api/settings/intelligent-ui --expect 404 \
    --check detail contains 'intelligent interface is turned off'
  control-agent-server api PATCH /api/settings/experimental/intelligent_ui --json '{"enabled":true}' \
    --expect 200 --check enabled eq true
  control-agent-server api GET /api/settings/intelligent-ui --expect 200 \
    --check helper.status eq off --check helper.profile eq null --check daily_limit eq 0.25 \
    --check spend.today_uses eq 0 --check spend.week_uses eq 0 --check choices len-eq 0 \
    --save F43.settings/defaults
  ```
- **Update and persist the limit (`F43.limit`).**
  Requires: `F43.settings`
  ```sh
  control-agent-server api PATCH /api/settings/intelligent-ui --json '{"daily_limit":0.15}' \
    --expect 200 --check daily_limit eq 0.15 --check helper.status eq off
  control-agent-server api PATCH /api/settings/intelligent-ui --json '{"daily_limit":-1}' --expect 422
  control-agent-server api PATCH /api/settings/intelligent-ui --json '{"helper_profile":"qa-missing"}' --expect 422
  control-agent-server restart
  control-agent-server api GET /api/settings/intelligent-ui --expect 200 \
    --check daily_limit eq 0.15 --check helper.status eq off --save F43.limit/restart
  ```
- **Test with no profile (`F43.test-without-profile`).**
  Requires: `F43.settings`
  ```sh
  control-agent-server api POST /api/settings/intelligent-ui/test --expect 200 \
    --check ok eq false --check settings.helper.status eq off --check settings.spend.today_uses eq 0 \
    --save F43.test-without-profile/off
  ```
- **No suggestion before the first reply (`F43.no-reply`).**
  Requires: `F43.settings`
  ```sh
  CID=$(control-agent-server conversation start --no-run --placeholder-agent --tools none --no-autotitle --print-id)
  control-agent-server api POST "/api/conversations/$CID/suggested-replies" --expect 200 \
    --check replies len-eq 0 --check for_event_id eq null --save F43.no-reply/empty
  ```

## Gotchas

- These recipes require no model. A successful model call, spending limit
  resets, failing and recovered profiles, and generating and caching replies
  require additional evidence.
