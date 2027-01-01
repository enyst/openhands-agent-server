# Authentication and workspace sessions

How a consumer proves who it is. A server configured with session API keys
accepts exactly one HTTP credential on its `/api/*` routes, the
`X-Session-API-Key` header, and answers 401 to everything else. Its
WebSockets authenticate with a first frame `{"type": "auth",
"session_api_key": ...}` (the query parameter and header forms are deprecated
but still work). Several keys can be valid at once, so keys can be rotated
without downtime, and a server with no keys is open. A server configured with
issuer public keys (`OH_AUTH_PUBLIC_KEYS_*`) also accepts signed tokens (JWTs
with the `api` scope) on every one of those surfaces: `Authorization: Bearer`
on HTTP and on the socket upgrade, or a first frame `{"type": "auth",
"token": ...}`. That is how a member-session issuer such as the Canvas host
reaches the server without holding the session key. Browsers cannot attach a
header to `<iframe src>` or `<img src>`, so `POST /api/auth/workspace-session`
exchanges the header (or an `api`-scope bearer JWT) for an HttpOnly cookie
holding a random one-hour session token, which only the workspace file routes
honor, and `DELETE` clears it. CORS decides which browser origins may
call the API with credentials.

Two roles, and no owners. A token with the `api:read` scope is a reader (a
read member, or Guest), accepted only from an issuer key whose `scopes` list
`api:read` (`OH_AUTH_PUBLIC_KEYS_0_SCOPES_*`; the default is `api` and `api:read`, so only a key that lists its scopes without `api:read` refuses readers): it reaches every route that reads, and gets 403 on
everything that writes, while keys, the internal credential and `api` tokens
write. A route reads only when its endpoint is marked `@reads`
(`access.py`); every other route writes, whatever its method, so a new route
is closed to readers until it is marked. The `GET`s that hand out a secret or
a credential, read any host file or act with a stored third-party login are
unmarked, and the `POST`s that only query are marked. Its sockets
receive, and every frame it sends is answered with a `Forbidden` error.
Docker runtimes are not used with member sign-in: every route into one
needs write. Once issuer keys are trusted, every write that passes is appended
as one JSON line to `auth_log.jsonl` in the state folder (`OH_PERSISTENCE_DIR`,
by default `~/.openhands`), and a write whose line cannot be saved is refused.

Source: `openhands-agent-server/openhands/agent_server/access.py`, `openhands-agent-server/openhands/agent_server/auth.py`, `openhands-agent-server/openhands/agent_server/jwt_auth.py`, `openhands-agent-server/openhands/agent_server/session_socket.py`, `openhands-agent-server/openhands/agent_server/auth_router.py`, `openhands-agent-server/openhands/agent_server/dependencies.py`, `openhands-agent-server/openhands/agent_server/middleware.py`, `openhands-agent-server/openhands/agent_server/sockets.py`, `openhands-agent-server/openhands/agent_server/config.py`, `openhands-agent-server/openhands/agent_server/env_parser.py`, `openhands-agent-server/openhands/agent_server/__main__.py`, `openhands-sdk/openhands/sdk/utils/command.py`, `openhands-agent-server/openhands/agent_server/workspace_session.py`

Routes: `POST /api/auth/workspace-session`, `DELETE /api/auth/workspace-session`

## Sub-features

