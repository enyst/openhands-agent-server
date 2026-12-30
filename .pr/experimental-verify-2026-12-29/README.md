# Experimental Verify nightly · 2026-12-29

The previous F40 recipes assumed Decision cards was always at array index 1. Both failed on the pinned main. The replacement selects the unique `ask_user` entry by key and retains the label and off-state checks. The model-dependent bullets declare their prerequisite so a clean runner can still execute the flag and runtime recipes.

| Runtime input | Pin |
| --- | --- |
| Canvas main | `c0a92bf42de3604cf0454a7951b53faff5d29c35842c7d07407b34a78a1f36b8` |
| Server and SDK main and tested source | `cca8bf29627a6dc963632fb784fc8ce1de2826031e0b0795bccaf547b07305fe` |

The retest started a fresh local source-built Server and SDK 1.67.0 with disposable state and no provider credentials. On the first attempt the initial OpenAPI request exceeded the doctor's deadline. For the retest, `control-agent-server api GET /openapi.json` finished schema generation before `doctor`, which then passed. The driver ran `map run --file F40 --record --keep-going` on that fresh run.

| Recipe | Result |
| --- | --- |
| `F40.flag-gates` | Pass. One entry, labelled Decision cards, is off initially. A conversation has no ask tool and its answer route returns 409. Turning the stored setting on supplies exactly the ask tool. |
| `F40.runtime-env` | Pass. The environment override supplies the ask tool while the stored setting stays off. A stale answer returns 400. Removing the override restores the disabled behavior and returns 409. |
| Model-backed question and answer recipes | Eight blocked. The approved DeepSeek fixture was unavailable. |

[Recipe results](f40-results.json)

The pinned main's map and route coverage and the edited map's structural validation passed. The Server and SDK December 8 baselines stay in place. The broader pass still needs approved providers and ACP fixtures, an upgrade release tag, isolated runtime support, and full recipe coverage. There is no dependency PR.
