# Experimental Verify delta for 2026-12-16

The full Server and SDK main pin was `0455423e3603270bff2a0165aa6aef272148d0c7388ca860c701100b9b02597d`. The paired Canvas main pin was `2b3a04f5a8315d0cbe238dbb6acf081722f7d623a049d98a0a6ab63912b159ae`, loaded build `483f847874e536fb`. The paired runtime served Server 1.67.0, above Canvas’s minimum 1.63.1, and its installed Server, SDK, tools, and workspace Python files matched the pinned source byte for byte.

| Recipe | Expected | Observed |
| --- | --- | --- |
| `F06.send-queue-now` | The queued message leaves the queue immediately and appears once before the same turn finishes. Repeating the operation returns 404. | Two fresh Server runs passed. The POST returned 200 in 37 ms and 66 ms. The queue was empty while the run was active. Both logs put the user message after the tool observation and before the finished update. |
| `F18.experimental-features` | All nine flags, including `message_queue`, start off. Reads and refused updates leave the settings file untouched. | Passed on the pinned Server. |
| `F18.experimental-switch` | All nine flags persist through an on, restart, and off cycle. | Passed on the pinned Server. The settings file and readback agreed at each check. |

The queue test used an isolated Server and its checked-in loopback model fixture, a synthetic `sleep` command, and a fresh conversation per attempt. The settings recipes ran on their own disposable state through `control-agent-server map run --file F18 --only F18.experimental-features,F18.experimental-switch --fresh --record`. [Recorded observations](results.json) retain the route status, event order, switch values, and source audit without session material or full model transcripts.

The static Server map now validates 1,181 IDs in 42 families, and its route coverage reports 251 driven routes with no owned route missing a recipe. The SDK map validates 518 IDs in 21 families. The SDK reasoning-stream and metrics failures and two model-routing accounting failures reproduced on both the recorded baseline and the target. Other replay failures and blocked cases remain outside the scope of this correction. The full bootstrap delta still lacks required provider, automation, and runtime fixture evidence. Both Server and SDK baseline lines remain at the recorded import commit, `292b2a83e9cc5752d6e4b433a89f99c0c60dd532a0894fc7172f8c50948b78b3`. No dependency PR is required.
