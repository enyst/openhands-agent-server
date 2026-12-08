# Workspace and file contracts

These entries retain the upstream feature IDs and wording.

## Saved workspaces

[Upstream feature map](https://github.com/OpenHands/software-agent-sdk/blob/1647af0ad88c722efc912fd6ff3955c850f28182/.agents/skills/verify-agent-server/references/feature-map/F17-workspaces-registry.md)

- `F17.list-empty`: on a fresh persistence directory `GET /api/workspaces` returns `{"workspaces": [], "workspaceParents": []}` and creates no `workspaces.json`.
- `F17.add-workspaces`: `POST /api/workspaces` registers a git repository and a plain directory in request order and answers the whole document; `GET` and `workspaces.json` (mode `0600`, `schema_version` 1) show the same entries.
- `F17.idempotent-add`: re-posting a registered path, or the same path twice in one body, answers 200 and keeps exactly one entry, the first, with its original `id` and `name`.
- `F17.delete-workspace`: `DELETE /api/workspaces?path=` answers `{"deleted": true}` and removes only that entry, from the list and from the file, keeping the others in order.

## File transfer

[Upstream feature map](https://github.com/OpenHands/software-agent-sdk/blob/1647af0ad88c722efc912fd6ff3955c850f28182/.agents/skills/verify-agent-server/references/feature-map/F14-files.md)

- `F14.upload-download`: a multipart upload creates missing parent directories, a download returns byte-identical bytes as an `application/octet-stream` attachment named after the basename, and a second upload to the same path replaces the content.

The next three entries are specific to this repository. The global download and archive routes read only inside a workspace root: the default workspace, the worktree root, every conversation's working directory, every saved workspace, and `file_access_roots` in the config. The filesystem root is never a root. Upload and `create_directory` are unchanged.

- `F14.workspace-guard`: the global download and archive refuse every path outside the workspace roots with 403 `Path is outside the workspace`. This covers `/proc/self/environ`, the server config file, an outside file, a missing outside file (403, not 404), `..` traversal, a sibling directory sharing a root's prefix, and symlinks to an outside file, an outside directory or `/proc/self/environ`. A symlink that stays inside a root is served.
- `F14.workspace-roots`: a directory outside the roots is 403 until it is saved with `POST /api/workspaces`. While saved, it can be downloaded from and archived. After `DELETE /api/workspaces` it is 403 again.
- `F14.protected-paths`: inside a root, the server's own state and `HOME` credential directories stay out of reach with 403 `Path is not available for download`. Examples are the persistence directory, the conversations directory, the config file, `~/.ssh` and `~/.openhands`, as well as `/proc`, `/sys` and `/dev`. An ordinary `HOME` file is served. An archive of a directory that holds a protected path is 403.
