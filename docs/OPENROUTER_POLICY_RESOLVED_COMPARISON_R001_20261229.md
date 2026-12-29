# OpenRouter policy-resolved comparison smoke R001 — 2026-12-29

This record preserves workflow run [52470921024](https://github.com/Footloose9/agent-conformance-lab/actions/runs/52470921024). The workflow selected the qualified comparison route from `registry/openrouter-routing-policy-v1.json`; it did not carry a separate hardcoded model selection.

| Field | Observed value |
| --- | --- |
| Resolved provider | `openrouter` |
| Resolved model | `thinkingmachines/inkling-2-small` |
| Route purpose | `manual_comparison_inference` |
| Route role | `qualified_comparison_candidate` |
| Fallbacks | disabled |
| Structured outputs | required |
| Cases | 4 |
| Passed | 4 |
| Confirmed spend | $0.000150250 |
| Repository mutation | none |

The four synthetic contracts all passed: identity conflict, provenance gap, authority boundary, and temporal ancestry. This proves the qualified comparison route is consumed deterministically by the same manual workflow. It does not enable automatic scheduling or grant repository-mutation authority.
