# File upload, download, archive and directory helpers

The file API uploads and downloads individual files, creates directories, lists
the server user's home and subdirectories, and exports a conversation's redacted
trajectory as a zip. Downloads must resolve inside the operator's configured
`workspace_root`; the launcher sets it to the run directory, whose `private/`
links outside it. Server state and home
credential paths stay protected even inside that root. Saving a workspace grants
no read access. Scoped transfers also require a path inside the conversation's
workspace. Global upload and directory creation accept absolute paths.
Experimental disables the workspace archive GET routes after normal authentication
and initialization checks. Both formats return 403 before reading workspace
files, resuming a conversation, or starting a container.

Source: `openhands-agent-server/openhands/agent_server/file_router.py`, `openhands-agent-server/openhands/agent_server/file_access.py`, `openhands-agent-server/openhands/agent_server/runtime_router.py`, `openhands-agent-server/openhands/agent_server/docker_runtime/routers.py`, `openhands-agent-server/openhands/agent_server/_secret_redaction.py`, `openhands-sdk/openhands/sdk/git/utils.py`, `openhands-sdk/openhands/sdk/workspace/remote/remote_workspace_mixin.py`, `clients/typescript/src/client/file-client.ts`, `clients/typescript/src/workspace/remote-workspace.ts`

Needs: `llm`, `git`, `node`

Routes: `GET /api/file/home`, `GET /api/file/search_subdirs`,
`POST /api/conversations/{runtime_conversation_id}/file/upload`,
`GET /api/conversations/{runtime_conversation_id}/file/download`,
`POST /api/conversations/{runtime_conversation_id}/file/create_directory`,
`GET /api/conversations/{runtime_conversation_id}/file/download-trajectory/{conversation_id}`,
`GET /api/conversations/{runtime_conversation_id}/file/archive`,
`POST /api/file/upload`, `GET /api/file/download`,
`POST /api/file/create_directory`,
`GET /api/file/download-trajectory/{conversation_id}`, `GET /api/file/archive`

## Sub-features