- `F02.http-key-required`: with keys configured, `/api/*` routes answer 401 `{"detail": "Unauthorized"}` to a missing or wrong `X-Session-API-Key` and serve requests that carry the run's key.
- `F02.http-header-only`: regular `/api/*` routes accept the key only in the header: the workspace cookie, the `session_api_key` query parameter and `Authorization: Bearer` all get 401.
- `F02.ws-first-frame`: a first frame `{"type": "auth", "session_api_key": K}` authenticates `/sockets/events/{id}`, `/sockets/session/{id}` and `/sockets/bash-events`.
- `F02.ws-first-frame-reject`: a wrong key, a wrong `type`, a missing key or a non-object first frame closes the socket with 4001 `Authentication failed`, before the conversation is looked up.
- `F02.ws-auth-timeout`: a socket that sends no first frame is closed with 4001 after about 10 seconds.
- `F02.ws-legacy-key`: the deprecated `session_api_key` query parameter and `X-Session-API-Key` header still open a socket, and a redundant auth frame sent after them is ignored.
- `F02.ws-legacy-reject`: a wrong legacy key rejects the handshake itself (HTTP 403, no close frame), even when a correct first frame would follow.
- `F02.workspace-session-mint`: `POST /api/auth/workspace-session` answers 204 with an HttpOnly `oh_workspace_session_key` cookie on `Path=/api/conversations`, `SameSite=none; Secure; Partitioned` on a loopback host, and 401 with no cookie without a valid header (the cookie itself cannot mint another).
- `F02.workspace-session-plain-http`: over plain HTTP to a non-loopback host (no `X-Forwarded-Proto: https`) the workspace cookie is minted `SameSite=lax` without `Secure` or `Partitioned`, so browsers store it; the same host over HTTPS gets `SameSite=none; Secure; Partitioned`.
- `F02.workspace-cookie-access`: the minted cookie alone (a cookie jar, no header) loads workspace files until the server restarts, after which it is 401 until a new one is minted; a bogus cookie or no credential gets 401.
- `F02.workspace-session-delete`: `DELETE /api/auth/workspace-session` answers 204 with a `Max-Age=0` cookie on the same path, which drops the cookie from the jar so workspace files are 401 again; 401 without a header.
- `F02.multiple-keys`: every configured key (`OH_SESSION_API_KEYS_0`, `_1`, ...) authenticates HTTP and WebSocket clients; an unlisted key does not.
- `F02.rotate-key`: after a restart with a rotated key, the old key gets 401 on HTTP and 4001 on WebSockets and its workspace cookie stops working, while the new key works and conversations persist.
- `F02.keys-hidden-from-commands`: commands the server runs do not see `OH_SESSION_API_KEYS_*`, `SESSION_API_KEY` or `OH_SECRET_KEY` in their environment.
- `F02.cors-default-origins`: CORS preflights from `localhost` and `127.0.0.1` origins (any port) are allowed with credentials; other origins and `Origin: null` get 400 `Disallowed CORS origin`, and simple responses carry no `Access-Control-Allow-Origin` for them.
- `F02.cors-configured-origins`: `OH_ALLOW_CORS_ORIGINS_*`, `OH_ALLOW_CORS_ORIGIN_REGEX` and `DOCKER_HOST_ADDR` extend the allowed origins after a restart.
- `F02.cors-workspace-routes`: the workspace-session and workspace file routes allow any http(s) origin with credentials but refuse `Origin: null`, and that wildcard does not reach other routes.
- `F02.no-auth-mode`: a server with no keys serves `/api/*` without a header (ignoring any header), accepts sockets without an auth frame, and mints an empty workspace cookie.
- `F02.legacy-env-key`: the legacy `SESSION_API_KEY` variable alone turns authentication on with that key.
- `F02.default-bind`: a server started without `--host` listens on `127.0.0.1` when no session key is configured and on `0.0.0.0` when one is; `--host 0.0.0.0` without a key refuses to start unless `OH_AUTH_DISABLED=true`, which binds and logs a warning.
- `F02.workspace-cookie-root-path`: behind a path prefix (`OH_WEB_URL` with a path), a cookie minted through the prefixed URL is sent back by the browser to the prefixed workspace file URLs.
- `F02.jwt-http`: with an issuer key configured, an `api`-scope token in `Authorization: Bearer` serves `/api/*` routes; an expired token, a wrong audience and an `init`-scope token all get 401.
- `F02.jwt-sockets`: an `api`-scope token opens `/sockets/events/{id}`, `/sockets/session/{id}` and `/sockets/bash-events`, both as a first frame `{"type": "auth", "token": T}` and as `Authorization: Bearer` on the upgrade; an expired token closes with 4001 as a first frame (no command runs) and refuses the handshake (HTTP 403) as a header.
- `F02.jwt-workspace`: workspace file routes accept the bearer token directly, and a token caller can mint the workspace cookie, which ends no later than the token (`Max-Age` at most its remaining lifetime) and opens workspace files alone but no other `/api/*` route; an expired token can neither read nor mint.
- `F02.jwt-openai-gateway`: the OpenAI-compatible `/v1/*` gateway reads its bearer as a session key or an `api`-scope token; an expired token gets 401.
- `F02.role-read-routes`: an `api:read` token reads every route marked `@reads` (most `GET`s): listings, secret names (`GET /api/settings/secrets`), a `POST` that only queries (`POST .../events/batch`), workspace files with the bearer, a workspace cookie it mints, and Git data (diffs, `changes`, `commits`, `commits/{sha}/changes`) and folder listings (`file/search_subdirs`) for paths inside the serving root; for a path outside the root or under a protected path these are 403 for a reader with the plain-words detail, but not for a writer, and a folder listing leaves out the protected folders themselves, for readers and writers alike (`home/.openhands` is never listed). Listing agent profiles as a reader changes nothing: no `default` profile is seeded and the active pointer is returned as stored (a writer's list still repairs it). A reader never gets an LLM's `extra_headers` (they can carry account ids such as `chatgpt-account-id`): `GET /api/settings` and `GET /api/profiles/{name}` leave them out, `GET /api/settings` also leaves them out of `meta_profile_llms`, a conversation's `GET`, search and batch return every LLM (agent, model-router routes, security analyzer) with `extra_headers: null`, and state updates (event reads, `/sockets/events/{id}`, `/sockets/session/{id}`) have none; a writer gets them. Trajectory downloads (`/api/file/download-trajectory/{id}` and the scoped one) are write-only, since the zip is the raw saved state. API keys and AWS keys are `**********` (or empty) for everyone without `X-Expose-Secrets`, which is write-only.
- `F02.role-write-refused`: an `api:read` token gets 403 `{"detail": "This needs write access"}` on every write, including the `GET`s that write (a secret value, `file/download` of any host path, `file/home` (host folder names outside the root), Git search with the stored token), the skill, plugin, sub-agent and hook `POST`s (they load caller-chosen project dirs, org repos and marketplaces) and any request with `X-Expose-Secrets`, before the handler runs; the `/v1/*` gateway does not take read tokens at all (401). Docker runtimes are not used with member sign-in, so every route into one (and its sockets) needs write access, GETs included; there is no read path into a container. The role comes from the endpoint FastAPI serves, not from its path, so it holds on any FastAPI version; the server still pins FastAPI below 0.137 because from 0.137 included routes skip the conversation runtime binding (`RuntimeRouter.add_api_route`) and the write log would record routes without their `/api` prefix.
- `F02.role-sockets`: an `api:read` token opens `/sockets/events/{id}`, `/sockets/session/{id}` and `/sockets/bash-events` and receives, but each frame it sends is answered with an error frame (`ServerErrorEvent`, `error`, `BashError`) with code `Forbidden`, the socket stays open, and no message is sent and no command runs. A token's socket is closed with 4001 `Token expired` when the token lapses, idle or not, so a removed or demoted member must reconnect with a fresh token.
- `F02.role-idle`: a reader never wakes a conversation that is not running. Its event reads (`events/search`, `count`, `{event_id}`, `batch`) come from the saved history, and its workspace files from the saved record. Runtime routes (Git, bash history, trajectory), `agent_final_response`, `model_router` and a project transcript get 409 `This conversation is not running. Its history can still be read.`. `/sockets/events/{id}` and `/sockets/session/{id}` close with 1013 `conversation_not_running` (4004 when the conversation doesn't exist). Once a writer wakes the conversation, the reader's next socket attaches.
- `F02.write-log`: once issuer keys are trusted (`OH_AUTH_PUBLIC_KEYS_*`; a `--jwt-issuer` run's log is `<run>/home/.openhands/auth_log.jsonl`), each write that passes the role check (HTTP, or a socket frame as method `WS`) appends one line: time, credential kind, token subject, the token's display name (its `name` claim, so a member's writes read by name; `null` without one), method, route template and path parameters, never bodies, queries or secret values; reads add nothing. When the line cannot be saved the write is refused with 503 and reads still work. There is no setting for its location, and a server without issuer keys keeps no such log.
- `F02.message-author`: a user message sent with a signed token, over REST or either conversation socket, is saved with `author: {"id": <token subject>, "name": <its name claim>}`; `sender` stays `null`, so the message still counts as the user's own. An `author` in the request body is ignored. Without a member token (a session key, the server's own calls) the field is absent.
- `F02.on-behalf-of`: an agent (token subject `member:agent:...`), such as a Slack bridge, names the outside person a REST request is for in `X-OpenHands-On-Behalf-Of: id=slack%3AU123&name=Dana` (URL-encoded). That person becomes the message's `author` (posted messages, a new conversation's first message, answers), and the write-log line keeps the agent as `subject`/`name` and the person as `on_behalf_of: {"id", "name"}`. Without the header the agent is the author. Anyone else sending it gets 403 `Only an agent may post on someone's behalf`; an id without a platform prefix, a `member:` or `conversation:` id, or a missing name gets 422. Refused requests save and log nothing. Sockets do not read it.
- `F02.workspace-session-ipv6-loopback`: a mint reached through the IPv6 loopback (`Host: [::1]:PORT`) gets `Secure; Partitioned`, like `localhost` and `127.0.0.1`.

## How to get to it (agent POV)

- REST: every `/api/*` route takes `X-Session-API-Key` when keys are
  configured. The probes and `/server_info` (F01) and `GET /api/init` need no
  key; the OpenAI-compatible `/v1/*` gateway also accepts
  `Authorization: Bearer` (its own family). An unknown `/api` path is 404 even
  without a key.
- REST: `POST /api/auth/workspace-session` and
  `DELETE /api/auth/workspace-session` (both need the header, no body, 204).
  The cookie is honored only by `GET /api/conversations/{conversation_id}/workspace`
  and `GET /api/conversations/{conversation_id}/workspace/{file_path:path}`
  (the workspace file routes, owned by another family; used here as the
  second view).
- WebSocket: `/sockets/events/{conversation_id}`,
  `/sockets/session/{conversation_id}` and `/sockets/bash-events` share one
  auth helper (`_accept_authenticated_websocket` in `sockets.py`): first frame,
  or the deprecated `?session_api_key=` / `X-Session-API-Key` header.
- SDK: `RemoteWorkspace(host=..., api_key=...)` sends the header on every
  request (`openhands-sdk/openhands/sdk/workspace/remote/remote_workspace_mixin.py`);
  `RemoteConversation`'s event socket sends the first auth frame
  (`remote_conversation.py`, `_client_loop`).
- TypeScript client: `HttpClient` sends `X-Session-API-Key` from `apiKey`;
  `RemoteWorkspace.startWorkspaceSession(conversationId)` and
  `deleteWorkspaceSession()` call the two routes with
  `credentials: 'include'` and return the workspace base URL;
  `ConversationEventStream` authenticates with the first frame, while
  `BashWebSocketClient` still uses the deprecated query parameter.
- Configuration: `OH_SESSION_API_KEYS_0..N` (or `session_api_keys` in the
  config file), legacy `SESSION_API_KEY`; issuer keys
  `OH_AUTH_PUBLIC_KEYS_0_{KID,PUBLIC_KEY,ISSUER,AUDIENCE}` (`auth_public_keys`); CORS: `OH_ALLOW_CORS_ORIGINS_0..N`,
  `OH_ALLOW_CORS_ORIGIN_REGEX`, `DOCKER_HOST_ADDR`; `OH_WEB_URL` with a path
  sets the app's root path.
- Command line: `python -m openhands.agent_server [--host H] [--port 8000]`
  (`__main__.py`). Without `--host` the bind address follows the auth
  posture: loopback without keys, all interfaces with keys.
- Agent Canvas mints the cookie before embedding workspace HTML, images and
  PDFs in iframes from another origin (context only).
- Recipes: `api --auth none|bad|previous` and `--header` drive the HTTP
  cases; `ws listen --auth first-frame|query|header|none|bad` the socket
  cases; a small cookie-jar helper (`curl` through `control-agent-server exec`,
  written in `Preconditions:`) plays the browser for cookies and CORS
  preflights; `restart --env`, `restart --rotate-key` and second servers
  (`launch --new --no-auth`, `launch --new --jwt-issuer`) reach the other
  modes; on a `--jwt-issuer` run, `api --auth jwt|jwt-read|jwt-expired|jwt-wrong-aud|jwt-init-scope`,
  `ws listen --auth jwt-frame|jwt-header|jwt-read-frame|jwt-read-header|jwt-bad-frame|jwt-bad-header` and
  `control-agent-server jwt --print-token` sign tokens with the run's own key; `bind.sh` (also in
  `Preconditions:`) starts the server without the launcher to see its default
  bind address.

## Driving it with control-agent-server

Preconditions:

- A baseline run is live and exported (`launch --new`), `doctor` is ok. No
  LLM profile is needed. `curl` and `jq` are on `PATH`. `tmux` is needed only
  by the recipes that run a command (bash-events frames, `execute_bash_command`);
  each declares `Needs: tmux`, so a machine without it still drives the HTTP,
  cookie and CORS recipes.
- The block below creates a workspace with one HTML file, a conversation on
  it that never runs (`CID`), and `jar.sh`: one browser-like `curl` request
  that keeps cookies in `<run>/private/qa-f02-cookies.txt`, sends the run's
  key only when told `key`, prints headers, body and status, and fails unless
  the status matches and every `has:TEXT` / `lacks:TEXT` (case-insensitive)
  holds. Run it through `control-agent-server exec`, which injects
  `AGENT_SERVER_URL` and `SESSION_API_KEY` for the chosen run.
- It also writes `bind.sh` for `F02.default-bind`: started inside a private
  network namespace (`unshare -rn`, so nothing outside it can connect, and
  port 8000 is free in every replay), it runs this checkout's server the way
  an operator would (`python -m openhands.agent_server`, no `--host` unless
  given, default port 8000) with its own `HOME` and config and
  `LITELLM_LOCAL_MODEL_COST_MAP=True` (the namespace has no network, and a
  failed cost-map fetch at `import litellm` can crash startup, #6749), waits until
  `/proc/net/tcp` shows the listening socket, stops the server, prints its
  log and `listening on ADDRESS:8000`, and fails if nothing listened.
  Needs `unshare` (util-linux) with unprivileged user namespaces, or root.
- Several bullets restart this run (`restart --env`, `--rotate-key`); the
  environment they add stays for later bullets. Bullets that need another
  server mode launch a second run and stop it when the bullet ends.

  ```sh
  F02="$AGENT_SERVER_VERIFY_RUN/fixtures/qa-f02"
  F02_WS="$AGENT_SERVER_VERIFY_RUN/fixtures/served/qa-f02"
  mkdir -p "$F02" "$F02_WS"
  printf '<p>qa-f02-workspace-file</p>\n' > "$F02_WS/qa-f02.html"
  cat > "$F02/jar.sh" <<'EOF'
  # jar.sh METHOD PATH key|nokey STATUS [has:TEXT|lacks:TEXT]... [-- CURL_ARGS...]
  method=$1 path=$2 auth=$3 want=$4
  shift 4
  checks=()
  while [ $# -gt 0 ] && [ "$1" != "--" ]; do checks+=("$1"); shift; done
  [ "${1:-}" = "--" ] && shift
  if [ "$auth" = key ]; then set -- "$@" -H "X-Session-API-Key: $SESSION_API_KEY"; fi
  jar="$AGENT_SERVER_VERIFY_RUN/private/qa-f02-cookies.txt"
  out=$(curl -sS --noproxy '*' -D - -b "$jar" -c "$jar" -X "$method" -w '\nstatus=%{http_code}\n' "$@" "$AGENT_SERVER_URL$path")
  printf '%s\n' "$out"
  printf '%s\n' "$out" | grep -qx "status=$want" || { echo "FAIL: status is not $want" >&2; exit 1; }
  for c in "${checks[@]}"; do
    case $c in
      has:*) printf '%s\n' "$out" | grep -qiF -- "${c#has:}" || { echo "FAIL: missing ${c#has:}" >&2; exit 1; } ;;
      lacks:*) if printf '%s\n' "$out" | grep -qiF -- "${c#lacks:}"; then echo "FAIL: unexpected ${c#lacks:}" >&2; exit 1; fi ;;
    esac
  done
  EOF
  cat > "$F02/bind.sh" <<'EOF'
  # bind.sh DIR [SERVER_ARGS...], inside `unshare -rn env -i PATH=... QA_F02_PYTHON=...`
  dir=$1; shift
  mkdir -p "$dir/home"
  cd "$dir" || exit 1
  printf '{"preload_tools": false, "enable_vscode": false}\n' > config.json
  HOME="$dir/home" OH_PERSISTENCE_DIR="$dir/home/.openhands" OPENHANDS_AGENT_SERVER_CONFIG_PATH="$dir/config.json" \
    LITELLM_LOCAL_MODEL_COST_MAP=True COLUMNS=400 PYTHONUNBUFFERED=1 "$QA_F02_PYTHON" -m openhands.agent_server "$@" > server.log 2>&1 &
  pid=$!
  addr=
  for _ in $(seq 240); do
    addr=$(awk '$4 == "0A" && $2 ~ /:1F40$/ {print $2}' /proc/net/tcp)
    [ -n "$addr" ] && break
    kill -0 "$pid" 2>/dev/null || break
    sleep 0.5
  done
  kill "$pid" 2>/dev/null
  wait "$pid"
  cat server.log
  case $addr in
    00000000:1F40) echo 'listening on 0.0.0.0:8000' ;;
    0100007F:1F40) echo 'listening on 127.0.0.1:8000' ;;
    *) echo "FAIL: no listening socket on port 8000 (${addr:-none})" >&2; exit 1 ;;
  esac
  EOF
  CID=$(control-agent-server conversation start --no-run --placeholder-agent --tools none --no-autotitle --workspace "$F02_WS" --print-id)
  control-agent-server api GET "/api/conversations/$CID/workspace/qa-f02.html" --expect 200
  ```

- **Key required on HTTP (`F02.http-key-required`).** Call a route without a
  key, with a wrong key, and with the run's key.
  ```sh
  control-agent-server api GET /api/conversations/count --auth none --expect 401 --check detail eq Unauthorized --save F02.http-key-required/no-key
  control-agent-server api GET /api/conversations/count --auth bad --expect 401 --check detail eq Unauthorized --save F02.http-key-required/wrong-key
  control-agent-server api GET "/api/conversations/$CID" --auth none --expect 401
  control-agent-server api GET /api/conversations/count --expect 200 --check . ge 1 --save F02.http-key-required/run-key
  ```
  Both bad calls are 401 `{"detail": "Unauthorized"}`; with the key the count
  is at least 1 (the conversation from `Preconditions:`).
- **Header only (`F02.http-header-only`).** Offer the right key everywhere
  except the header.
  ```sh
  KEY=$(cat "$AGENT_SERVER_VERIFY_RUN/private/session_api_key")
  control-agent-server api GET "/api/conversations/$CID" --auth none --cookie "oh_workspace_session_key=$KEY" --expect 401 --save F02.http-header-only/cookie
  control-agent-server api GET /api/conversations/count --auth none --query "session_api_key=$KEY" --expect 401 --save F02.http-header-only/query
  control-agent-server api GET /api/conversations/count --auth none --header "Authorization: Bearer $KEY" --expect 401 --save F02.http-header-only/bearer
  control-agent-server api GET "/api/conversations/$CID" --expect 200 --check id eq "$CID"
  unset KEY
  ```
  All three are 401. The cookie case matters because the browser sends the
  cookie to every path under `/api/conversations`, including this one.
- **First-frame auth on every socket (`F02.ws-first-frame`).** The CLI's
  default `--auth first-frame` sends `{"type": "auth", "session_api_key": K}`
  first; there is no acknowledgement, so each socket proves it by what it
  sends next.

  Needs: `tmux`
  ```sh
  control-agent-server ws listen "/sockets/events/$CID" --until-kind ConversationStateUpdateEvent --duration 15 --save F02.ws-first-frame/events
  control-agent-server ws listen "/sockets/session/$CID" --query after_seq=-1 --until-kind sync --duration 15 --save F02.ws-first-frame/session
  control-agent-server ws listen /sockets/bash-events --send '{"command":"echo qa-f02-first-frame"}' --until-kind BashOutput --duration 20 --save F02.ws-first-frame/bash
  ```
  The events socket sends a full-state `ConversationStateUpdateEvent`, the
  session socket a `sync` frame, and the bash socket runs the command
  (`BashCommand`, then `BashOutput`).
- **Rejected first frames (`F02.ws-first-frame-reject`).** Wrong key, wrong
  type, missing key, not an object, and a wrong key for a conversation that
  does not exist.
  ```sh
  control-agent-server ws listen "/sockets/events/$CID" --auth bad --expect-close 4001 --duration 10 --save F02.ws-first-frame-reject/events-wrong-key \
    | jq -e '.close.reason == "Authentication failed"'
  control-agent-server ws listen "/sockets/session/$CID" --auth bad --expect-close 4001 --duration 10
  control-agent-server ws listen /sockets/bash-events --auth bad --send '{"command":"echo qa-f02-refused"}' --expect-close 4001 --expect-no-kind BashOutput --duration 10 --save F02.ws-first-frame-reject/bash-wrong-key
  control-agent-server ws listen /sockets/bash-events --auth none --send '{"type":"hello","session_api_key":"x"}' --expect-close 4001 --duration 10 --save F02.ws-first-frame-reject/wrong-type
  control-agent-server ws listen /sockets/bash-events --auth none --send '{"type":"auth"}' --expect-close 4001 --duration 10
  control-agent-server ws listen /sockets/bash-events --auth none --send '[1]' --expect-close 4001 --duration 10
  control-agent-server ws listen /sockets/events/00000000-0000-4000-8000-000000000000 --auth bad --expect-close 4001 --duration 10 --save F02.ws-first-frame-reject/unknown-unauthenticated
  control-agent-server ws listen /sockets/events/00000000-0000-4000-8000-000000000000 --expect-close 4004 --duration 10
  ```
  Every rejection is a close frame with code 4001 and reason
  `Authentication failed`, and a command sent right after a wrong key never
  runs (no `BashOutput`). An unauthenticated socket to an unknown
  conversation also gets 4001; only an authenticated one learns 4004
  `Conversation not found`.
- **Auth timeout (`F02.ws-auth-timeout`).** Connect and say nothing. The
  server's own 10-second timer is under test, so the bullet measures it.
  ```sh
  T0=$SECONDS
  control-agent-server ws listen /sockets/bash-events --auth none --expect-close 4001 --duration 25 --save F02.ws-auth-timeout/silent
  test $((SECONDS - T0)) -ge 9
  test $((SECONDS - T0)) -le 16
  ```
  The close arrives with 4001 after about 10 seconds, not at once and not
  at the end of the 25-second capture.
- **Deprecated query and header keys (`F02.ws-legacy-key`).** Authenticate
  with `?session_api_key=` or the header and send a command as the very
  first frame, then send a redundant auth frame with a wrong key before a
  command.

  Needs: `tmux`
  ```sh
  control-agent-server ws listen /sockets/bash-events --auth query --send '{"command":"echo qa-f02-query"}' --until-kind BashOutput --duration 20 --save F02.ws-legacy-key/query
  control-agent-server ws listen /sockets/bash-events --auth header --send '{"command":"echo qa-f02-header"}' --until-kind BashOutput --duration 20 --save F02.ws-legacy-key/header
  control-agent-server ws listen /sockets/bash-events --auth query --send '{"type":"auth","session_api_key":"qa-f02-ignored"}' --send '{"command":"echo qa-f02-legacy"}' --until-kind BashOutput --duration 20 --save F02.ws-legacy-key/redundant-frame
  control-agent-server ws listen "/sockets/events/$CID" --auth header --until-kind ConversationStateUpdateEvent --duration 15
  ```
  Both legacy forms authenticate at the handshake: a command sent as the
  first frame runs (were the legacy key ignored, that frame would be read as
  a failed auth frame and closed with 4001). The redundant auth frame is
  skipped (its key is never checked) and the command still runs. The server
  logs `session_api_key passed via query param or header is deprecated`
  (wrapped over several log lines). A socket that merely stays open for a
  few seconds proves nothing: an unauthenticated one waits up to 10 seconds
  for its auth frame.
- **Wrong legacy key fails the handshake (`F02.ws-legacy-reject`).** A wrong
  query key, and a wrong query key followed by a correct first frame.
  ```sh
  control-agent-server ws listen /sockets/bash-events --auth none --query session_api_key=qa-f02-wrong --expect-reject 403 --duration 5 --save F02.ws-legacy-reject/wrong-query
  control-agent-server ws listen /sockets/bash-events --auth bad-header --expect-reject 403 --duration 5 --save F02.ws-legacy-reject/wrong-header
  control-agent-server ws listen /sockets/bash-events --query session_api_key=qa-f02-stale --send '{"command":"echo qa-f02-stale"}' \
    --expect-reject 403 --expect-frames 0 --duration 5 --save F02.ws-legacy-reject/stale-query-good-frame
  ```
  The handshake is refused with HTTP 403 (the server closes with 4001 before
  accepting, which the client sees as a rejected upgrade), so there is no
  4001 close frame, and a present legacy key is never overridden by a
  correct first frame.
- **Mint the workspace cookie (`F02.workspace-session-mint`).** Mint with
  the key, without it, with a wrong one, with only the cookie, and with an
  ignored body.
  ```sh
  control-agent-server api POST /api/auth/workspace-session --expect 204 --save F02.workspace-session-mint/loopback \
    | jq -e '.response.headers["set-cookie"] | startswith("oh_workspace_session_key=") and contains("HttpOnly") and contains("Max-Age=3600") and contains("Path=/api/conversations") and contains("SameSite=none") and contains("Secure") and contains("Partitioned")'
  control-agent-server api POST /api/auth/workspace-session --auth none --expect 401 --check detail eq Unauthorized --save F02.workspace-session-mint/no-key \
    | jq -e '.response.headers["set-cookie"] == null'
  control-agent-server api POST /api/auth/workspace-session --auth bad --expect 401 --check detail eq Unauthorized | jq -e '.response.headers["set-cookie"] == null'
  KEY=$(cat "$AGENT_SERVER_VERIFY_RUN/private/session_api_key")
  control-agent-server api POST /api/auth/workspace-session --auth none --cookie "oh_workspace_session_key=$KEY" --expect 401 --save F02.workspace-session-mint/cookie-only
  unset KEY
  control-agent-server api POST /api/auth/workspace-session --json '{"ignored": true}' --expect 204
  ```
  The cookie value is a random session token, not the session key (the CLI
  prints it redacted); the 401 responses set no cookie. The route sits in the header-only group,
  so a cross-site request that carries only the cookie cannot mint or renew
  it.
- **The cookie alone opens workspace files (`F02.workspace-cookie-access`).**
  The browser flow: mint into the jar, then load the file with no header.
  A restart drops the in-memory sessions, so the old cookie is 401 until the
  client mints again.
  ```sh
  control-agent-server exec --save F02.workspace-cookie-access/mint -- bash "$F02/jar.sh" POST /api/auth/workspace-session key 204 'has:set-cookie: oh_workspace_session_key='
  grep -q oh_workspace_session_key "$AGENT_SERVER_VERIFY_RUN/private/qa-f02-cookies.txt"
  control-agent-server exec --save F02.workspace-cookie-access/file-with-cookie -- bash "$F02/jar.sh" GET "/api/conversations/$CID/workspace/qa-f02.html" nokey 200 'has:qa-f02-workspace-file'
  control-agent-server restart
  control-agent-server exec --save F02.workspace-cookie-access/after-restart -- bash "$F02/jar.sh" GET "/api/conversations/$CID/workspace/qa-f02.html" nokey 401
  control-agent-server exec --save F02.workspace-cookie-access/remint -- bash "$F02/jar.sh" POST /api/auth/workspace-session key 204 'has:set-cookie: oh_workspace_session_key='
  control-agent-server exec --save F02.workspace-cookie-access/after-remint -- bash "$F02/jar.sh" GET "/api/conversations/$CID/workspace/qa-f02.html" nokey 200 'has:qa-f02-workspace-file'
  control-agent-server api GET "/api/conversations/$CID/workspace/qa-f02.html" --auth none --cookie oh_workspace_session_key=qa-f02-bogus --expect 401 --save F02.workspace-cookie-access/bogus-cookie
  control-agent-server api GET "/api/conversations/$CID/workspace/qa-f02.html" --auth none --expect 401
  control-agent-server api GET "/api/conversations/$CID/workspace/qa-f02.html" --expect 200
  ```
  The file loads with only the cookie; after the restart the old cookie is 401
  (sessions are in memory) and a re-minted one works. A bogus cookie or none
  is 401; the header alone also works.
- **Delete the workspace cookie (`F02.workspace-session-delete`).** Clear it
  through the API, then through the jar.
  ```sh
  control-agent-server api DELETE /api/auth/workspace-session --expect 204 --save F02.workspace-session-delete/delete \
    | jq -e '.response.headers["set-cookie"] | startswith("oh_workspace_session_key=\"\"") and contains("Max-Age=0") and contains("Path=/api/conversations") and contains("HttpOnly")'
  control-agent-server api DELETE /api/auth/workspace-session --auth none --expect 401 --check detail eq Unauthorized
  control-agent-server exec --save F02.workspace-session-delete/jar-delete -- bash "$F02/jar.sh" DELETE /api/auth/workspace-session key 204 'has:max-age=0'
  if grep oh_workspace_session_key "$AGENT_SERVER_VERIFY_RUN/private/qa-f02-cookies.txt"; then false; fi
  control-agent-server exec --save F02.workspace-session-delete/file-after-delete -- bash "$F02/jar.sh" GET "/api/conversations/$CID/workspace/qa-f02.html" nokey 401
  ```
  The clearing cookie has an empty value, `Max-Age=0` and the same path, so
  the jar drops it and the next file request is 401. Deleting still needs
  the header.
- **A second key (`F02.multiple-keys`).** Add `OH_SESSION_API_KEYS_1` and an
  empty third entry with a restart. Both real keys work; the empty entry
  cannot authenticate.

  Needs: `tmux`
  ```sh
  control-agent-server restart --env OH_SESSION_API_KEYS_1=qa-f02-second-key --env OH_SESSION_API_KEYS_2=
  control-agent-server api GET /api/conversations/count --auth none --header 'X-Session-API-Key: qa-f02-second-key' --expect 200 --save F02.multiple-keys/second-key
  control-agent-server api GET /api/conversations/count --expect 200
  control-agent-server api GET /api/conversations/count --auth none --header 'X-Session-API-Key: qa-f02-third-key' --expect 401
  control-agent-server api GET /api/conversations/count --auth none --header 'X-Session-API-Key:' --expect 401 --save F02.multiple-keys/empty-key
  control-agent-server ws listen /sockets/bash-events --auth none --send '{"type":"auth","session_api_key":""}' --expect-close 4001 --duration 10 --save F02.multiple-keys/ws-empty-key
  control-agent-server ws listen /sockets/bash-events --auth none --send '{"type":"auth","session_api_key":"qa-f02-second-key"}' --send '{"command":"echo qa-f02-second"}' --until-kind BashOutput --duration 20 --save F02.multiple-keys/ws-second-key
  control-agent-server doctor
  ```
  Both keys work on HTTP and on the socket; an unlisted or empty key is
  rejected. Empty configured entries are dropped, as fixed in PR #5659.
- **Rotate the key (`F02.rotate-key`).** Mint a cookie with the current key,
  restart with a new one, and try the old key everywhere.

  Needs: `tmux`
  ```sh
  control-agent-server exec -- bash "$F02/jar.sh" POST /api/auth/workspace-session key 204
  control-agent-server exec -- bash "$F02/jar.sh" GET "/api/conversations/$CID/workspace/qa-f02.html" nokey 200 'has:qa-f02-workspace-file'
  control-agent-server restart --rotate-key
  OLD_KEY=$(cat "$AGENT_SERVER_VERIFY_RUN/private/previous_session_api_key")
  control-agent-server api GET /api/conversations/count --auth previous --expect 401 --save F02.rotate-key/old-key
  control-agent-server ws listen /sockets/bash-events --auth none --send '{"type":"auth","session_api_key":"'"$OLD_KEY"'"}' --expect-close 4001 --duration 10 --save F02.rotate-key/ws-old-key
  unset OLD_KEY
  control-agent-server exec --save F02.rotate-key/old-cookie -- bash "$F02/jar.sh" GET "/api/conversations/$CID/workspace/qa-f02.html" nokey 401
  control-agent-server api GET "/api/conversations/$CID" --expect 200 --check id eq "$CID" --save F02.rotate-key/new-key
  control-agent-server ws listen /sockets/bash-events --send '{"command":"echo qa-f02-rotated"}' --until-kind BashOutput --duration 20
  control-agent-server doctor
  ```
  The old key is 401 on HTTP and 4001 on the socket, the cookie minted with
  it (which opened the file just before the restart) no longer opens files,
  and the new key reads the same conversation.
  `doctor` confirms the rotated-out key is rejected.
- **Keys stay out of commands (`F02.keys-hidden-from-commands`).** Run `env`
  through the server (the global bash route) with two indexed keys and a
  secret key configured.

  Needs: `tmux`
  ```sh
  KEY=$(cat "$AGENT_SERVER_VERIFY_RUN/private/session_api_key")
  SECRET=$(cat "$AGENT_SERVER_VERIFY_RUN/private/secret_key")
  control-agent-server api POST /api/bash/execute_bash_command --json '{"command":"env"}' --expect 200 \
    --check exit_code eq 0 --check stdout contains PATH= \
    --check stdout not-contains OH_SESSION_API_KEYS --check stdout not-contains SESSION_API_KEY \
    --check stdout not-contains OH_SECRET_KEY --check stdout not-contains qa-f02-second-key \
    --check stdout not-contains "$KEY" --check stdout not-contains "$SECRET" --save F02.keys-hidden-from-commands/env
  unset KEY SECRET
  ```
  The command's environment has none of the key variables or values (the
  run's current key, the second key from `F02.multiple-keys` and the secret
  key are all set on the server process at this point).
- **Default CORS origins (`F02.cors-default-origins`).** Preflights from
  local origins, a foreign origin and `null`, then a simple request from the
  foreign origin.
  ```sh
  control-agent-server exec --save F02.cors-default-origins/localhost -- bash "$F02/jar.sh" OPTIONS /api/conversations/count nokey 200 \
    'has:access-control-allow-origin: http://localhost:3001' 'has:access-control-allow-credentials: true' -- \
    -H 'Origin: http://localhost:3001' -H 'Access-Control-Request-Method: GET' -H 'Access-Control-Request-Headers: x-session-api-key'
  control-agent-server exec -- bash "$F02/jar.sh" OPTIONS /api/settings nokey 200 'has:access-control-allow-origin: http://127.0.0.1:5173' -- \
    -H 'Origin: http://127.0.0.1:5173' -H 'Access-Control-Request-Method: PATCH'
  control-agent-server exec --save F02.cors-default-origins/foreign -- bash "$F02/jar.sh" OPTIONS /api/conversations/count nokey 400 \
    'has:Disallowed CORS origin' 'lacks:access-control-allow-origin' -- -H 'Origin: https://qa-evil.example' -H 'Access-Control-Request-Method: GET'
  control-agent-server exec -- bash "$F02/jar.sh" OPTIONS /api/conversations/count nokey 400 'has:Disallowed CORS origin' -- \
    -H 'Origin: null' -H 'Access-Control-Request-Method: GET'
  control-agent-server exec --save F02.cors-default-origins/simple-foreign -- bash "$F02/jar.sh" GET /api/conversations/count key 200 \
    'lacks:access-control-allow-origin' -- -H 'Origin: https://qa-evil.example'
  ```
  Local origins are echoed with `access-control-allow-credentials: true`; a
  foreign origin and `null` get 400 `Disallowed CORS origin`, and the simple
  GET from the foreign origin succeeds for a non-browser client but carries
  no `access-control-allow-origin`, so a browser would hide it.
- **Configured CORS origins (`F02.cors-configured-origins`).** Restart with
  one exact origin, one regex and a Docker host address.
  ```sh
  control-agent-server restart --env OH_ALLOW_CORS_ORIGINS_0=https://qa-canvas.example \
    --env 'OH_ALLOW_CORS_ORIGIN_REGEX=https://[a-z0-9-]+\.qa-regex\.example' --env DOCKER_HOST_ADDR=10.254.0.7
  control-agent-server exec --save F02.cors-configured-origins/exact -- bash "$F02/jar.sh" OPTIONS /api/conversations/count nokey 200 \
    'has:access-control-allow-origin: https://qa-canvas.example' -- -H 'Origin: https://qa-canvas.example' -H 'Access-Control-Request-Method: GET'
  control-agent-server exec --save F02.cors-configured-origins/regex -- bash "$F02/jar.sh" OPTIONS /api/conversations/count nokey 200 \
    'has:access-control-allow-origin: https://app-1.qa-regex.example' -- -H 'Origin: https://app-1.qa-regex.example' -H 'Access-Control-Request-Method: GET'
  control-agent-server exec --save F02.cors-configured-origins/docker-host -- bash "$F02/jar.sh" OPTIONS /api/conversations/count nokey 200 \
    'has:access-control-allow-origin: http://10.254.0.7:3000' -- -H 'Origin: http://10.254.0.7:3000' -H 'Access-Control-Request-Method: GET'
  control-agent-server exec -- bash "$F02/jar.sh" OPTIONS /api/conversations/count nokey 400 'has:Disallowed CORS origin' -- \
    -H 'Origin: https://qa-other.example' -H 'Access-Control-Request-Method: GET'
  ```
  The three configured origins are echoed; an unrelated origin is still 400.
- **Workspace routes accept any origin (`F02.cors-workspace-routes`).** The
  cookie routes echo any http(s) origin, but not `null`, and only on those
  paths.
  ```sh
  control-agent-server exec --save F02.cors-workspace-routes/session -- bash "$F02/jar.sh" OPTIONS /api/auth/workspace-session nokey 200 \
    'has:access-control-allow-origin: https://qa-anywhere.example' 'has:access-control-allow-credentials: true' -- \
    -H 'Origin: https://qa-anywhere.example' -H 'Access-Control-Request-Method: POST' -H 'Access-Control-Request-Headers: x-session-api-key'
  control-agent-server exec --save F02.cors-workspace-routes/file -- bash "$F02/jar.sh" OPTIONS "/api/conversations/$CID/workspace/qa-f02.html" nokey 200 \
    'has:access-control-allow-origin: https://qa-anywhere.example' -- -H 'Origin: https://qa-anywhere.example' -H 'Access-Control-Request-Method: GET'
  control-agent-server exec --save F02.cors-workspace-routes/null-origin -- bash "$F02/jar.sh" OPTIONS /api/auth/workspace-session nokey 400 'has:Disallowed CORS origin' -- \
    -H 'Origin: null' -H 'Access-Control-Request-Method: POST'
  control-agent-server exec --save F02.cors-workspace-routes/not-elsewhere -- bash "$F02/jar.sh" OPTIONS "/api/conversations/$CID" nokey 400 'has:Disallowed CORS origin' -- \
    -H 'Origin: https://qa-anywhere.example' -H 'Access-Control-Request-Method: GET'
  ```
  Both cookie routes echo the origin with credentials; `null` is refused,
  and the same origin is refused on the conversation itself.
- **Unauthenticated mode (`F02.no-auth-mode`).** A second server launched
  with `--no-auth`.

  Needs: `tmux`
  ```sh
  NOAUTH=$(control-agent-server launch --new --no-auth --name f02-noauth --print-run)
  trap 'control-agent-server stop --run "$NOAUTH" >/dev/null' EXIT
  control-agent-server api GET /api/conversations/count --run "$NOAUTH" --auth none --expect 200 --save F02.no-auth-mode/no-key
  control-agent-server api GET /api/conversations/count --run "$NOAUTH" --auth none --header 'X-Session-API-Key: qa-f02-anything' --expect 200
  control-agent-server ws listen /sockets/bash-events --run "$NOAUTH" --auth none --send '{"command":"echo qa-f02-open"}' --until-kind BashOutput --duration 20 --save F02.no-auth-mode/ws
  control-agent-server api POST /api/auth/workspace-session --run "$NOAUTH" --auth none --expect 204 --save F02.no-auth-mode/mint \
    | jq -e '.response.headers["set-cookie"] | startswith("oh_workspace_session_key=") and (contains("oh_workspace_session_key=\"\"") | not)'
  control-agent-server api DELETE /api/auth/workspace-session --run "$NOAUTH" --auth none --expect 204
  control-agent-server stop --run "$NOAUTH"
  ```
  Everything answers without a key, any header is ignored, the socket runs
  a command sent as its very first frame, and the minted cookie is empty.
  The second run's evidence lands under its own run directory.
- **Signed tokens (`F02.jwt-http`, `F02.jwt-sockets`, `F02.jwt-workspace`, `F02.jwt-openai-gateway`).**
  A second server launched with `--jwt-issuer`:
  the run holds a P-384 signing key and the server trusts its public half,
  like a deployment whose Canvas host signs member tokens. Like such a
  deployment it has no session key: the server refuses to start with a
  session key while it trusts `api`/`api:read` tokens, so the CLI's default
  `--auth header` and `first-frame` use a writer token. Its `doctor` adds
  an `http-accepts-jwt` check. The refusals themselves
  (`Refusing to start with a session key while member tokens are trusted …`,
  and `Refusing to start without OH_SECRET_KEY while member tokens are
  trusted …`, which `launch --jwt-issuer --no-secret-key` shows in
  `private/server.log`) hold at every entry point: the CLI
  (`tests/agent_server/test_preload_modules.py`), an app built from the
  deployment's config as `uvicorn openhands.agent_server.api:api` does
  (`RuntimeError`), and `POST /api/init` on a dormant server (`422`, stays
  dormant), both in `tests/agent_server/test_jwt_auth.py`. Trust for `init`
  only keeps its session key.

  Needs: `tmux`
  ```sh
  JWT=$(control-agent-server launch --new --jwt-issuer --name f02-jwt --print-run)
  trap 'control-agent-server stop --run "$JWT" >/dev/null' EXIT
  control-agent-server doctor --run "$JWT" | jq -e '.ok and any(.checks[]; .name == "http-accepts-jwt" and .ok)'
  control-agent-server api GET /api/conversations/count --run "$JWT" --auth jwt --expect 200 --save F02.jwt-http/valid
  for mode in jwt-expired jwt-wrong-aud jwt-init-scope; do
    control-agent-server api GET /api/conversations/count --run "$JWT" --auth "$mode" --expect 401 --check detail eq Unauthorized --save "F02.jwt-http/$mode"
  done
  mkdir -p "$JWT/fixtures/served"
  cp -R "$F02_WS" "$JWT/fixtures/served/qa-f02"
  JCID=$(control-agent-server conversation start --run "$JWT" --no-run --placeholder-agent --tools none --no-autotitle --workspace "$JWT/fixtures/served/qa-f02" --print-id)
  for auth in jwt-frame jwt-header; do
    control-agent-server ws listen "/sockets/events/$JCID" --run "$JWT" --auth "$auth" --until-kind ConversationStateUpdateEvent --duration 15 --save "F02.jwt-sockets/events-$auth"
    control-agent-server ws listen "/sockets/session/$JCID" --run "$JWT" --auth "$auth" --query after_seq=-1 --until-kind sync --duration 15 --save "F02.jwt-sockets/session-$auth"
    control-agent-server ws listen /sockets/bash-events --run "$JWT" --auth "$auth" --send '{"command":"echo qa-f02-jwt"}' --until-kind BashOutput --duration 20 --save "F02.jwt-sockets/bash-$auth"
  done
  control-agent-server ws listen /sockets/bash-events --run "$JWT" --auth jwt-bad-frame --send '{"command":"echo qa-f02-jwt-refused"}' --expect-close 4001 --expect-no-kind BashOutput --duration 10 --save F02.jwt-sockets/expired-frame
  control-agent-server ws listen "/sockets/events/$JCID" --run "$JWT" --auth jwt-bad-header --expect-reject 403 --duration 10 --save F02.jwt-sockets/expired-header
  control-agent-server api GET "/api/conversations/$JCID/workspace/qa-f02.html" --run "$JWT" --auth jwt --expect 200 --save F02.jwt-workspace/bearer
  control-agent-server api GET "/api/conversations/$JCID/workspace/qa-f02.html" --run "$JWT" --auth jwt-expired --expect 401
  control-agent-server api POST /api/auth/workspace-session --run "$JWT" --auth jwt-expired --expect 401 | jq -e '.response.headers["set-cookie"] == null'
  control-agent-server api POST /api/auth/workspace-session --run "$JWT" --auth jwt --jar f02-jwt --expect 204 --save F02.jwt-workspace/mint \
    | jq -e '.response.headers["set-cookie"] | capture("Max-Age=(?<age>[0-9]+)").age | tonumber | . > 0 and . <= 300'
  control-agent-server api GET "/api/conversations/$JCID/workspace/qa-f02.html" --run "$JWT" --auth none --jar f02-jwt --expect 200 --save F02.jwt-workspace/cookie
  control-agent-server api GET /api/conversations/count --run "$JWT" --auth none --jar f02-jwt --expect 401
  control-agent-server api GET /v1/models --run "$JWT" --auth jwt --expect 200 --save F02.jwt-openai-gateway/valid
  control-agent-server api GET /v1/models --run "$JWT" --auth jwt-expired --expect 401
  control-agent-server stop --run "$JWT"
  ```
  The valid token reaches every surface; each socket shows it by what it
  sends next (a full-state event, a `sync` frame, a command's output). The
  bad tokens are refused the same way a wrong session key is (the run's key
  may sign `init` tokens, so `jwt-init-scope` is a valid token in the wrong
  scope), and the token-minted cookie is a random value that lasts no longer
  than the token (the CLI signs for 300 seconds) and opens workspace files only.
- **Read and write roles (`F02.role-read-routes`, `F02.role-write-refused`, `F02.role-sockets`, `F02.role-idle`, `F02.write-log`).**
  A second `--jwt-issuer` server, whose key may also sign `api:read` tokens
  (`--auth jwt-read`, the token a read member or Guest gets) and which logs
  writes to `<run>/home/.openhands/auth_log.jsonl`. The run has no session key;
  the CLI's own calls (conversation start) use a writer token.

  Needs: `tmux`
  ```sh
  ROLES=$(control-agent-server launch --new --jwt-issuer --name f02-roles --print-run)
  trap 'control-agent-server stop --run "$ROLES" >/dev/null' EXIT
  LOG="$ROLES/home/.openhands/auth_log.jsonl"
  control-agent-server api GET /api/conversations/count --run "$ROLES" --auth jwt-read --expect 200 --save F02.role-read-routes/get
  control-agent-server api GET /api/settings/secrets --run "$ROLES" --auth jwt-read --expect 200 --save F02.role-read-routes/secret-names
  control-agent-server api PUT /api/settings/secrets --run "$ROLES" --auth jwt --json '{"name":"QA_F02_ROLE","value":"qa-f02-role-value"}' --expect 2xx
  for req in 'PATCH /api/settings' 'POST /api/conversations' 'POST /api/skills' 'POST /api/hooks' 'GET /api/settings/secrets/QA_F02_ROLE' 'GET /api/file/download?path=/proc/self/environ' 'GET /api/file/home' 'GET /api/git/repositories/search?query=x' 'GET /api/marketplaces/catalog' 'GET /api/mcp/oauth/status/qa-job' 'GET /api/vscode/url' 'POST /app-backends/qa-backend/session'; do
    set -- $req
    control-agent-server api "$1" "$2" --run "$ROLES" --auth jwt-read --json '{}' --expect 403 --check detail eq 'This needs write access' --save "F02.role-write-refused/$1-$(echo "$2" | tr -c 'a-z0-9' '-' | cut -c1-40)"
  done
  control-agent-server api GET /api/settings --run "$ROLES" --auth jwt-read --header 'X-Expose-Secrets: plaintext' --expect 403 --save F02.role-write-refused/expose-secrets
  control-agent-server api GET /v1/models --run "$ROLES" --auth jwt-read --expect 401 --save F02.role-write-refused/openai-gateway
  control-agent-server api POST /api/profiles/qa-hdr --run "$ROLES" --auth jwt --json '{"llm":{"model":"openai/gpt-4o","api_key":"sk-qa","extra_headers":{"chatgpt-account-id":"qa-f02-account"}}}' --expect 201
  control-agent-server api POST /api/profiles/qa-hdr/activate --run "$ROLES" --auth jwt --expect 200
  control-agent-server api GET /api/profiles/qa-hdr --run "$ROLES" --auth jwt --expect 200 | jq -e '.response.body.config.extra_headers["chatgpt-account-id"] == "qa-f02-account"'
  control-agent-server api GET /api/profiles/qa-hdr --run "$ROLES" --auth jwt-read --expect 200 --save F02.role-read-routes/llm-headers-profile \
    | jq -e '.response.body.config | has("extra_headers") | not'
  control-agent-server api GET /api/settings --run "$ROLES" --auth jwt --expect 200 | jq -e '.response.body.agent_settings.llm.extra_headers["chatgpt-account-id"] == "qa-f02-account"'
  control-agent-server api GET /api/settings --run "$ROLES" --auth jwt-read --expect 200 --save F02.role-read-routes/llm-headers-settings \
    | jq -e '.response.body.agent_settings.llm | has("extra_headers") | not'
  mkdir -p "$ROLES/fixtures/served"
  cp -R "$F02_WS" "$ROLES/fixtures/served/qa-f02"
  RCID=$(control-agent-server conversation start --run "$ROLES" --no-run --placeholder-agent --tools none --no-autotitle --workspace "$ROLES/fixtures/served/qa-f02" --print-id)
  for auth in jwt-read-frame jwt-read-header; do
    control-agent-server ws listen "/sockets/events/$RCID" --run "$ROLES" --auth "$auth" --until-kind ConversationStateUpdateEvent --duration 15 --save "F02.role-sockets/events-receive-$auth"
  done
  control-agent-server ws listen "/sockets/events/$RCID" --run "$ROLES" --auth jwt-read-frame --send '{"role":"user","content":[{"type":"text","text":"qa-f02-read-refused"}]}' --until code=Forbidden --expect-kind ServerErrorEvent --expect-open --duration 10 --save F02.role-sockets/events-send
  control-agent-server ws listen "/sockets/session/$RCID" --run "$ROLES" --auth jwt-read-frame --query after_seq=-1 --send '{"role":"user","content":[{"type":"text","text":"qa-f02-read-refused"}]}' --until code=Forbidden --expect-kind error --expect-open --duration 10 --save F02.role-sockets/session-send
  control-agent-server ws listen /sockets/bash-events --run "$ROLES" --auth jwt-read-frame --send '{"command":"echo qa-f02-read-refused"}' --until code=Forbidden --expect-kind BashError --expect-no-kind BashOutput --duration 10 --save F02.role-sockets/bash-send
  control-agent-server ws listen /sockets/bash-events --run "$ROLES" --auth jwt-read-frame --token-ttl 5 --expect-close 4001 --duration 30 --save F02.role-sockets/expiry
  control-agent-server api GET "/api/conversations/$RCID/events/search" --run "$ROLES" --auth jwt-read --expect 200 --save F02.role-sockets/no-message \
    | jq -e '[.response.body.items[] | select(.kind == "MessageEvent")] | length == 0'
  control-agent-server api GET /api/bash/bash_events/search --run "$ROLES" --auth jwt-read --expect 200 \
    | jq -e '[.response.body.items[] | select(.kind == "BashCommand")] | length == 0'
  control-agent-server api POST "/api/conversations/$RCID/events/batch" --run "$ROLES" --auth jwt-read --json '[]' --expect 200 --save F02.role-read-routes/post-that-reads
  control-agent-server api GET "/api/conversations/$RCID/workspace/qa-f02.html" --run "$ROLES" --auth jwt-read --expect 200 --save F02.role-read-routes/workspace-bearer
  control-agent-server api GET "/api/conversations/$RCID/git/diff?path=$ROLES/fixtures/served/qa-f02/qa-f02.html" --run "$ROLES" --auth jwt-read --expect 200 --save F02.role-read-routes/diff-inside-root
  control-agent-server api GET "/api/git/diff?path=/etc/hostname" --run "$ROLES" --auth jwt-read --expect 403 --check detail eq "This file is outside the workspace folder, so it can't be read here" --save F02.role-read-routes/diff-outside-root
  control-agent-server api GET "/api/git/diff?path=/etc/hostname" --run "$ROLES" --auth jwt --expect 200
  control-agent-server api GET "/api/git/changes?path=/etc" --run "$ROLES" --auth jwt-read --expect 403 --check detail eq "This file is outside the workspace folder, so it can't be read here" --save F02.role-read-routes/git-changes-outside-root
  control-agent-server api GET "/api/git/commits?path=/etc" --run "$ROLES" --auth jwt-read --expect 403 --check detail eq "This file is outside the workspace folder, so it can't be read here" --save F02.role-read-routes/git-commits-outside-root
  control-agent-server api GET "/api/git/changes?path=$ROLES/fixtures/served/qa-f02" --run "$ROLES" --auth jwt-read --expect 200 --save F02.role-read-routes/changes-inside-root
  control-agent-server api GET "/api/file/search_subdirs?path=/" --run "$ROLES" --auth jwt-read --expect 403 --save F02.role-read-routes/subdirs-outside-root
  control-agent-server api GET "/api/file/search_subdirs?path=/" --run "$ROLES" --auth jwt --expect 200
  control-agent-server api GET "/api/file/search_subdirs?path=$ROLES/fixtures/served" --run "$ROLES" --auth jwt-read --expect 200 --save F02.role-read-routes/subdirs-inside-root
  control-agent-server api GET "/api/file/search_subdirs?path=$ROLES/home&include_hidden=true" --run "$ROLES" --auth jwt-read --expect 200 --save F02.role-read-routes/subdirs-hide-protected \
    | jq -e '[.response.body.items[].name] | index(".openhands") == null'
  control-agent-server api GET "/api/file/search_subdirs?path=$ROLES/home&include_hidden=true" --run "$ROLES" --auth jwt --expect 200 \
    | jq -e '[.response.body.items[].name] | index(".openhands") == null'
  control-agent-server api GET /api/agent-profiles --run "$ROLES" --auth jwt-read --expect 200 --check active_agent_profile_id eq null --save F02.role-read-routes/agent-profiles-no-seed
  control-agent-server api GET /api/agent-profiles --run "$ROLES" --auth jwt --expect 200
  control-agent-server api POST /api/auth/workspace-session --run "$ROLES" --auth jwt-read --jar f02-roles --expect 204
  control-agent-server api GET "/api/conversations/$RCID/workspace/qa-f02.html" --run "$ROLES" --auth none --jar f02-roles --expect 200 --save F02.role-read-routes/workspace-cookie
  control-agent-server ws listen /sockets/bash-events --run "$ROLES" --auth jwt-frame --send '{"command":"echo qa-f02-write"}' --until-kind BashOutput --duration 20
  jq -s -e '(map(.method + " " + .route) | map(select(. != "GET /api/settings"))) == ["PUT /api/settings/secrets", "POST /api/profiles/{name}", "POST /api/profiles/{name}/activate", "POST /api/conversations", "WS /sockets/bash-events"] and all(.credential == "jwt" and .name == "QA Member") and (tostring | contains("qa-f02") | not)' "$LOG"
  HCID=$(control-agent-server conversation start --run "$ROLES" --no-run --tools none --no-autotitle --llm-json '{"extra_headers":{"chatgpt-account-id":"qa-f02-account"}}' --print-id)
  control-agent-server api POST "/api/conversations/$HCID/model_router/routes" --run "$ROLES" --auth jwt --json '{"profile_name":"qa-hdr"}' --expect 200
  control-agent-server api GET "/api/file/download-trajectory/$HCID" --run "$ROLES" --auth jwt-read --expect 403 --save F02.role-read-routes/trajectory-write-only
  for p in "/api/conversations/$HCID" /api/conversations/search "/api/conversations?ids=$HCID"; do
    control-agent-server api GET "$p" --run "$ROLES" --auth jwt --expect 200 | jq -e '.response.body | tostring | contains("qa-f02-account")'
    control-agent-server api GET "$p" --run "$ROLES" --auth jwt-read --expect 200 | jq -e '.response.body | tostring | contains("qa-f02-account") | not'
  done
  for auth in jwt-frame jwt-read-frame; do
    control-agent-server ws listen "/sockets/events/$HCID" --run "$ROLES" --auth "$auth" --until-kind ConversationStateUpdateEvent --duration 15 --save "F02.role-read-routes/llm-headers-events-$auth"
    control-agent-server ws listen "/sockets/session/$HCID" --run "$ROLES" --auth "$auth" --query after_seq=-1 --duration 6 --save "F02.role-read-routes/llm-headers-session-$auth"
  done
  jq -e 'tostring | contains("qa-f02-account")' "$ROLES"/evidence/F02.role-read-routes/llm-headers-{events,session}-jwt-frame.json
  jq -e 'tostring | contains("qa-f02-account") | not' "$ROLES"/evidence/F02.role-read-routes/llm-headers-{events,session}-jwt-read-frame.json
  control-agent-server api POST "/api/conversations/$RCID/events" --run "$ROLES" --auth jwt --json '{"role":"user","content":[{"type":"text","text":"qa-f02-idle-history"}],"run":false}' --expect 2xx
  control-agent-server restart --run "$ROLES"
  LOADS=$(control-agent-server logs --run "$ROLES" --grep 'Confirmation policy set' | jq .total_matching)
  control-agent-server api GET "/api/conversations/$RCID/events/search?limit=50&sort_order=TIMESTAMP_DESC" --run "$ROLES" --auth jwt-read --expect 200 --save F02.role-idle/history \
    | jq -e 'any(.response.body.items[]; .kind == "MessageEvent")'
  control-agent-server api GET "/api/conversations/$RCID/workspace/qa-f02.html" --run "$ROLES" --auth jwt-read --expect 200 --save F02.role-idle/workspace
  control-agent-server api GET "/api/conversations/$RCID/git/changes" --run "$ROLES" --auth jwt-read --expect 409 --check detail eq 'This conversation is not running. Its history can still be read.' --save F02.role-idle/runtime
  control-agent-server ws listen "/sockets/session/$RCID" --run "$ROLES" --auth jwt-read-frame --query after_seq=-1 --expect-close 1013 --duration 10 --save F02.role-idle/session-socket
  control-agent-server ws listen "/sockets/events/$RCID" --run "$ROLES" --auth jwt-read-header --expect-close 1013 --duration 10 --save F02.role-idle/events-socket
  control-agent-server logs --run "$ROLES" --grep 'Confirmation policy set' | jq -e ".total_matching == $LOADS"
  control-agent-server api GET "/api/conversations/$RCID/events/count" --run "$ROLES" --auth jwt --expect 200
  control-agent-server logs --run "$ROLES" --grep 'Confirmation policy set' | jq -e ".total_matching == $LOADS + 1"
  control-agent-server ws listen "/sockets/session/$RCID" --run "$ROLES" --auth jwt-read-frame --query after_seq=-1 --until-kind durable:MessageEvent --duration 10 --save F02.role-idle/attach-after-wake
  mv "$LOG" "$LOG.saved"
  mkdir "$LOG"
  control-agent-server api DELETE /api/settings/secrets/QA_F02_ROLE --run "$ROLES" --auth jwt --expect 503 --save F02.write-log/unwritable
  control-agent-server api GET /api/settings/secrets --run "$ROLES" --auth jwt --expect 200 --check secrets.0.name eq QA_F02_ROLE
  control-agent-server stop --run "$ROLES"
  ```
  The reader sees everything a page shows (counts, secret names, skills,
  workspace files, live events) and is refused at the role check on every
  write, sockets included, without the socket closing. The write log holds
  exactly the writes that passed, all the writer token's: the secret,
  the `qa-hdr` profile's save and activation, conversation start (with its `GET /api/settings` and `X-Expose-Secrets`,
  if the CLI makes it) and the socket frame, with no body or secret value in any line. After a
  restart the conversation is idle: the reader still reads its history and
  files but wakes nothing (the "Confirmation policy set" log line, written
  each time a conversation loads, does not appear), until a writer's read
  loads it and the reader's socket attaches.
- **Who sent a message (`F02.message-author`).** REST with a forged `author`,
  then each socket, then the family's session-key server for contrast.

  Needs: `tmux`
  ```sh
  AUTHOR=$(control-agent-server launch --new --jwt-issuer --name f02-author --print-run)
  trap 'control-agent-server stop --run "$AUTHOR" >/dev/null' EXIT
  ACID=$(control-agent-server conversation start --run "$AUTHOR" --no-run --placeholder-agent --tools none --no-autotitle --print-id)
  control-agent-server api POST "/api/conversations/$ACID/events" --run "$AUTHOR" --auth jwt --json '{"content":[{"type":"text","text":"qa-f02-rest"}],"author":{"id":"member:forged","name":"Forged"}}' --expect 200
  for s in events session; do
    control-agent-server ws listen "/sockets/$s/$ACID" --run "$AUTHOR" --auth jwt-frame --send "{\"role\":\"user\",\"content\":[{\"type\":\"text\",\"text\":\"qa-f02-$s\"}]}" --duration 5
  done
  control-agent-server api GET "/api/conversations/$ACID/events/search?source=user" --run "$AUTHOR" --auth jwt-read --expect 200 --save F02.message-author/members \
    | jq -e '[.response.body.items[] | select(.kind == "MessageEvent")] | length == 3 and all(.author.name == "QA Member" and (.author.id | . != null and . != "member:forged") and .sender == null)'
  KCID=$(control-agent-server conversation start --no-run --placeholder-agent --tools none --no-autotitle --print-id)
  control-agent-server api POST "/api/conversations/$KCID/events" --json '{"content":[{"type":"text","text":"qa-f02-key"}]}' --expect 200
  control-agent-server api GET "/api/conversations/$KCID/events/search?source=user" --expect 200 --save F02.message-author/session-key \
    | jq -e '[.response.body.items[] | select(.kind == "MessageEvent")] | length == 1 and all(has("author") | not)'
  ```
- **An agent posts for an outside person (`F02.on-behalf-of`).** A bridge's
  message with and without the header, then a member and a borrowed member id.

  Needs: `tmux`
  ```sh
  BRIDGE=$(control-agent-server launch --new --jwt-issuer --name f02-bridge --print-run)
  trap 'control-agent-server stop --run "$BRIDGE" >/dev/null' EXIT
  BCID=$(control-agent-server conversation start --run "$BRIDGE" --no-run --placeholder-agent --tools none --no-autotitle --print-id)
  MSG='{"content":[{"type":"text","text":"qa-f02-bridge"}]}'
  DANA='X-OpenHands-On-Behalf-Of: id=slack%3AU123&name=Dana+%C8%98tefan'
  control-agent-server api POST "/api/conversations/$BCID/events" --run "$BRIDGE" --auth jwt-agent --header "$DANA" --json "$MSG" --expect 200 --save F02.on-behalf-of/bridge
  control-agent-server api POST "/api/conversations/$BCID/events" --run "$BRIDGE" --auth jwt-agent --json "$MSG" --expect 200
  control-agent-server api POST "/api/conversations/$BCID/events" --run "$BRIDGE" --auth jwt --header "$DANA" --json "$MSG" --expect 403 --check detail eq "Only an agent may post on someone's behalf" --save F02.on-behalf-of/member
  control-agent-server api POST "/api/conversations/$BCID/events" --run "$BRIDGE" --auth jwt-agent --header 'X-OpenHands-On-Behalf-Of: id=member%3A1&name=Forged' --json "$MSG" --expect 422 --save F02.on-behalf-of/member-id
  control-agent-server api GET "/api/conversations/$BCID/events/search?source=user" --run "$BRIDGE" --auth jwt-read --expect 200 --save F02.on-behalf-of/authors \
    | jq -e '[.response.body.items[] | select(.kind == "MessageEvent") | [.author.id, .author.name, .sender]] == [["slack:U123", "Dana Ștefan", null], ["member:agent:qa-bridge", "QA Bridge", null]]'
  jq -se '[.[] | select(.route == "/api/conversations/{conversation_id}/events") | [.subject, .name, .on_behalf_of]] == [["member:agent:qa-bridge", "QA Bridge", {"id": "slack:U123", "name": "Dana Ștefan"}], ["member:agent:qa-bridge", "QA Bridge", null]]' "$BRIDGE/home/.openhands/auth_log.jsonl"
  ```
- **Legacy `SESSION_API_KEY` (`F02.legacy-env-key`).** A second server whose
  only key is the legacy variable.

  Needs: `tmux`
  ```sh
  LEGACY=$(control-agent-server launch --new --no-auth --name f02-legacy --env SESSION_API_KEY=qa-f02-legacy-key --print-run)
  trap 'control-agent-server stop --run "$LEGACY" >/dev/null' EXIT
  control-agent-server api GET /api/conversations/count --run "$LEGACY" --auth none --expect 401 --save F02.legacy-env-key/no-key
  control-agent-server api GET /api/conversations/count --run "$LEGACY" --auth none --header 'X-Session-API-Key: qa-f02-legacy-key' --expect 200 --save F02.legacy-env-key/legacy-key
  control-agent-server ws listen /sockets/bash-events --run "$LEGACY" --auth none --send '{"type":"auth","session_api_key":"qa-f02-legacy-key"}' --send '{"command":"echo qa-f02-legacy-ws"}' --until-kind BashOutput --duration 20
  control-agent-server api POST /api/bash/execute_bash_command --run "$LEGACY" --auth none --header 'X-Session-API-Key: qa-f02-legacy-key' \
    --json '{"command":"env"}' --expect 200 --check exit_code eq 0 --check stdout contains PATH= \
    --check stdout not-contains qa-f02-legacy-key --check stdout not-contains SESSION_API_KEY --save F02.legacy-env-key/env
  control-agent-server stop --run "$LEGACY"
  ```
  The legacy key turns authentication on (401 without it, 200 with it, and
  the socket accepts it); `env` runs (exit 0, `PATH=` in its output) and
  shows neither the variable nor its value.
- **Default bind address (`F02.default-bind`).** Start this checkout's
  server three times without the launcher, as an operator would, each in its
  own private network namespace: no key and no `--host`, a key and no
  `--host`, and no key with an explicit `--host 0.0.0.0`.

  Needs: `network-namespace`
  ```sh
  QA_F02_PYTHON="$(jq -r .checkout "$AGENT_SERVER_VERIFY_RUN/run.json")/.venv/bin/python"
  control-agent-server exec --save F02.default-bind/no-key --expect-output 'Starting OpenHands Agent Server on 127.0.0.1:8000' \
    --expect-output 'listening on 127.0.0.1:8000' --reject-output 'Binding to all interfaces' -- \
    unshare -rn env -i PATH="$PATH" QA_F02_PYTHON="$QA_F02_PYTHON" bash "$F02/bind.sh" "$F02/bind-no-key"
  control-agent-server exec --save F02.default-bind/with-key --expect-output 'Starting OpenHands Agent Server on 0.0.0.0:8000' \
    --expect-output 'listening on 0.0.0.0:8000' --reject-output 'Binding to all interfaces' -- \
    unshare -rn env -i PATH="$PATH" QA_F02_PYTHON="$QA_F02_PYTHON" OH_SESSION_API_KEYS_0=qa-f02-bind-key bash "$F02/bind.sh" "$F02/bind-key"
  control-agent-server exec --save F02.default-bind/wildcard-no-key --expect-output 'listening on 0.0.0.0:8000' \
    --expect-output 'Binding to all interfaces (0.0.0.0) without a session API key' -- \
    unshare -rn env -i PATH="$PATH" QA_F02_PYTHON="$QA_F02_PYTHON" bash "$F02/bind.sh" "$F02/bind-wildcard" --host 0.0.0.0
  ```
  Without keys the server listens on `127.0.0.1:8000` only; with
  `OH_SESSION_API_KEYS_0` it listens on every interface (`0.0.0.0`), and
  neither logs the warning. An explicit `--host 0.0.0.0` without a key is
  honored (it listens on `0.0.0.0`) and logs `Binding to all interfaces
  (0.0.0.0) without a session API key`. The address comes from the kernel's
  socket table (`/proc/net/tcp`), not only from the startup line. The
  namespace keeps the unauthenticated wildcard server unreachable from
  outside, and `env -i` keeps this shell's `OH_*` variables away from it.
- **Cookie path follows the prefix (`F02.workspace-cookie-root-path`).**
  A second server with `OH_WEB_URL=http://127.0.0.1/qa-f02-prefix`, used
  through its prefixed URLs like a browser behind a path-prefix proxy.
  ```sh
  PREFIXED=$(control-agent-server launch --new --name f02-prefix --env OH_WEB_URL=http://127.0.0.1/qa-f02-prefix --print-run)
  trap 'control-agent-server stop --run "$PREFIXED" >/dev/null' EXIT
  mkdir -p "$PREFIXED/fixtures/served"
  cp -R "$F02_WS" "$PREFIXED/fixtures/served/qa-f02"
  PCID=$(control-agent-server conversation start --run "$PREFIXED" --no-run --placeholder-agent --tools none --no-autotitle --workspace "$PREFIXED/fixtures/served/qa-f02" --print-id)
  control-agent-server api GET /openapi.json --run "$PREFIXED" --auth none --max-chars 200 --check servers.0.url eq /qa-f02-prefix
  control-agent-server exec --run "$PREFIXED" -- bash "$F02/jar.sh" GET "/qa-f02-prefix/api/conversations/$PCID/workspace/qa-f02.html" key 200 'has:qa-f02-workspace-file'
  control-agent-server exec --run "$PREFIXED" --save F02.workspace-cookie-root-path/mint -- bash "$F02/jar.sh" POST /qa-f02-prefix/api/auth/workspace-session key 204
  grep -q oh_workspace_session_key "$PREFIXED/private/qa-f02-cookies.txt"
  control-agent-server exec --run "$PREFIXED" --save F02.workspace-cookie-root-path/file-with-cookie -- bash "$F02/jar.sh" GET "/qa-f02-prefix/api/conversations/$PCID/workspace/qa-f02.html" nokey 200 'has:qa-f02-workspace-file'
  grep -qE '[[:space:]]/qa-f02-prefix/api/conversations[[:space:]].*[[:space:]]oh_workspace_session_key[[:space:]]' "$PREFIXED/private/qa-f02-cookies.txt"
  control-agent-server stop --run "$PREFIXED"
  ```
  The server advertises `servers: [{"url": "/qa-f02-prefix"}]` and serves
  the file under the prefix. The minted cookie lands in the second run's jar
  scoped to `Path=/qa-f02-prefix/api/conversations` (the root path plus
  `/api/conversations`), so the jar sends it back on the prefixed file URL,
  the one a browser behind a path-prefix proxy actually uses, and the file
  loads without the key header. The TypeScript client's
  `startWorkspaceSession()` returns `${host}/api/conversations/{id}/workspace/`,
  which carries the prefix whenever `host` does.
- **IPv6 loopback is a secure context (`F02.workspace-session-ipv6-loopback`).**
  Mint as browsers at the IPv4 loopback names would, then as a browser at
  `http://[::1]:PORT` would.
  ```sh
  control-agent-server api POST /api/auth/workspace-session --header 'Host: 127.0.0.1:8000' --expect 204 \
    --check-header set-cookie contains SameSite=none --check-header set-cookie contains Secure --check-header set-cookie contains Partitioned
  control-agent-server api POST /api/auth/workspace-session --header 'Host: localhost:8000' --expect 204 \
    --check-header set-cookie contains Secure --check-header set-cookie contains Partitioned
  control-agent-server api POST /api/auth/workspace-session --header 'Host: [::1]:8000' --expect 204 --save F02.workspace-session-ipv6-loopback/ipv6-host \
    --check-header set-cookie contains SameSite=none --check-header set-cookie contains Secure --check-header set-cookie contains Partitioned
  ```
  `127.0.0.1`, `localhost` and the `Host: [::1]:8000` mint all get
  `SameSite=none; Secure; Partitioned`, since `::1` is in the server's
  loopback list, so workspace embeds work for a client at
  `http://[::1]:PORT`. `request.url.hostname` returns the IPv6 address
  unbracketed (`::1`), so `_request_is_secure_context` strips a `:port`
  suffix only from a bracketed host or a host with a single colon.
- **Plain HTTP to a non-loopback host (`F02.workspace-session-plain-http`).**
  Mint as a browser at a LAN address over plain HTTP would (Canvas served by
  a VM, a container or another machine), then as the same host behind a
  TLS-terminating proxy.
  ```sh
  control-agent-server api POST /api/auth/workspace-session --header 'Host: 10.244.8.163:8000' --expect 204 --save F02.workspace-session-plain-http/lan-http \
    --check-header set-cookie contains 'SameSite=lax' --check-header set-cookie contains HttpOnly \
    --check-header set-cookie not-contains Secure --check-header set-cookie not-contains Partitioned
  control-agent-server api POST /api/auth/workspace-session --header 'Host: 10.244.8.163:8000' --header 'X-Forwarded-Proto: https' --expect 204 \
    --save F02.workspace-session-plain-http/lan-https --check-header set-cookie contains 'SameSite=none' \
    --check-header set-cookie contains Secure --check-header set-cookie contains Partitioned
  ```
  Over plain HTTP to a non-loopback host the cookie is `SameSite=lax`,
  without `Secure` or `Partitioned`: browsers refuse to store a
  `SameSite=none` cookie that is not `Secure`, while a `Lax` cookie is stored
  and sent on the same-site requests Canvas makes when it shares the
  server's origin, so its file previews load. Cross-site embedding on plain
  HTTP stays unsupported. The same host behind HTTPS (`X-Forwarded-Proto:
  https`) gets `SameSite=none; Secure; Partitioned`, like loopback.

## Gotchas

- The cookie value is a random token from an in-memory session store
  (HttpOnly, one-hour `Max-Age`). `DELETE` only tells the browser to drop it
  (the cookie's path excludes the auth routes, so the server never sees it
  there); a copied cookie keeps working until it expires, and a server
  restart invalidates every cookie at once.
- A token is checked on every request and on every socket upgrade or first
  frame, but an open socket is not closed when its token later expires. A
  workspace cookie minted with a token ends at the token's `exp` when that
  comes before the hour (`Max-Age` says so), so a member page re-mints as
  often as it refreshes its token.
- `Path=/api/conversations` (prefixed with the root path, if any) makes
  browsers send the cookie to every conversation route, not just workspace
  files; the server ignores it there (`F02.http-header-only`). Keep it that way: honoring it would open those
  routes to CSRF.
- A wrong legacy key (query or header) is rejected before the WebSocket is
  accepted, so the client sees an HTTP 403 handshake failure, not a 4001
  close. `ws listen` records it as `close.http_status`; assert it with
  `--expect-reject 403` (`--expect-close 4001` fails on it).
- First-frame auth has no acknowledgement frame and a 10-second deadline: a
  client that connects and then waits for something else is closed with 4001.
  Prove a socket is authenticated by a frame it sends afterwards.
- The bash socket treats any later `{"type": "auth", ...}` frame as a no-op,
  whatever its key; other frames must be `ExecuteBashRequest` JSON.
- CORS preflights are answered by middleware before routing and auth, so an
  `OPTIONS` request never gets 401. Without `Origin` and
  `Access-Control-Request-Method` it reaches routing and gets 405.
  The `curl` helper plays an independent browser for these and for cookies
  (path matching, `Max-Age=0` removal); `api OPTIONS`, `--check-header` and
  `--jar` reach the same cases inside the CLI.
- Stripping the key variables from command environments is defense in depth:
  commands run as the server's user and can read `/proc/<server pid>/environ`.
- `restart --env` values persist for later restarts of the same run; this
  family leaves `OH_SESSION_API_KEYS_1` and the CORS variables on its run.
- `bind.sh` sets `LITELLM_LOCAL_MODEL_COST_MAP=True` because the private
  namespace has no network: without it LiteLLM's remote cost-map fetch fails
  at import and startup crashes most of the time with an `ImportError`
  (`LoggerContext` from a partially initialized
  `litellm.rust_bridge.catalog`) or a `_DeadlockError` (#6749, also hit by
  `F24.offline-safe`), so `F02.default-bind` would fail for a reason
  unrelated to the bind address.
- With keys configured and no `--host`, the server binds `0.0.0.0`; without
  keys, `127.0.0.1` (`F02.default-bind`). The launcher always passes
  `--host 127.0.0.1`, so only `F02.default-bind` sees the default.
- Agent Canvas bundles Agent Server 1.62.0 by default, which mints the cookie `SameSite=none` on plain HTTP too, so Canvas file previews on a plain-HTTP non-loopback origin get 401 until Canvas pins a release that has `F02.workspace-session-plain-http` ([OpenHands/OpenHands#15567](https://github.com/OpenHands/OpenHands/issues/15567), [#15519](https://github.com/OpenHands/OpenHands/issues/15519)).
