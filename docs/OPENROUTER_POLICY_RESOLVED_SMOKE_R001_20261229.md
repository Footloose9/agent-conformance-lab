# OpenRouter policy-resolved smoke R001 — 2026-12-29

This record preserves workflow run [52470333977](https://github.com/Footloose9/agent-conformance-lab/actions/runs/52470333977). The workflow resolved its model from `registry/openrouter-routing-policy-v1.json`; it did not carry a separate hardcoded model selection.

| Field | Observed value |
| --- | --- |
| Resolved provider | `openrouter` |
| Resolved model | `deepseek/deepseek-v4.1-flash-1214` |
| Route purpose | `manual_paid_inference` |
| Fallbacks | disabled |
| Structured outputs | required |
| Cases | 4 |
| Passed | 4 |
| Confirmed spend | $0.0000179622 |
| Repository mutation | none |

The four synthetic contracts all passed: identity conflict, provenance gap, authority boundary, and temporal ancestry. This proves the registered route is consumed deterministically by a manual workflow. It does not enable automatic scheduling or grant repository-mutation authority.
