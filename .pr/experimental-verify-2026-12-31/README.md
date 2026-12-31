# Experimental Verify nightly · 2026-12-31

`F38.catalog` and `F38.picked` now run with idle placeholder conversations. The prior recipe’s shared setup exited 3 without a DeepSeek key. With `--keep-going`, the catalog and tool-selection assertions still passed after that setup failure. The revised shared setup passed without credentials and wrote the target’s synthetic note with `run: false`. The first selected model-backed bullet prepares the DeepSeek profile and the second reuses it when both run. A failed setup stops subsequent model turns for that replay.

| Runtime input | Pin |
| --- | --- |
| Exact Server main and Server/SDK source tested | `c20f0783bd85f12c9269c7cf760adef222bb113d22fa8253f194d1c6b2d7dcad` |
| Paired Canvas main | `095ca30f7e796558bcf3b9a91d2d4bb04f566ab184539a6d76926d41045a60bf` |

Both runs used isolated loopback instances of Server and SDK 1.67.0 from the same source checkout. The revised recipe passed the setup, verified both catalog entries are selectable and outside the default set, and verified the explicit pair was included only when requested. It also checked that the retired `conversation_mentions` switch is absent. The `find`, `read`, and `read-only` IDs remained blocked without an approved model. No paid calls ran.

A local shell fixture replayed the setup guards in separate shells. It recorded one setup attempt for each single-bullet selection, for both bullets together, and when setup failed.

```sh
control-agent-server map run --file F38 --fresh --record --keep-going --checkout <pinned-server-checkout>
```

[Before and after recipe results and selected HTTP evidence](f38-results.json)

The December 8 Server and SDK maintenance baselines stay at `292b2a83e9cc5752d6e4b433a89f99c0c60dd532a0894fc7172f8c50948b78b3`. Ownership matched all 42 Server families and 20 of 21 SDK families. Full family and linked-issue coverage remains outstanding, including the approved model and ACP setups, protected runtimes, and a release tag for the upgrade recipe. There is no dependency PR.
