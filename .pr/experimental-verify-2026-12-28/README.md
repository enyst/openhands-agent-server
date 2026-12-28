# Experimental Verify nightly, December 28, 2026

- Canvas main `e292491db7313007320a7cc777a57eb27c9ac55577949e16fb8e03fd5152b29a`
- Server and SDK main `99d282b3321be1d3083a1fdf9b12ec64f6c6f20ef332faca0307583806c06132`
- Server and SDK maintenance baseline `292b2a83e9cc5752d6e4b433a89f99c0c60dd532a0894fc7172f8c50948b78b3`, December 8

A fresh source Server passed doctor and the F09 ACP effort OpenAPI and native reasoning effort recipes. The legacy route advertised deprecation from v1.69.0, scheduled removal in v1.74.0, and a current replacement. The native recipe still tested setting and clearing effort and refusing unsupported values. [Server evidence](server-replay.json)

A scripted SDK conversation wrote to a synthetic store that reported ENOSPC. Both run entry points preserved the cause in ConversationRunError. Read-only state stayed accessible, saves reported the outage, and the reopened conversation finished without duplicate events once storage recovered. The existing generic run-error recipe also passed. [SDK recipe ledger](sdk-replay.json) · [SDK observations](disk-full.json)

This is a partial maintenance pass. Model-backed recipes, the F18 release-upgrade fixture, and protected credential checks requiring an isolated runner have coverage gaps. The separate reactions maintenance work is already in [Server #77](https://github.com/enyst/openhands-agent-server/pull/77). Both December 8 baselines stay in place. The map corrections have no dependency PR.
