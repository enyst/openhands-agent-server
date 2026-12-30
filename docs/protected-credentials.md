# Explicit protected credentials

Requires [Experimental front #126](https://github.com/enyst/openhands-experimental/pull/126)
and a separate trusted OS user. Read its front/EGRESS.md first. No service,
migration, member authentication or network policy is activated by this patch.
Only the Node process can register or revoke native credentials. The server,
tools and shell live together on the untrusted side.

## Opt in deliberately

1. Set OH_EGRESS_SOCKET to the absolute path of the dedicated Unix socket on
   the agent service. This setting contains no key. Keep all real credentials
   out of the service environment, homes, files and existing tmux sessions.
   Do not reuse tokens or sessions that already had access to the agent.
2. Register on the trusted side. Handle only the returned reference in
   Settings or via the existing authenticated API. Never paste the real
   credential into Canvas, a message, the server or a shell command.
   The ordinary Secrets form is still an agent-side store. A write member
   or scoped application key must have access to the operation as before.
3. For GitHub, save the reference as GITHUB_TOKEN under Settings → Secrets
   (PUT /api/settings/secrets). Start a new conversation with that secret
   in scope. Use this explicit request in the shell with tracing disabled.

```sh
printf 'Authorization: Bearer %s\n' "$GITHUB_TOKEN" |
  curl -q --noproxy '*' -fsS --unix-socket "$OH_EGRESS_SOCKET" -H @- http://gate/github/user
```

The command mentions GITHUB_TOKEN so a local LookupSecret gets a fresh
15-minute idle stand-in. Only the local socket uses HTTP. Node selects
the upstream HTTPS destination. Direct gh, git, SSH, arbitrary URLs,
queries, signing and OAuth files are unsupported. Direct readers, including the secret-value endpoint and repository
search, reject protected entries. A reference grants
local use with socket access. Treat it as sensitive and keep it out of logs.
The gate enforces its slot and operation, without per-conversation isolation.

4. For provider chat, create a **new** connection through
   POST /api/llm/provider-connections with display_name, provider `openai`,
   api_key set to the OPENAI_API_KEY reference and no base_url. Save an
   LLM profile through POST /api/profiles/{name} with this llm object,
   substituting the returned connection ID.

```json
{"llm":{"model":"openai/gpt-4o-mini","provider_connection_id":"<id>","api_mode":"chat","stream":false}}
```

Activate via POST /api/profiles/{name}/activate. Local SDK sync and async
chat mint at use. Only standard chat messages and a limited set of options
(see `secret/egress.py`) are forwarded. No Responses, streaming, fallback
strategy, custom endpoint, subscription, managed refresh, ACP, external
runtime or general LiteLLM transport support. Actor Box can implement the
same socket protocol separately. No new UI or automatic migration.

5. Rotate in Node first, then replace the reference and start a fresh
   conversation. To revoke, delete the native entry first, then unlink
   the profile and remove the server connection or named secret. Removing
   an agent-side reference alone leaves existing copies usable. Gate restart
   loses leases. Active commands must resolve again. Deleted or missing
   native credentials fail without a direct provider retry.

Reserved prefixes `gate:v1:` and `ohgate1-` mark references and protected
provider connection IDs. Existing unmarked workflows still put their values
on the agent side. Never mix them with protected slots. Unlinking or deleting
and recreating a record is an explicit opt-out. Revoke at the trusted side
before doing that.

## Verify · F18 settings and secrets, F20 profiles and F23 connections

Use the synthetic fixtures below. No provider account is needed.

* **F18** — PUT the GitHub reference. The listing includes scope `gate:v1`
  and omits the value. For a description-only PUT the reserved instruction
  `gate:v1:keep` preserves the latest matching registration under lock. Missing
  and ordinary entries cannot use it. Renaming a protected slot is unsupported.
  Verify that the old scoped lookup fails after deletion. On an opted-in
  server, an unreadable list must fail the request. An unreadable slot must
  stop a command using it before the terminal executes it. GitHub /user is
  only a synthetic transport smoke and proves no repository access.
* **F23** — Compare the returned and listed IDs. Protected connections use
  `ohgate1-` followed by 32 lowercase hex digits. Ordinary IDs are still 32
  hex digits. PATCH with a replacement reference must succeed. A different
  slot, provider, custom destination or ordinary key must fail.
* **F20** — Validate, save and activate the connection-backed profile. Use
  an OpenHands agent profile pointing to it and POST /api/conversations with
  an initial message. Require a separate non-streaming completion containing
  that message and a successful first turn. The regression uses FastAPI
  TestClient and an in-process gate response. The router test checks both
  protected and ordinary stream defaults in one launch.

The companion Canvas F14 recipe lives in front/EGRESS.md. Local launches
require a successful metadata listing. The gate scope on a LookupSecret
requires a local lease even after the registration disappears.

Use clean local checkouts of both PRs, Node 24, OpenSSL, curl and a synced
server development environment. From this repo with an isolated home and
no inherited credentials, run

```sh
uv run --frozen pytest -q tests/agent_server/test_protected_references.py tests/sdk/launch/test_resolve.py
node ../experimental-egress/__tests__/scripts/egress-pair.mjs .venv/bin/python -m tests.agent_server.verify_egress
```

Adjust the sibling checkout path as needed. The Node parent supplies
synthetic references through stdin. The child uses the FastAPI app in
process with temporary state, checks profile preflight and registry masking, runs a real
TerminalExecutor subprocess with curl, checks refusal after removing
socket configuration, then calls the activated profile's reloaded model
synchronously and asynchronously. Both loopback TLS recipients must confirm
the correct credential in the header only. The native tool is doubled in
memory. The paired test does not exercise browser sign-in, a deployment,
a real provider, actual native storage or OS enforcement. For the Linux
release gate follow the separate two-user checks in front/EGRESS.md.

## Protected HTTPS host slots

An opted-in front may name a protected GET grant OH_HOST_REPORTS, for example.
The name starts with OH_HOST_ followed by one uppercase ASCII letter and up
to 31 uppercase letters, digits or underscores. The existing Settings API
requires an exact name match in a protected reference. Ordinary names and
values are still supported. No new provider profile type or service starts.

Only the paired front's protected host form accepts token input. The server
gets a reference. The first command mentioning the slot can resolve it
through the existing socket. The trusted Node gate checks the current native
generation and exact approved host and path. Missing or disabled grants stop
the command. Do not pass the token as a fallback. Only run the paired HTTPS
recipe inside the disconnected guest with disposable credentials.
