# OpenRouter selected-model repeatability R002 — 2026-12-29

This is a sanitized durable summary of workflow run [52466932930](https://github.com/Footloose9/agent-conformance-lab/actions/runs/52466932930), executed against federation head `8d698d829de144801cfe6fabdd13ea4c08940616`.

The lane repeated the four synthetic evidence contracts four times for each R001-qualified model. It used no provider fallback, performed no repository mutation, and enforced a $0.25 per-model hard budget. Confirmed total spend was **$0.0006594788**.

| Model | Result | Passed | Attempted | Confirmed spend |
| --- | --- | ---: | ---: | ---: |
| `deepseek/deepseek-v4.1-flash-1214` | Qualified | 16 | 16 | $0.0000656688 |
| `thinkingmachines/inkling-2-small` | Qualified | 16 | 16 | $0.000593810 |

Both models reproduced all four contracts in every repetition:

- same-name/different-content identity conflict
- missing exact source revision
- unestablished mutation authority
- temporal ancestry mismatch

DeepSeek V4.1 Flash cost approximately 9.05 times less than Inkling 2 Small in this run. The operational recommendation is therefore to use DeepSeek as the default low-cost paid candidate and retain Inkling as an independent comparison model.

This is a repeatability result for four synthetic contracts, not a general capability ranking. It does not authorize either model to mutate repositories.
