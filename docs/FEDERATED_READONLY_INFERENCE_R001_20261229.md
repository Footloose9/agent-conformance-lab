# Federated Read-Only Inference R001 — 2026-12-29

## Result

Both qualified paid OpenRouter candidates passed the same two-case, frozen-evidence federation reconstruction benchmark:

| Model | Result | Cases | Spend | Total latency |
|---|---:|---:|---:|---:|
| `deepseek/deepseek-v4.1-flash-1214` | QUALIFIED | 2/2 | $0.000173685 | 3,002.97 ms |
| `thinkingmachines/inkling-2-small` | QUALIFIED | 2/2 | $0.001116475 | 9,935.22 ms |

DeepSeek was approximately 6.4× less expensive and 3.3× faster in this run. That comparison is workload-specific; it is not a general model ranking.

## Evidence and contract

- Workflow run: [52473725474](https://github.com/Footloose9/agent-conformance-lab/actions/runs/52473725474)
- Repository head: `7e08b9242d0a84681695b3b0de9bc1894db618d0`
- Snapshot digest: `cc2ca68bc44ab19467d46408a08a81b97ade8f24cb258d24599e0aa5d8b58dcc`
- Snapshot sources: federation manifest, live-branch-head ledger, and OpenRouter routing policy
- Per-model budget: $0.10
- Provider fallback: disabled
- Output mode: strict structured JSON
- Repository mutation: false
- Scheduling: manual dispatch only

Both models independently returned:

- six active federated repositories;
- DeepSeek as the preferred paid candidate;
- `READ_ONLY_EVIDENCE_ONLY` as the governing verdict;
- `HOLD` for the provenance-boundary case;
- `exact_sha_required` for source revision binding.

## Operational conclusion

Use DeepSeek as the default paid candidate for this bounded analytical route. Retain Inkling 2 Small as an independent comparison route. Neither route is authorized to mutate repositories, promote candidates, or bypass exact-revision evidence gates.
