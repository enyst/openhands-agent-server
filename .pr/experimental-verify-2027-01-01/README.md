# Experimental Verify nightly · 2027-01-01

Server and SDK main `40c46279a938109fddad637bd541b84f6af0df264dc6ff4d454701b2355cd744` was the tested source. The paired Canvas source was `616cd49603fcc515e8556f64c8a6bde9cc384be06f522523c43854262c9ca81f`. Server replays ran from the locked checkout on loopback with isolated state. The pause recipe used a scripted loopback model to hold a request in flight. There were no live model calls.

| Recipe | Observation |
| --- | --- |
| `F02.default-bind` | Cloud could not create the required private network namespace. The verifier now records a blocked result before starting the binding checks. Synthetic cases exercised a missing tool, a successful probe, a refused probe, and a timed-out probe. The binding assertions still require a usable namespace. |
| `F05.pause-running` | One full-pass capture first reported the paused state and missed the transition. Two fresh replays of the original recipe passed. Two fresh runs of the revised recipe waited for the running state on the socket, then saw the pause event and paused state. The pause request still had to meet the three-second limit and a second run request still returned 409. |
| `F16.restart` | The restored workspace returned 200 with header authentication. The old browser cookie returned 401, renewal returned 204, and the fresh cookie served the workspace with 200. Placeholder conversations exercise these checks without a provider. The agent-written artifact still requires DeepSeek and was recorded as blocked. |

[Structured receipts](verifier-results.json)

Map check, route coverage, and Ruff passed. This maintenance change keeps the December 8 Server and SDK baselines. The affected Server and SDK families still have coverage gaps, including live-model calls, protected runtimes, and remaining behavior replays. No dependency PR.
