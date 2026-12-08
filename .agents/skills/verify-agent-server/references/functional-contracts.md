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
