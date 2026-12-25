# Nightly Server Verify evidence for December 25, 2026

- Canvas main `e3f6728d56f179f9b8eba27c944096d32ce529c64bc1c75fcd86523b760a2a64`
- Server and SDK main `096907fd5737c4745162d3cd09b444037dacd61b1db0dc31005e888dc3a7461c`
- Server doctor matched the full source commit and reported Server and SDK versions 1.67.0. Paired Canvas build `abc335fa279126e0` boots against that Server. Its required minimum is 1.64.0.

The earlier F03 replay reported 24 passes, one expected CORS failure and a missing-key exception in the child-launcher recipe. The family declared an LLM prerequisite, so the full runner could also skip the credential-free deferred-init checks. The recipe uses a direct DeepSeek request and reads `DEEPSEEK_API_KEY` explicitly.

Move that prerequisite to the child-launcher recipe. The family remains runnable with Git and disposable loopback fixtures. A fresh replay of F03 on pinned Server main with the revised verifier produced 24 passes, one expected CORS failure and one blocked live child-launcher recipe. The capabilities report lists the same blocked recipe with either no credentials or a synthetic proxy-only configuration. The five capability test cases passed. The child-launcher assertions remain in place. [Recipe results and capability observations](F03-results.json) · [Map check](map-check.json)

Reproduce from the verifier checkout using the standard Server driver and the pinned Server checkout as the runtime.

~~~sh
control-agent-server map check
control-agent-server capabilities
control-agent-server map run --file F03 --fresh --record --keep-going --timeout 150 --checkout "$PINNED_SERVER"
~~~

The December 8 Server and SDK baselines remain held. The live DeepSeek child launch, complete maintenance passes and linked-issue replays remain open. No provider request was made for this change.
