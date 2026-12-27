# Nightly Server and SDK Verify evidence for December 27, 2026

- Server and SDK main `0cca411776c8eb9609aba022cc3d65f4e663b900c59f5a3f543a824f74f9cb06`
- Canvas main `a800e66ec9d9f49b0f32a235f3459b09db35009a68039268a8d0612899d6162c`
- Previous Server and SDK maintenance baseline `292b2a83e9cc5752d6e4b433a89f99c0c60dd532a0894fc7172f8c50948b78b3`

The [S02.metrics cache-write recipe](sdk-responses-cache.json) reproduced the missing count from upstream #6691 twice on the baseline. Both attempts returned 0 for Responses cache writes and 600 for Chat Completions cache writes. Two fresh attempts on pinned main returned 600 for both. The Responses cache-read count was 200 in all four attempts. Experimental #42 adds Responses cache-write normalization. The map now records the verified fix and keeps the existing assertions.

The recipe calls the public SDK with its checked-in loopback provider fixture. Each attempt used a fresh run and the source workspace for that revision. No live provider request was made.

~~~sh
export SDK_VERIFY_RUN=$(control-sdk new --field run)
control-sdk program S02/llm_calls --arg responses-stream \
  --check chat_cache_write eq 600 --check responses_cache_read eq 200 --check responses_cache_write eq 600
~~~

The Server CLI doctor confirmed the exact main build and Server/SDK 1.67.0. The source-built Canvas paired with it served build `2156cf4283ed9a7c` and cleared the 1.64.0 compatibility minimum.

Both Server and SDK maintenance baselines stay at December 8. This update covers the cache-write recipe. Full maintenance, other linked-issue replays, and live-provider checks remain open.
