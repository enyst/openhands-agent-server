# Experimental Verify nightly · 2026-12-30

The December 8 Server and SDK maintenance baselines stay at `292b2a83e9cc5752d6e4b433a89f99c0c60dd532a0894fc7172f8c50948b78b3`. The delta reached all 42 Server families and 20 of 21 SDK families. This handoff records the verified Server map change. The broader replay still needs full family and issue-closure coverage, an approved model and ACP setup, protected-runtime fixtures and a release tag for the upgrade recipe.

| Runtime input | Pin |
| --- | --- |
| Exact Server main and Server/SDK source tested | `c26500d3b4bcd2a3222ca68afee1148f7ca7d9745cf63c8455de03898b92614d` |
| Paired Canvas main | `60c5ef0af784879a6e5b02b146f1292e94c4b71c79d9ffd8b125b698323081bc` |

The isolated, source-built Server used a disposable project store on loopback. Warming the OpenAPI schema let the read-only doctor complete before replay. The model was never called and the run used no provider credentials.

| Recipe | Result |
| --- | --- |
| `F36.usage-empty` | Pass. A project with no conversations returns complete usage, USD 0, zero token counters, and no model or conversation rows. A missing project returns 404. |
| `F36.summaries` | Pass. Two idle projects report activity timestamps and zero working or needs-you counts. |
| `F36.archive-record` | Pass. Archiving twice preserves the first timestamp, the project record and its memory. |
| `F36.usage` | Blocked for this run. Its model-backed coordinator and worker accounting assertions still apply. |

[Recipe results, HTTP responses, and source ownership routing](f36-usage.json)

The map now routes `project_usage.py` edits to F36. Structural map validation, route coverage and pre-commit passed. There is no dependency PR.
