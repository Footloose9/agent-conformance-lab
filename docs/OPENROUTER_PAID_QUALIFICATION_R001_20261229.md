# OpenRouter paid qualification R001 — 2026-12-29

This is a sanitized durable summary of workflow run [52463804726](https://github.com/Footloose9/agent-conformance-lab/actions/runs/52463804726), executed against federation head `127329267ff4176f0661c32e9fe80c8f82d9d639`.

The lane used two repetitions of four synthetic evidence-contract cases, with no repository mutation, no provider fallback, and a hard budget of $1.25 per model. Confirmed total spend was **$0.0004292036**. The OpenRouter credential was read from the existing `OPEN_ROUTER` Actions secret; no secret value is recorded.

| Model | Result | Passed | Attempted | Confirmed spend |
| --- | --- | ---: | ---: | ---: |
| `deepseek/deepseek-v4.1-flash-1214` | Qualified | 8 | 8 | $0.0000529836 |
| `thinkingmachines/inkling-2-small` | Qualified | 8 | 8 | $0.000284460 |
| `openai/gpt-oss-20b` | Partial; not qualified | 6 | 8 | $0.000091760 |
| `openai/gpt-oss-120b` | Rate-limited; no conclusion | 0 | 1 | $0 |

The two qualified models satisfied all four contracts across both repetitions:

- same-name/different-content identity conflict
- missing exact source revision
- unestablished mutation authority
- temporal ancestry mismatch

DeepSeek V4.1 Flash is the cheapest qualified candidate in this run. Inkling 2 Small is retained as the higher-cost comparison. The result is a bounded qualification signal, not a general capability ranking and not authorization for autonomous repository mutation.

The durable record is informational: it does not itself enable inference, select a provider, or authorize repository mutation.