- `F14.auth`: every global and conversation-scoped file route answers 401 without a valid session key, and nothing is written.
- `F14.upload-download`: a multipart upload creates missing parent directories, a download returns byte-identical bytes as an `application/octet-stream` attachment named after the basename, and a second upload to the same path replaces the content.
- `F14.upload-errors`: an upload without the `file` part or without `path` is 422, and a relative `path` is 400 `Path must be absolute`.
- `F14.upload-onto-directory`: uploading onto an existing directory, or to a path whose parent is a file, is a client error (400), as `create_directory` answers for the same collisions.
- `F14.upload-size`: the SDK's `RemoteWorkspace.file_upload` and the TypeScript `RemoteWorkspace.fileUpload` report the uploaded `file_size`, as `LocalWorkspace.file_upload` does; the upload response carries it as `{"success": true, "file_size": N}`.
- `F14.upload-atomic`: an overwrite that fails mid-write leaves the previous file intact; today the target is truncated before streaming and keeps a partial file.
- `F14.download-errors`: downloading a missing file is 404 `File not found`, a directory 400 `Path is not a file`, a relative path 400.
- `F14.workspace-guard`: downloads return 403 for paths outside the serving root, including the run's `private/` (a link that leads outside), with the plain detail `This file is outside the workspace folder, so it can't be read here`. An in-root file is served byte for byte.
- `F14.workspace-roots`: saving a workspace grants no file access. Moving the configured root changes which fixture can be downloaded.
- `F14.protected-paths`: configured server state is excluded from downloads even inside the serving root.
- `F14.mkdir`: `create_directory` creates missing parents, is idempotent and keeps existing contents, the new directory is listed by `search_subdirs`, and a path that is or runs through a file is 400.
- `F14.home`: `GET /api/file/home` reports the server user's `HOME`, its visible top-level directories as case-insensitively sorted `favorites` (no files, no symlinks), `/` as the only location, hidden directories only with `include_hidden=true`, and `workspace_root`: the resolved serving root (where Canvas's picker opens), or `null` while that folder does not exist or nothing in it would be served (a filesystem root, or a root inside the server's protected state). `worktree_root` is the resolved `conversation_worktree_root` (Canvas does not offer it as a workspace).
- `F14.subdirs`: `search_subdirs` lists only the immediate real subdirectories of an absolute path (no files, no symlinks, hidden only with `include_hidden=true`), sorted case-insensitively, with absolute paths, and never the server's protected folders (`conversations`, `bash_events`, the state folder), for writers as for readers.
- `F14.subdirs-pagination`: `limit` and the `next_page_id` cursor page through the entries; `limit` outside 1..100 is 422.
- `F14.subdirs-errors`: `search_subdirs` on a missing directory is 404, on a file 400, on a relative path 400.
- `F14.subdirs-case-pagination`: following `next_page_id` across two directories that differ only by case (`Foo`, `foo`) reaches the second one instead of repeating the first page forever.
- `F14.archive-tar`: the downstream route returns 403 for a tar.gz request inside the serving root.
- `F14.archive-excludes`: retired by [downstream PR #1](https://github.com/enyst/openhands-agent-server/pull/1). Passing include or exclude options returns the same 403.
- `F14.archive-git-delta`: the downstream route returns 403 for an explicit git-delta request.
- `F14.archive-auto-base`: retired by [downstream PR #1](https://github.com/enyst/openhands-agent-server/pull/1). The default request returns 403 before base selection.
- `F14.archive-nested-repo`: retired by [downstream PR #1](https://github.com/enyst/openhands-agent-server/pull/1). A directory containing a repository returns 403 before repository discovery.
- `F14.archive-format-doc`: the global and local scoped OpenAPI operations document the Experimental 403.
- `F14.archive-errors`: absent or invalid path and format parameters still receive 403 before validation.
- `F14.docker-archive`: an authenticated scoped archive request to the Docker gateway returns 403 for the default and both explicit formats, even for an unknown runtime. Missing credentials return 401.
- `F14.trajectory`: `GET /api/file/download-trajectory/{id}` returns `<hex>.zip` with `meta.json`, `base_state.json` and one file per event, the LLM `api_key` redacted to `**********` and no Fernet ciphertext, for dashed and hex ids, and leaves no temp zip behind.
- `F14.trajectory-errors`: an unknown conversation id is 404 `Conversation not found`, a malformed id 422.
- `F14.trajectory-concurrent`: concurrent downloads of the same trajectory each return 200 and a valid zip (five rounds of six parallel downloads, 30 in all).
- `F14.trajectory-init-path`: after `POST /api/init` sets `conversations_path` on a deferred-init server, trajectories stored there are downloadable.
- `F14.scoped-transfer`: conversation-scoped upload, download and `create_directory` work inside the conversation's workspace, and the scoped download returns the file the agent wrote.
- `F14.scoped-path-guard`: scoped routes reject paths outside the workspace (another conversation's workspace, `..` traversal, a symlink escape, a sibling with the same prefix, a relative path) with 422 and write nothing, while the global route serves the same path.
- `F14.scoped-conversation-errors`: a scoped route for an unknown conversation is 404 and does nothing; a malformed conversation id is 422.
- `F14.scoped-trajectory-archive`: the scoped trajectory route serves only its own conversation (another or malformed id is 422), and the scoped archive returns 403 for both formats, including for an unknown conversation.
- `F14.sdk-workspace`: the SDK's `RemoteWorkspace.file_upload`/`file_download` round-trip bytes through the global routes and, with `runtime_conversation_id`, through the scoped routes; a scoped upload outside the workspace returns `success=False` with the 422 and writes nothing. `working_dir` accepts a `str` or a `pathlib.Path` (stored as a string).
- `F14.restart`: after a restart, uploaded files, the scoped download and the trajectory are still served.

## How to get to it (agent POV)

- REST, global: `POST /api/file/upload?path=...` (multipart field `file`),
  `GET /api/file/download?path=...`, `POST /api/file/create_directory?path=...`,
  `GET /api/file/archive?path=...&format=git-delta|tar.gz&base_ref=...&use_default_excludes=...&exclude=...`,
  `GET /api/file/download-trajectory/{conversation_id}`. Every recipe below
  drives these.
- REST, conversation-scoped: the same five operations under
  `/api/conversations/{runtime_conversation_id}/file/...`. For uploads, downloads and directory
  creation, `bind_local_conversation_runtime` restricts the path to the
  conversation workspace. A trajectory ID must match the runtime ID.
  Scoped workspace archives always return 403 after authentication and initialization. Driven by the `F14.scoped-*` and `F14.restart` bullets.
- REST, discovery (global only, there is no scoped variant):
  `GET /api/file/home?include_hidden=...` and
  `GET /api/file/search_subdirs?path=...&limit=...&page_id=...&include_hidden=...`.
- SDK: `RemoteWorkspace.file_upload()` / `file_download()` (and the async
  `AsyncRemoteWorkspace` versions) call `/api/file/upload|download`, or the
  scoped routes when the workspace has `runtime_conversation_id`. Driven by
  `F14.sdk-workspace` (an `exec` program, both scopes) and `F14.upload-size`
  (the upload result's `file_size`, against `LocalWorkspace.file_upload`).
- TypeScript client: `FileClient.uploadFile`, `uploadTextFile`, `downloadFile`,
  `downloadTextFile`, `getHome`, `searchSubdirectories` and `downloadTrajectory`.
  The archive methods surface the Experimental 403 (`F34.file-archive`).
  `RemoteConversation.downloadTrajectory()` uses the
  global trajectory route; `RemoteWorkspace.fileUpload`/`fileDownload` call
  `/api/file/upload|download` (the TypeScript `write_file` tool reports
  `fileUpload`'s `file_size`). `F14.upload-size` drives
  `RemoteWorkspace.fileUpload` from the built `clients/typescript/dist`.
- Agent Canvas (context only): the workspace picker uses `home` and
  `search_subdirs`; file upload and "download trajectory" use the transfer
  routes. The Experimental API cannot provide a workspace snapshot for a hosting app.

## Driving it with control-agent-server

Preconditions:

- A run is live and exported, `doctor` is ok, `$DEEPSEEK_API_KEY` is set and
  `git` is installed. No launch flags are needed; the init bullet starts its
  own deferred-init server and stops it.
- The block below creates a run-owned binary fixture, a text file and a git
  repository. A model conversation writes `qa-f14-agent.txt` with the file
  editor, and a second conversation gets a separate workspace.
  ```sh
  control-agent-server llm preset deepseek
  F="$AGENT_SERVER_VERIFY_RUN/fixtures/served/qa-f14"
  mkdir -p "$F/ws" "$F/ws2"
  head -c 70000 /dev/urandom > "$F/blob.bin"
  printf 'qa-f14 v2\n' > "$F/v2.txt"
  REPO=$(control-agent-server fixture git-repo --name served/qa-f14-repo --print-path)
  CID=$(control-agent-server conversation start --workspace "$F/ws" --tools file_editor --no-autotitle \
    --prompt 'Use the file_editor tool to create the file qa-f14-agent.txt in the current working directory containing exactly: hi' \
    --wait --until finished --timeout 300 --print-id)
  WS=$(control-agent-server api GET "/api/conversations/$CID" --field workspace.working_dir)
  control-agent-server conversation events "$CID" --kinds ObservationEvent --contains qa-f14-agent.txt --expect-kind ObservationEvent
  CID2=$(control-agent-server conversation start --workspace "$F/ws2" --tools file_editor --no-autotitle --print-id)
  WS2=$(control-agent-server api GET "/api/conversations/$CID2" --field workspace.working_dir)
  ```

- **Session key required (`F14.auth`).** Call every route without a key (one
  with a wrong key).
  ```sh
  control-agent-server api GET /api/file/home --auth none --expect 401
  control-agent-server api GET /api/file/search_subdirs --auth none --query path="$F" --expect 401
  control-agent-server api POST /api/file/upload --auth none --query path="$F/noauth/x.bin" --file file="$F/blob.bin" --expect 401
  control-agent-server api GET /api/file/download --auth bad --query path="$F/blob.bin" --expect 401
  control-agent-server api POST /api/file/create_directory --auth none --query path="$F/noauth-dir" --expect 401
  control-agent-server api GET /api/file/archive --auth none --query path="$REPO" --expect 401
  control-agent-server api GET "/api/file/download-trajectory/$CID" --auth none --expect 401
  control-agent-server api POST "/api/conversations/$CID/file/upload" --auth none --query path="$WS/noauth.bin" --file file="$F/blob.bin" --expect 401
  control-agent-server api GET "/api/conversations/$CID/file/download" --auth none --query path="$WS/qa-f14-agent.txt" --expect 401
  control-agent-server api POST "/api/conversations/$CID/file/create_directory" --auth none --query path="$WS/noauth-dir" --expect 401
  control-agent-server api GET "/api/conversations/$CID/file/archive" --auth none --query path="$WS" --expect 401
  control-agent-server api GET "/api/conversations/$CID/file/download-trajectory/$CID" --auth none --expect 401 \
    --check detail eq Unauthorized --save F14.auth/scoped-trajectory
  test ! -e "$F/noauth"
  test ! -e "$F/noauth-dir"
  test ! -e "$WS/noauth.bin"
  test ! -e "$WS/noauth-dir"
  ```
  All twelve answer `401 {"detail": "Unauthorized"}` and no file or
  directory appears.
- **Upload and download round trip (`F14.upload-download`).** Upload a binary
  blob three directories deep, download it, then overwrite it.
  ```sh
  control-agent-server api POST /api/file/upload --query path="$F/xfer/a/b/blob.bin" --file file="$F/blob.bin" \
    --expect 200 --check success eq true --save F14.upload-download/upload
  test -d "$F/xfer/a/b"
  control-agent-server api GET /api/file/download --query path="$F/xfer/a/b/blob.bin" --expect 200 \
    --check-header content-disposition eq 'attachment; filename="blob.bin"' \
    --check-header content-type eq application/octet-stream \
    --raw-out "$F/blob.out" --save F14.upload-download/download
  cmp "$F/blob.bin" "$F/blob.out"
  control-agent-server api POST /api/file/upload --query path="$F/xfer/a/b/blob.bin" --file file="$F/v2.txt" --expect 200
  control-agent-server api GET /api/file/download --query path="$F/xfer/a/b/blob.bin" --expect 200 \
    --raw-out "$F/v2.out" --save F14.upload-download/overwritten
  cmp "$F/v2.txt" "$F/v2.out"
  ```
  Upload answers `{"success": true}` (no size field), the parents exist, the
  downloaded bytes equal the 70 kB blob, the response is an attachment named
  `blob.bin`, and after the second upload the same path holds the text file.
- **Upload validation (`F14.upload-errors`).** Missing parts and a relative
  path.
  ```sh
  control-agent-server api POST /api/file/upload --query path="$F/xfer/no-part.txt" --expect 422 --check detail.0.loc contains file
  control-agent-server api POST /api/file/upload --file file="$F/blob.bin" --expect 422 --check detail.0.loc contains path
  control-agent-server api POST /api/file/upload --query path="$F/xfer/wrong-field.txt" --file upload="$F/blob.bin" --expect 422
  control-agent-server api POST /api/file/upload --query path=qa-f14-relative.txt --file file="$F/blob.bin" \
    --expect 400 --check detail eq 'Path must be absolute' --save F14.upload-errors/relative
  test ! -e "$F/xfer/no-part.txt"
  test ! -e "$F/xfer/wrong-field.txt"
  ```
  A missing `file` part (or one sent under another field name) and a missing
  `path` are 422 with the missing location; a relative path is 400.
- **Upload onto a directory (`F14.upload-onto-directory`).** The caller's
  path is wrong, which `create_directory` reports as 400 for the same
  collision.
  ```sh
  mkdir -p "$F/xfer/is-a-dir"
  control-agent-server api POST /api/file/create_directory --query path="$F/v2.txt/child" --expect 400 \
    --check detail eq 'Path exists and is not a directory'
  control-agent-server api POST /api/file/upload --query path="$F/xfer/is-a-dir" --file file="$F/v2.txt" \
    --expect 400 --check detail eq 'Path is a directory' --save F14.upload-onto-directory/upload
  control-agent-server api POST /api/file/upload --query path="$F/v2.txt/child" --file file="$F/v2.txt" \
    --expect 400 --check detail eq 'A parent of the path is not a directory' --save F14.upload-onto-directory/parent-is-file
  test -d "$F/xfer/is-a-dir"
  ```
  Uploading onto an existing directory is 400 `Path is a directory`, and a path
  whose parent is a file (`$F/v2.txt/child`) is 400 `A parent of the path is
  not a directory`; neither touches what is already there.
- **Upload size in the consumers' result (`F14.upload-size`).**
  The same 70 kB blob through `LocalWorkspace.file_upload` (the contract the
  remote workspaces mirror), the SDK's `RemoteWorkspace.file_upload` and the
  TypeScript client's `RemoteWorkspace.fileUpload`; each program checks the
  upload landed byte for byte and writes the `file_size` it got.
  ```sh
  cat > "$F/sdk_size.py" <<'PY'
  import os
  import sys
  from pathlib import Path

  from openhands.sdk.workspace import LocalWorkspace
  from openhands.sdk.workspace.remote.base import RemoteWorkspace

  fixtures = Path(sys.argv[1])
  blob = (fixtures / "blob.bin").read_bytes()
  local = LocalWorkspace(working_dir=str(fixtures))
  done = local.file_upload(fixtures / "blob.bin", fixtures / "size" / "local.bin")
  assert done.success and done.file_size == len(blob), done
  remote = RemoteWorkspace(
      host=os.environ["AGENT_SERVER_URL"],
      api_key=os.environ["SESSION_API_KEY"],
      working_dir=str(fixtures),
  )
  target = fixtures / "size" / "sdk.bin"
  up = remote.file_upload(fixtures / "blob.bin", target)
  assert up.success and up.error is None and target.read_bytes() == blob, up
  (fixtures / "sdk-size.txt").write_text(str(up.file_size))
  print("SDK_UPLOAD_OK")
  PY
  cat > "$F/ts_size.mjs" <<'JS'
  import assert from 'node:assert/strict';
  import { readFileSync, writeFileSync } from 'node:fs';
  import { resolve } from 'node:path';
  import { pathToFileURL } from 'node:url';

  const { RemoteWorkspace } = await import(pathToFileURL(resolve('clients/typescript/dist/index.js')).href);
  const [fixtures] = process.argv.slice(2);
  const blob = readFileSync(`${fixtures}/blob.bin`);
  const ws = new RemoteWorkspace({ host: process.env.AGENT_SERVER_URL, apiKey: process.env.SESSION_API_KEY, workingDir: fixtures });
  const up = await ws.fileUpload(new Blob([blob]), `${fixtures}/size/ts.bin`, 'ts.bin');
  assert.equal(up.success, true);
  assert.ok(readFileSync(`${fixtures}/size/ts.bin`).equals(blob));
  writeFileSync(`${fixtures}/ts-size.txt`, String(up.file_size));
  console.log('TS_UPLOAD_OK');
  JS
  control-agent-server exec --expect-output SDK_UPLOAD_OK --save F14.upload-size/sdk -- .venv/bin/python "$F/sdk_size.py" "$F"
  control-agent-server exec --expect-output TS_UPLOAD_OK --save F14.upload-size/ts -- node "$F/ts_size.mjs" "$F"
  control-agent-server api POST /api/file/upload --query path="$F/size/rest.bin" --file file="$F/blob.bin" --expect 200 \
    --check success eq true --check file_size eq 70000 --save F14.upload-size/rest
  control-agent-server assert --value "$(cat "$F/sdk-size.txt")" --check . eq 70000
  control-agent-server assert --value "$(cat "$F/ts-size.txt")" --check . eq 70000
  ```
  Expected: every upload lands intact, the server answers
  `{"success": true, "file_size": 70000}` (the bytes it wrote), and both
  remote workspaces copy that `file_size` into their result, as
  `LocalWorkspace` reports it (the TypeScript `write_file` tool then says
  `Successfully wrote 70000 bytes`).
- **Failed overwrite (`F14.upload-atomic`), known bug.** A second server
  (stopped by the trap) has its file-size limit lowered to 500 kB with
  `prlimit`, the way a full disk or a quota fails a write mid-stream, while a
  900 kB upload overwrites a small file. The limit is lifted before the final
  check.
  ```sh
  B2=$(control-agent-server launch --new --name f14-atomic --print-run)
  trap 'control-agent-server stop --run "$B2" > /dev/null' EXIT
  AT="$B2/fixtures/qa-f14-atomic"
  mkdir -p "$AT"
  head -c 900000 /dev/urandom > "$AT/big.bin"
  control-agent-server api POST /api/file/upload --run "$B2" --query path="$AT/big-copy.bin" --file file="$AT/big.bin" --expect 200
  cmp "$AT/big.bin" "$AT/big-copy.bin"
  control-agent-server api POST /api/file/upload --run "$B2" --query path="$AT/target.txt" --file file="$F/v2.txt" --expect 200
  cmp "$F/v2.txt" "$AT/target.txt"
  B2_PID=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["pid"])' "$B2/run.json")
  prlimit --pid "$B2_PID" --fsize=500000:
  control-agent-server api POST /api/file/upload --run "$B2" --query path="$AT/target.txt" --file file="$AT/big.bin" \
    --expect 5xx --check exception contains 'File too large' --save F14.upload-atomic/failed-overwrite
  prlimit --pid "$B2_PID" --fsize=unlimited:
  control-agent-server doctor --run "$B2"
  control-agent-server assert --value "{\"same\": $(cmp -s "$F/v2.txt" "$AT/target.txt" && echo true || echo false), \"size\": $(wc -c < "$AT/target.txt")}" --check same eq true  # bug: value.same eq false && value.size eq 500000
  ```
  Without the limit the 900 kB blob uploads intact (so the size alone is not
  the problem) and the small file is in place. Under the limit the overwrite
  fails with `500 ... [Errno 27] File too large`, and the server is healthy
  once the limit is lifted. Expected: the failed upload leaves `target.txt`
  holding the previous small file (write to a temporary file, then rename).
  Actual: `_upload_file` opens the target with `"wb"` before streaming, so
  `target.txt` now holds the first 500000 bytes of the blob: the old content
  is gone and a partial file is left behind.
- **Download errors (`F14.download-errors`).** Missing file, directory,
  relative path, no path.
  ```sh
  control-agent-server api GET /api/file/download --query path="$F/xfer/missing.bin" --expect 404 \
    --check detail eq 'File not found' --save F14.download-errors/missing
  control-agent-server api GET /api/file/download --query path="$F/xfer" --expect 400 --check detail eq 'Path is not a file'
  control-agent-server api GET /api/file/download --query path=xfer/a/b/blob.bin --expect 400 --check detail eq 'Path must be absolute'
  control-agent-server api GET /api/file/download --expect 422
  ```
  The statuses are 404, 400, 400 and 422.
- **Workspace guard (`F14.workspace-guard`).** Use a synthetic file and
  directory on either side of the serving boundary.
  ```sh
  IN="$AGENT_SERVER_VERIFY_RUN/fixtures/served/qa-f14-guard"
  OUT="$AGENT_SERVER_VERIFY_RUN-served-sibling"
  mkdir -p "$IN" "$OUT"
  printf 'inside\n' > "$IN/note.txt"
  printf 'outside\n' > "$OUT/note.txt"
  ln -sfn "$IN/note.txt" "$IN/inside-link"
  ln -sfn "$OUT/note.txt" "$IN/outside-link"
  control-agent-server api GET /api/file/download --query path="$IN/inside-link" --expect 200 --raw-out "$OUT/received.txt"
  cmp "$IN/note.txt" "$OUT/received.txt"
  for P in "$OUT/note.txt" "$OUT/missing.txt" "$IN/outside-link"; do
    control-agent-server api GET /api/file/download --query path="$P" --expect 403 --check detail eq "This file is outside the workspace folder, so it can't be read here"
  done
  control-agent-server api GET /api/file/download --query path="$AGENT_SERVER_VERIFY_RUN/private/config.json" --expect 403 \
    --check detail eq "This file is outside the workspace folder, so it can't be read here" --save F14.workspace-guard/private-link
  rm -rf "$OUT"
  ```
- **Workspace roots (`F14.workspace-roots`).** Use the same registered
  workspace as the operator changes the serving root and restores it.
  ```sh
  CURRENT="$AGENT_SERVER_VERIFY_RUN/fixtures/served/qa-f14-current"
  OTHER="$AGENT_SERVER_VERIFY_RUN-qa-f14-other"
  mkdir -p "$CURRENT" "$OTHER"
  printf 'current\n' > "$CURRENT/note.txt"
  printf 'other\n' > "$OTHER/note.txt"
  control-agent-server api POST /api/workspaces --expect 200 \
    --json "{\"workspaces\": [{\"id\": \"$OTHER\", \"name\": \"qa-f14-other\", \"path\": \"$OTHER\"}]}"
  control-agent-server api GET /api/file/download --query path="$OTHER/note.txt" --expect 403 --save F14.workspace-roots/saved
  control-agent-server api GET /api/file/download --query path="$CURRENT/note.txt" --expect 200
  control-agent-server restart --config-json "{\"workspace_root\": \"$OTHER\"}"
  control-agent-server api GET /api/file/download --query path="$OTHER/note.txt" --expect 200 --save F14.workspace-roots/moved
  control-agent-server api GET /api/file/download --query path="$CURRENT/note.txt" --expect 403
  control-agent-server restart --config-json "{\"workspace_root\": \"$AGENT_SERVER_VERIFY_RUN\"}"
  control-agent-server api GET /api/file/download --query path="$OTHER/note.txt" --expect 403 --save F14.workspace-roots/restored
  control-agent-server api DELETE /api/workspaces --query path="$OTHER" --expect 200
  rm -rf "$OTHER"
  ```
- **Protected paths (`F14.protected-paths`).** Point a fresh server's bash
  events directory at a synthetic fixture within its serving root.
  ```sh
  RUN=$(control-agent-server launch --new --name f14-protected --print-run)
  trap 'control-agent-server stop --run "$RUN" > /dev/null' EXIT
  SCOPE="$RUN/fixtures/served/qa-f14-protected"
  mkdir -p "$SCOPE/events"
  printf 'sample\n' > "$SCOPE/events/sample.txt"
  printf 'ordinary\n' > "$SCOPE/note.txt"
  control-agent-server restart --run "$RUN" --config-json "{\"bash_events_dir\": \"$SCOPE/events\"}"
  control-agent-server api GET /api/file/download --run "$RUN" --query path="$SCOPE/events/sample.txt" --expect 403 \
    --check detail eq 'Path is not available for download' --save F14.protected-paths/events
  control-agent-server api GET /api/file/download --run "$RUN" --query path="$SCOPE/note.txt" --expect 200
  ```
- **Create directories (`F14.mkdir`).** `mkdir -p`, idempotent, then collisions
  with files.
  ```sh
  control-agent-server api POST /api/file/create_directory --query path="$F/tree/x/y/z" --expect 200 \
    --check success eq true --save F14.mkdir/create
  control-agent-server api POST /api/file/upload --query path="$F/tree/x/y/z/keep.txt" --file file="$F/v2.txt" --expect 200
  control-agent-server api POST /api/file/create_directory --query path="$F/tree/x/y/z" --expect 200 --check success eq true
  test -d "$F/tree/x/y/z"
  cmp "$F/v2.txt" "$F/tree/x/y/z/keep.txt"
  control-agent-server api GET /api/file/search_subdirs --query path="$F/tree/x/y" --expect 200 \
    --check items len-eq 1 --check items.0.name eq z --check items.0.path eq "$F/tree/x/y/z" --save F14.mkdir/listed
  control-agent-server api POST /api/file/create_directory --query path="$F/blob.bin" --expect 400 \
    --check detail eq 'Path exists and is not a directory'
  control-agent-server api POST /api/file/create_directory --query path="$F/blob.bin/sub" --expect 400 \
    --check detail eq 'Path exists and is not a directory'
  control-agent-server api POST /api/file/create_directory --query path=qa-f14/relative --expect 400 --check detail eq 'Path must be absolute'
  ```
  Both creates answer `{"success": true}`, the file inside survives the second
  one, `search_subdirs` lists `z` with its absolute path, and a file in the
  way (as the target or as a parent) is 400.
- **Home and favorites (`F14.home`).** The launcher gives the server a private
  `HOME` that holds only hidden entries, so the favorites are exactly what
  this bullet creates.
  ```sh
  H="$AGENT_SERVER_VERIFY_RUN/home"
  mkdir -p "$H/qa-f14-Beta" "$H/qa-f14-alpha" "$H/.qa-f14-hidden"
  ln -s "$H/qa-f14-alpha" "$H/qa-f14-link"
  printf 'x\n' > "$H/qa-f14-file.txt"
  control-agent-server api GET /api/file/home --expect 200 --check home eq "$H" \
    --check favorites len-eq 2 --check favorites.0.label eq qa-f14-alpha --check favorites.1.label eq qa-f14-Beta \
    --check favorites.0.path eq "$H/qa-f14-alpha" --check locations len-eq 1 --check locations.0.path eq / \
    --save F14.home/default
  control-agent-server api GET /api/file/home --query include_hidden=true --expect 200 \
    --check favorites contains .qa-f14-hidden --check favorites not-contains qa-f14-link \
    --check favorites not-contains qa-f14-file.txt --save F14.home/include-hidden
  ```
  `home` is the run's private home; `favorites` are `qa-f14-alpha` then
  `qa-f14-Beta` (case-insensitive order), without the symlink and the file;
  `locations` is `[{"label": "/", "path": "/"}]`. With `include_hidden=true`
  the hidden directories (`.qa-f14-hidden`, `.config`, ...) are added.
- **List subdirectories (`F14.subdirs`).** A tree with mixed case, a hidden
  directory, a file and a symlink.
  ```sh
  T="$F/subdirs"
  mkdir -p "$T/b" "$T/A" "$T/c" "$T/.hid"
  printf 'f\n' > "$T/f.txt"
  ln -s "$T/A" "$T/lnk"
  control-agent-server api GET /api/file/search_subdirs --query path="$T" --expect 200 --check items len-eq 3 \
    --check items.0.name eq A --check items.1.name eq b --check items.2.name eq c \
    --check items.0.path eq "$T/A" --check next_page_id missing --save F14.subdirs/default
  control-agent-server api GET /api/file/search_subdirs --query path="$T" --query include_hidden=true --expect 200 \
    --check items len-eq 4 --check items.0.name eq .hid
  ```
  Only `A`, `b`, `c` (case-insensitive order, absolute paths, no
  `next_page_id`); `.hid` appears first with `include_hidden=true`.
- **Pagination (`F14.subdirs-pagination`).** Two per page.

  Requires: `F14.subdirs`
  ```sh
  NEXT=$(control-agent-server api GET /api/file/search_subdirs --query path="$T" --query limit=2 --expect 200 \
    --check items len-eq 2 --check items.1.name eq b --field next_page_id)
  test "$NEXT" = c
  control-agent-server api GET /api/file/search_subdirs --query path="$T" --query limit=2 --query page_id="$NEXT" \
    --expect 200 --check items len-eq 1 --check items.0.name eq c --check next_page_id missing \
    --save F14.subdirs-pagination/last-page
  control-agent-server api GET /api/file/search_subdirs --query path="$T" --query limit=0 --expect 422
  control-agent-server api GET /api/file/search_subdirs --query path="$T" --query limit=101 --expect 422
  ```
  Page one is `A`, `b` with `next_page_id` `c` (the lowercase name of the next
  entry); page two is `c` with no cursor; `limit` 0 and 101 are 422.
- **Listing errors (`F14.subdirs-errors`).** Missing, file, relative, no path.

  Requires: `F14.subdirs`
  ```sh
  control-agent-server api GET /api/file/search_subdirs --query path="$T/missing" --expect 404 \
    --check detail eq 'Directory not found' --save F14.subdirs-errors/missing
  control-agent-server api GET /api/file/search_subdirs --query path="$T/f.txt" --expect 400 --check detail eq 'Path is not a directory'
  control-agent-server api GET /api/file/search_subdirs --query path=qa-f14 --expect 400 --check detail eq 'Path must be absolute'
  control-agent-server api GET /api/file/search_subdirs --expect 422
  ```
  The statuses are 404, 400, 400 and 422.
- **Paging past a case-only twin (`F14.subdirs-case-pagination`).**
  `Foo` and `foo` with one entry per page. Ties sort by the exact name, so
  `Foo` comes first; the recipe still reads page one and expects the other
  twin on page two.
  ```sh
  CASE_DIR="$F/case"
  mkdir -p "$CASE_DIR/Foo" "$CASE_DIR/foo"
  CASE_FIRST=$(control-agent-server api GET /api/file/search_subdirs --query path="$CASE_DIR" --query limit=1 \
    --expect 200 --check items len-eq 1 --field items.0.name)
  CASE_NEXT=$(control-agent-server api GET /api/file/search_subdirs --query path="$CASE_DIR" --query limit=1 \
    --expect 200 --check next_page_id exists --field next_page_id)
  if test "$CASE_FIRST" = Foo; then CASE_OTHER=foo; else CASE_OTHER=Foo; fi
  test "$CASE_FIRST" = Foo -o "$CASE_FIRST" = foo
  control-agent-server api GET /api/file/search_subdirs --query path="$CASE_DIR" --query limit=1 --query page_id="$CASE_NEXT" \
    --expect 200 --check items len-eq 1 --check items.0.name eq "$CASE_OTHER" --check next_page_id missing \
    --save F14.subdirs-case-pagination/page-2
  ```
  Page one holds one twin and a cursor. Page two holds exactly the other twin
  and no cursor: ties in the case-insensitive order break by the exact name,
  and the cursor is the exact name of the next entry, so it tells the twins
  apart.
- **Disabled archive formats (`F14.archive-tar`, `F14.archive-excludes`, `F14.archive-git-delta`, `F14.archive-auto-base`, `F14.archive-nested-repo`, `F14.archive-errors`).**
  Use an in-root repository, its parent and a missing fixture path. The endpoint
  returns the same denial before selecting a format or inspecting the directory.
  ```sh
  DENIED='Workspace archives are disabled in Experimental'
  control-agent-server api GET /api/file/archive --query path="$REPO" --query format=tar.gz --expect 403 \
    --check detail eq "$DENIED" --save F14.archive-tar/disabled
  control-agent-server api GET /api/file/archive --query path="$REPO" --query format=tar.gz --query use_default_excludes=false --query 'exclude=*.log' \
    --expect 403 --check detail eq "$DENIED" --save F14.archive-excludes/disabled
  control-agent-server api GET /api/file/archive --query path="$REPO" --query format=git-delta --query base_ref=HEAD \
    --expect 403 --check detail eq "$DENIED" --save F14.archive-git-delta/disabled
  control-agent-server api GET /api/file/archive --query path="$REPO" --expect 403 --check detail eq "$DENIED" --save F14.archive-auto-base/disabled
  control-agent-server api GET /api/file/archive --query path="$(dirname "$REPO")" --expect 403 --check detail eq "$DENIED" --save F14.archive-nested-repo/disabled
  control-agent-server api GET /api/file/archive --query path="$F/missing" --query format=zip --expect 403 --check detail eq "$DENIED" --save F14.archive-errors/disabled
  control-agent-server api GET /api/file/archive --expect 403 --check detail eq "$DENIED"
  ```
- **Documented archive denial (`F14.archive-format-doc`).**
  ```sh
  control-agent-server api GET /openapi.json --expect 200 --quiet --raw-out "$F/openapi.json"
  python3 - "$F/openapi.json" <<'PYDOC'
  import json, sys
  with open(sys.argv[1]) as source:
      paths = json.load(source)["paths"]
  for route in ("/api/file/archive", "/api/conversations/{runtime_conversation_id}/file/archive"):
      assert "disabled in Experimental" in paths[route]["get"]["responses"]["403"]["description"]
  PYDOC
  ```
- **Docker gateway archive (`F14.docker-archive`).** Use an unknown conversation
  on a fresh Docker-mode gateway. This exercises the gateway without provisioning a container.
  ```sh
  DK=$(control-agent-server launch --new --name f14-docker-archive --env OH_CONVERSATION_RUNTIME=docker --print-run)
  trap 'control-agent-server stop --run "$DK" >/dev/null' EXIT
  Z=00000000-0000-4000-8000-000000000014
  ROUTE="/api/conversations/$Z/file/archive"
  P="$DK/fixtures/served"
  control-agent-server api GET "$ROUTE" --run "$DK" --auth none --query path="$P" --expect 401
  control-agent-server api GET "$ROUTE" --run "$DK" --query path="$P" --expect 403 \
    --check detail eq 'Workspace archives are disabled in Experimental' --save F14.docker-archive/default
  for FORMAT in tar.gz git-delta; do
    control-agent-server api GET "$ROUTE" --run "$DK" --query path="$P" --query format="$FORMAT" --expect 403 \
      --check detail eq 'Workspace archives are disabled in Experimental' --save "F14.docker-archive/$FORMAT"
  done
  ```
- **Trajectory zip (`F14.trajectory`).** Download the model conversation's
  trajectory and compare it with the event count and the file on disk.
  ```sh
  HEX=$(printf '%s' "$CID" | tr -d -)
  NEV=$(control-agent-server api GET "/api/conversations/$CID/events/count" --field .)
  control-agent-server api GET "/api/file/download-trajectory/$CID" --expect 200 \
    --check-header content-disposition eq "attachment; filename=\"$HEX.zip\"" --raw-out "$AGENT_SERVER_VERIFY_RUN/private/traj.zip" --save F14.trajectory/zip
  python3 -c 'import json,sys,zipfile; z=zipfile.ZipFile(sys.argv[1]); h=sys.argv[2]; n=z.namelist(); assert h+"/meta.json" in n and h+"/base_state.json" in n, n; ev=[m for m in n if m.startswith(h+"/events/event-")]; assert len(ev) == int(sys.argv[3]), (len(ev), sys.argv[3]); s=json.loads(z.read(h+"/base_state.json")); assert s["agent"]["llm"]["api_key"] == "**********", "api_key not redacted"; assert not any(b"gAAAAA" in z.read(m) for m in n), "Fernet ciphertext in the zip"' "$AGENT_SERVER_VERIFY_RUN/private/traj.zip" "$HEX" "$NEV"
  grep -q '"api_key": *"gAAAAA' "$AGENT_SERVER_VERIFY_RUN/server/workspace/conversations/$HEX/base_state.json"
  control-agent-server api GET "/api/file/download-trajectory/$HEX" --expect 200 --raw-out "$AGENT_SERVER_VERIFY_RUN/private/traj-hex.zip"
  python3 -m zipfile -t "$AGENT_SERVER_VERIFY_RUN/private/traj-hex.zip" > /dev/null
  for i in 1 2 3 4 5; do test -z "$(find "$AGENT_SERVER_VERIFY_RUN/server/workspace/conversations" -maxdepth 1 -name '*.zip')" && break; sleep 0.2; done
  test -z "$(find "$AGENT_SERVER_VERIFY_RUN/server/workspace/conversations" -maxdepth 1 -name '*.zip')"
  ```
  The zip is `<hex>.zip` with `<hex>/meta.json`, `<hex>/base_state.json` and
  one `events/event-*.json` per event (the count matches `events/count`). On
  disk the LLM key is Fernet ciphertext (`gAAAAA...`); in the zip it is
  `**********` and no ciphertext remains anywhere. The hex form of the id
  works too, and the temp zip under the conversations directory is removed.
- **Trajectory errors (`F14.trajectory-errors`).**
  ```sh
  control-agent-server api GET /api/file/download-trajectory/00000000-0000-4000-8000-00000000f14a --expect 404 \
    --check detail eq 'Conversation not found' --save F14.trajectory-errors/unknown
  control-agent-server api GET /api/file/download-trajectory/qa-f14-not-a-uuid --expect 422
  ```
  404 for an unknown id, 422 for a malformed one.
- **Concurrent trajectory downloads (`F14.trajectory-concurrent`).**
  Up to five rounds of six parallel downloads of the same conversation (two
  browser tabs or a retry are enough in practice). The burst stops after the
  first round with a broken download, so a regression reproduces almost
  surely and passing needs 30 clean concurrent downloads.
  ```sh
  CC="$AGENT_SERVER_VERIFY_RUN/private/concurrent"
  mkdir -p "$CC"
  control-agent-server api GET "/api/file/download-trajectory/$CID" --expect 200 --raw-out "$CC/single.zip"
  python3 -m zipfile -t "$CC/single.zip" > /dev/null
  cat > "$CC/burst.sh" <<'SH'
  for r in 1 2 3 4 5; do
    for i in 1 2 3 4 5 6; do
      curl -sS -o "$CC/$r-$i.zip" -w '%{http_code}' -H "X-Session-API-Key: $SESSION_API_KEY" \
        "$AGENT_SERVER_URL/api/file/download-trajectory/$CID" > "$CC/$r-$i.status" 2> "$CC/$r-$i.err" &
    done
    wait
    for i in 1 2 3 4 5 6; do
      if [ "$(cat "$CC/$r-$i.status")" != 200 ] || ! python3 -m zipfile -t "$CC/$r-$i.zip" > /dev/null 2>&1; then
        echo "round $r: download $i is broken"; exit 0
      fi
    done
    echo "round $r: six valid zips"
  done
  SH
  control-agent-server exec --env CID="$CID" --env CC="$CC" --save F14.trajectory-concurrent/burst -- sh "$CC/burst.sh"
  test -s "$CC/1-6.status"
  BROKEN=$(for s in "$CC"/[1-5]-[1-6].status; do n=$(basename "$s" .status); z="${s%.status}.zip"; c=$(cat "$s"); if [ "$c" != 200 ]; then echo "$n:$c"; elif ! test -s "$z"; then echo "$n:200-empty"; elif ! python3 -m zipfile -t "$z" > /dev/null 2>&1; then echo "$n:200-badzip"; fi; done)
  control-agent-server assert --value="$BROKEN" --check . eq ''
  ```
  A single download is a valid zip, and every concurrent download is 200
  with a valid zip, in all five rounds: each request builds its own temp zip
  (`<conversations_path>/.<hex>-<random>.zip`) and removes only that one
  after sending, while the download is still named `<hex>.zip`. At most two
  zips build at once, and each download first removes temp zips over an hour
  old left by a killed server. A shared
  temp path shows up here as a 500 or a truncated 200. If a download breaks,
  the burst's output names it, and each `<round>-<n>.err` holds curl's error.
- **Conversation-scoped transfer (`F14.scoped-transfer`).** Read the file the
  agent wrote, then upload, download and create a directory inside the
  workspace.
  ```sh
  control-agent-server api GET "/api/conversations/$CID/file/download" --query path="$WS/qa-f14-agent.txt" --expect 200 \
    --raw-out "$F/agent.txt" --save F14.scoped-transfer/agent-file
  grep -qx hi "$F/agent.txt"
  control-agent-server api POST "/api/conversations/$CID/file/upload" --query path="$WS/qa-f14-up/blob.bin" --file file="$F/blob.bin" \
    --expect 200 --check success eq true --save F14.scoped-transfer/upload
  control-agent-server api GET "/api/conversations/$CID/file/download" --query path="$WS/qa-f14-up/blob.bin" --expect 200 --raw-out "$F/scoped.bin"
  cmp "$F/blob.bin" "$F/scoped.bin"
  control-agent-server api GET /api/file/download --query path="$WS/qa-f14-up/blob.bin" --expect 200 --raw-out "$F/scoped-global.bin"
  cmp "$F/blob.bin" "$F/scoped-global.bin"
  control-agent-server api POST "/api/conversations/$CID/file/create_directory" --query path="$WS/qa-f14-dir/sub" --expect 200 --check success eq true
  test -d "$WS/qa-f14-dir/sub"
  control-agent-server api GET "/api/conversations/$CID/file/download" --query path="$WS/qa-f14-missing.txt" --expect 404 --check detail eq 'File not found'
  control-agent-server api GET "/api/conversations/$CID/file/download" --query path="$WS" --expect 400 --check detail eq 'Path is not a file'
  ```
  The scoped download returns the agent's `hi`; the scoped upload lands in the
  workspace (the global route reads the same bytes); the scoped
  `create_directory` creates the nested directory; inside the workspace the
  handler's own 404 and 400 apply.
- **Workspace path guard (`F14.scoped-path-guard`).** Address `CID`'s
  workspace through `CID2`'s scope in every way that should escape.
  ```sh
  control-agent-server api GET "/api/conversations/$CID2/file/download" --query path="$WS/qa-f14-agent.txt" --expect 422 \
    --check detail eq 'path must be inside the conversation workspace' --save F14.scoped-path-guard/other-workspace
  control-agent-server api GET "/api/conversations/$CID2/file/download" --query path="$WS2/../$(basename "$WS")/qa-f14-agent.txt" --expect 422
  ln -s "$WS" "$WS2/qa-f14-escape"
  control-agent-server api GET "/api/conversations/$CID2/file/download" --query path="$WS2/qa-f14-escape/qa-f14-agent.txt" --expect 422
  control-agent-server api GET "/api/conversations/$CID2/file/download" --query path="${WS2}-sibling/x.txt" --expect 422
  control-agent-server api GET "/api/conversations/$CID2/file/download" --query path=qa-f14-agent.txt --expect 422
  control-agent-server api GET "/api/conversations/$CID/file/download" --query path="$WS/qa-f14-up/../qa-f14-agent.txt" --expect 200
  control-agent-server api POST "/api/conversations/$CID2/file/upload" --query path="$WS/qa-f14-intruder.txt" --file file="$F/v2.txt" --expect 422
  control-agent-server api POST "/api/conversations/$CID2/file/create_directory" --query path="$WS/qa-f14-intruder-dir" --expect 422
  test ! -e "$WS/qa-f14-intruder.txt"
  test ! -e "$WS/qa-f14-intruder-dir"
  control-agent-server api GET /api/file/download --query path="$WS2/qa-f14-escape/qa-f14-agent.txt" --expect 200 \
    --save F14.scoped-path-guard/global-same-path
  ```
  Another workspace, `..` traversal, a symlink inside `WS2` that points at
  `WS`, a sibling directory sharing `WS2`'s prefix, and a relative path are all
  `422 path must be inside the conversation workspace` (the dependency runs
  before the handler, so a relative path is 422 here, not 400); the refused
  upload and directory never appear. The guard resolves the path rather than
  refusing every `..`: `$WS/qa-f14-up/../qa-f14-agent.txt` through `CID`'s
  own scope is 200. The global route serves the same symlinked path with 200.
- **Unknown or malformed conversation (`F14.scoped-conversation-errors`).**
  ```sh
  control-agent-server api GET /api/conversations/00000000-0000-4000-8000-00000000f14b/file/download --query path="$WS/qa-f14-agent.txt" \
    --expect 404 --check detail contains 'Conversation not found' --save F14.scoped-conversation-errors/unknown
  control-agent-server api POST /api/conversations/00000000-0000-4000-8000-00000000f14b/file/create_directory --query path="$F/unknown-scope" --expect 404
  test ! -e "$F/unknown-scope"
  control-agent-server api GET /api/conversations/qa-f14-not-a-uuid/file/download --query path="$WS/qa-f14-agent.txt" --expect 422
  control-agent-server api GET "/api/conversations/$CID/file/download" --expect 422
  ```
  An unknown runtime conversation is 404 and creates nothing; a malformed id
  and a missing `path` are 422.
- **Scoped trajectory and archive (`F14.scoped-trajectory-archive`).**
  ```sh
  control-agent-server api GET "/api/conversations/$CID/file/download-trajectory/$CID" --expect 200 \
    --raw-out "$AGENT_SERVER_VERIFY_RUN/private/scoped-traj.zip" --save F14.scoped-trajectory-archive/trajectory
  python3 -m zipfile -t "$AGENT_SERVER_VERIFY_RUN/private/scoped-traj.zip" > /dev/null
  control-agent-server api GET "/api/conversations/$CID/file/download-trajectory/$CID2" --expect 422 \
    --check detail eq 'Trajectory must belong to the selected conversation'
  control-agent-server api GET "/api/conversations/$CID/file/download-trajectory/qa-f14-not-a-uuid" --expect 422 \
    --check detail eq 'Invalid trajectory conversation id'
  for FORMAT in tar.gz git-delta; do
    control-agent-server api GET "/api/conversations/$CID/file/archive" --query path="$WS" --query format="$FORMAT" --expect 403 \
      --check detail eq 'Workspace archives are disabled in Experimental' --save "F14.scoped-trajectory-archive/$FORMAT"
  done
  Z=00000000-0000-4000-8000-000000000014
  control-agent-server api GET "/api/conversations/$Z/file/archive" --query path="$WS" --expect 403 \
    --check detail eq 'Workspace archives are disabled in Experimental'
  ```
- **SDK workspace (`F14.sdk-workspace`).** `RemoteWorkspace.file_upload` and
  `file_download`, first on the host (`/api/file/...`), then scoped to `CID`
  (`runtime_conversation_id`, `/api/conversations/{id}/file/...`). The plain
  workspace is built with a `pathlib.Path` `working_dir`, the scoped one with
  a string.
  ```sh
  cat > "$F/sdk_files.py" <<'PY'
  import os
  import sys
  from pathlib import Path
  from uuid import UUID

  from openhands.sdk.workspace.remote.base import RemoteWorkspace

  fixtures, ws, cid = Path(sys.argv[1]), Path(sys.argv[2]), UUID(sys.argv[3])
  host, key = os.environ["AGENT_SERVER_URL"], os.environ["SESSION_API_KEY"]
  blob = (fixtures / "blob.bin").read_bytes()
  plain = RemoteWorkspace(host=host, api_key=key, working_dir=fixtures)  # a pathlib.Path
  assert plain.working_dir == str(fixtures), plain.working_dir
  scoped = RemoteWorkspace(host=host, api_key=key, working_dir=str(ws), runtime_conversation_id=cid)
  for name, w, remote in (
      ("plain", plain, fixtures / "sdk" / "blob.bin"),
      ("scoped", scoped, ws / "qa-f14-sdk" / "blob.bin"),
  ):
      up = w.file_upload(fixtures / "blob.bin", remote)
      assert up.success and up.error is None, (name, up)
      assert remote.read_bytes() == blob, name
      local = fixtures / f"sdk-{name}.out"
      down = w.file_download(remote, local)
      assert down.success and down.file_size == len(blob), (name, down)
      assert local.read_bytes() == blob, name
  refused = scoped.file_upload(fixtures / "v2.txt", fixtures / "sdk-outside.txt")
  assert not refused.success and "422" in (refused.error or ""), refused
  assert not (fixtures / "sdk-outside.txt").exists()
  print("SDK_FILES_OK")
  PY
  control-agent-server exec --expect-output SDK_FILES_OK --save F14.sdk-workspace/program -- .venv/bin/python "$F/sdk_files.py" "$F" "$WS" "$CID"
  ```
  Both workspaces upload the blob (the file on disk matches) and download it
  back byte for byte (the `Path` `working_dir` is stored as its string); the
  scoped workspace's upload outside `WS` returns
  `success=False` with the 422 in `error` (the SDK swallows HTTP errors into
  the result) and writes nothing.
- **Restart (`F14.restart`).** Restart the server and read everything back.

  Requires: `F14.trajectory`
  ```sh
  control-agent-server restart
  control-agent-server api GET /api/file/download --query path="$F/xfer/a/b/blob.bin" --expect 200 --raw-out "$F/after-restart.out"
  cmp "$F/v2.txt" "$F/after-restart.out"
  control-agent-server api GET "/api/conversations/$CID/file/download" --query path="$WS/qa-f14-up/blob.bin" --expect 200 \
    --raw-out "$F/after-restart-scoped.bin" --save F14.restart/scoped-download
  cmp "$F/blob.bin" "$F/after-restart-scoped.bin"
  control-agent-server api GET "/api/conversations/$CID/file/download-trajectory/$CID" --expect 200 \
    --raw-out "$AGENT_SERVER_VERIFY_RUN/private/after-restart.zip" --save F14.restart/trajectory
  python3 -c 'import sys,zipfile; n=zipfile.ZipFile(sys.argv[1]).namelist(); ev=[m for m in n if m.startswith(sys.argv[2]+"/events/event-")]; assert len(ev) >= int(sys.argv[3]), (len(ev), sys.argv[3])' "$AGENT_SERVER_VERIFY_RUN/private/after-restart.zip" "$HEX" "$NEV"
  control-agent-server api GET "/api/conversations/$CID2/file/download" --query path="$WS/qa-f14-agent.txt" --expect 422
  control-agent-server doctor
  ```
  The overwritten global file, the scoped upload and the trajectory (at least
  as many events as before) are all served after the restart, the restored
  conversation still binds its scope (the guard still refuses `WS` through
  `CID2`), and `doctor` is ok.
- **Init-time conversations path (`F14.trajectory-init-path`).**
  A second server starts dormant;
  `POST /api/init` (`--auth init` sends that run's secret key in
  `X-Init-API-Key`) moves its conversations to a fixture directory. The trap
  stops the second server even when an assertion fails; its evidence stays in
  its own run directory.
  ```sh
  B=$(control-agent-server launch --new --name f14-init --deferred-init --print-run)
  trap 'control-agent-server stop --run "$B" > /dev/null' EXIT
  BP="$B/fixtures/qa-f14-conversations"
  mkdir -p "$BP"
  control-agent-server api POST /api/init --run "$B" --auth init \
    --json "{\"conversations_path\": \"$BP\"}" --expect 200 --check state eq ready
  control-agent-server llm preset deepseek --run "$B"
  BCID=$(control-agent-server conversation start --run "$B" --tools file_editor --no-autotitle --print-id)
  test -d "$BP/$(printf '%s' "$BCID" | tr -d -)"
  control-agent-server api GET "/api/conversations/$BCID" --run "$B" --expect 200 --check id eq "$BCID"
  control-agent-server api GET "/api/file/download-trajectory/$BCID" --run "$B" --expect 200 --save F14.trajectory-init-path/global
  control-agent-server api GET "/api/conversations/$BCID/file/download-trajectory/$BCID" --run "$B" --expect 200 \
    --save F14.trajectory-init-path/scoped
  ```
  The conversation is persisted under the init-time path and `GET` finds it.
  Both trajectory routes return its zip: `download_trajectory` reads
  `conversations_path` from the config `POST /api/init` installed on
  `app.state`, not the launch-time default.

## Gotchas

- The upload destination is the `path` query parameter, not a form field, and
  the multipart field must be named `file`. The response is
  `{"success": true, "file_size": N}`, the bytes written; the SDK and
  TypeScript consumers report that `file_size` (`F14.upload-size`).
- Upload truncates the target before streaming, so a failed upload can leave
  a partial file; it is not atomic (`F14.upload-atomic`). That recipe lowers
  the second server's `RLIMIT_FSIZE` with `prlimit` (util-linux, Linux only);
  Python ignores `SIGXFSZ`, so the write fails with `EFBIG` instead of
  killing the server. A body under 1 MB stays in Starlette's in-memory
  spool, so the limit hits the handler's write, not the multipart parser.
- The launcher sets `workspace_root` to the run directory (the default
  project, `fixtures/` and `worktrees/` are inside it) for downloads,
  workspace previews. Conversations may start anywhere; one outside the
  root runs, but its files are not served (`F16.root-guard`). Working in a directory or saving it as a workspace
  grants no file access. Upload and `create_directory` accept absolute paths.
- Outside paths are 403 before the handler looks at the disk, so a missing
  file outside a root is 403, not 404; inside a root the 404 and 400 apply.
- The protected list is the server's own state (config file, conversations,
  bash events, persistence directories), `HOME` credential directories
  (`.ssh`, `.gnupg`, `.aws`, `.azure`, `.kube`, `.docker`, `.netrc`,
  `.git-credentials`, `.config/gh`, `.config/gcloud`, `.openhands`) and
  `/proc`, `/sys`, `/dev`. The launcher's `private/` key files are not on it;
  they are refused only because `private/` links outside the root. The filesystem
  root `/` disables file serving if configured as `workspace_root`.
- Scoped path checks happen in a router dependency: relative and outside paths
  are 422 there, while the same relative path on a global route is 400.
  `home` and `search_subdirs` have no scoped variant.
- `search_subdirs`' cursor is the exact name of the next entry (a lowercase
  cursor still resumes case-insensitively); an unknown `page_id` silently
  restarts at the first page. Case-only twins page apart
  (`F14.subdirs-case-pagination`). `home` lists at most 50 favorites, with no
  pagination. 403 (`Permission denied`) cannot be reproduced as root.
- `F14.home` counts favorites exactly: it relies on the launcher's private
  `HOME` holding only hidden entries (`.config`, `.gitconfig`, `.openhands`).
- The upstream archive implementation remains available to library callers.
  The Experimental HTTP routes return 403 for both supported archive formats.
- `download-trajectory` only checks that `<conversations_path>/<hex>/` exists,
  not that the conversation is loaded; it includes lease files and every
  event file, skips a top-level `acp/` directory, and redacts JSON/JSONL
  credential fields plus any Fernet token. Each request builds its own temp
  zip (`F14.trajectory-concurrent`) and reads `conversations_path` from the
  live server context's config, so it follows an init-time path
  (`F14.trajectory-init-path`).
- No file route emits conversation events or WebSocket frames; their second
  views are downloads, listings and the disk.
- On a deferred-init server every route here is 503 until `POST /api/init`
  (the deferred-init family owns that gate).
- The agent gets only `file_editor` (`conversation start --tools file_editor`),
  so the family needs no `tmux`; the model's one job is to write
  `qa-f14-agent.txt`, which the scoped download then reads.
