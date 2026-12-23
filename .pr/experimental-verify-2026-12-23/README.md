# Server Verify map evidence for December 23, 2026

- Server and SDK main `637b2678da441ae1470f10e8c6276b11b56d326c22730713454cc255ec59bfa0`
- Paired Canvas main `e5a46331471d23e03522741ab2b85b29ff3ae8840aeae266ec423bd63e380bb7`
- Paired smoke Canvas build `a9e2a12acfbf88c8`, Server `1.67.0`, Canvas minimum `1.64.0`

Run `control-agent-server map run --file F37 --fresh --record --keep-going` and `control-agent-server map run --file F18 --only F18.corrupted-files,F18.experimental-features --fresh --record --keep-going` from a source checkout with workspace dependencies and the TypeScript client's committed lockfile installed. Both used fresh local state. The reaction payload check used the map's scripted loopback recorder to verify the exact follow-up request and absence of an agent-generated reaction line. No paid provider was used.

[F37 results](F37-ledger.json) cover the retired switch, explicit reaction tools, REST create and remove, validation, active-branch targets, exact provider payload projection, the built TypeScript client, retired environment configuration, and the returned event's parent. The three real-model paths remain blocked. [F18 results](F18-ledger.json) cover unset defaults, settings and named-secret fixtures, current and retired switch handling, corrupt-file refusal, recovery and file preservation. The corrupt settings patch through the registered `ask_user` switch still returns HTTP 409. The projected receipts exclude credentials and use disposable fixtures.

Both map baselines stay at `292b2a83e9cc5752d6e4b433a89f99c0c60dd532a0894fc7172f8c50948b78b3`. Full maintenance coverage remains incomplete. The F18 upgrade-from-release recipe still needs a release tag in the fork and was outside this correction.
