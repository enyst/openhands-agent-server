# Nightly Server Verify evidence for December 26, 2026

- Server and SDK main `5a530c33aa48730b0831e3fe5f78647979ce4db872249165bcefbf822898fe77`
- Canvas main `3852847305308b554e0c132bcefa45f54fddc40186cfb2e726406551da284873`
- Server doctor matched the full Server source commit and both runtimes reported 1.67.0. Paired Canvas build `d8e941593fc6283f` loaded against that Server. Its required minimum is 1.64.0.

The deferred-init worktree recipe successfully created its conversation in the delivered directory, but Git listed an absolute canonical path and the recipe compared it with a path containing `..`. The selector also needed to run successful deferred init when replayed alone. The updated recipe keeps the API path, checked-out branch, and empty boot-root assertions. Git's porcelain output must contain the exact canonical worktree entry. Fresh setup, init, and the worktree recipe passed together when selected on their own.

The conversation lifecycle map previously set up DeepSeek ahead of every recipe. With no provider credentials, setup exited before creating the disposable workspace, and later checks could not exercise the conversation lifecycle. The shared setup now saves the existing loopback finish fixture as a named profile. It exercises saved settings, inline agents, and stored profiles without making a provider request. The actual DeepSeek reply and restart-persistence recipes keep their live requirements. [Recipe results](recipe-results.json) · [Map check](map-check.json)

Independent review found that the cold-read recipe depended on the live restart. It now restarts the isolated Server itself. The four catalog reads still have to leave the lease absent, and the final-response read still has to claim it. The child-start recipe describes its inherited loopback fixture and retains the shared, worktree, and non-git fallback assertions. The review replay covers cold reads and both child-launch recipes with a canonical run directory.

Replay using the verifier checkout and the pinned Server runtime with a canonical run directory.

~~~sh
control-agent-server map check
control-agent-server map run --file F03 --only F03.init-delivered-worktree-root --fresh --record --checkout "$PINNED_SERVER"
control-agent-server map run --file F04 --only F04.create-settings,F04.create-worktree,F04.create-agent-profile,F04.run-real,F04.restart-persist --fresh --record --keep-going --timeout 200 --checkout "$PINNED_SERVER"
control-agent-server map run --file F04 --only F04.read-no-hydrate,F04.child-start,F04.child-unborn --fresh --record --keep-going --timeout 200 --checkout "$PINNED_SERVER"
~~~

The Server and SDK maintenance baselines remain at December 8. This evidence covers the selected verifier changes. The full maintenance pass, linked-issue replays, and live-provider checks remain open.
