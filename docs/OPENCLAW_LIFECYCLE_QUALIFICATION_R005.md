# OpenClaw lifecycle qualification R005

Observed 2026-12-25. Exact upstream revision: `d8d473ee7269e9c9cafd59acbf57d40e8e01ef57`.

- [Hosted run 51767875182](https://github.com/Footloose9/agent-conformance-lab/actions/runs/51767875182), job 160038021803: success.
- Baseline: 6 passed.
- Deliberate expiry acquisition suppression: 5 passed, 1 failed; expected mock call count 4, observed 3.
- Restored source: 6 passed.
- [Evidence artifact 17841888012](https://github.com/Footloose9/agent-conformance-lab/actions/runs/51767875182/artifacts/17841888012): uploaded, 6969 bytes; artifact retention is finite.
- Workflow revision: `4573e946aad8ab83411fdada82ddcd7deba1472d`.

This is a revision-bound behavioral qualification, not a general OpenClaw conformance claim. The negative control failed for the intended assertion in this run. Future runs must distinguish that assertion from infrastructure failures. No deployment or signing occurred. Full artifact bytes have not been independently archived in Git.
