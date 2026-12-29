# Bounded local ChatGPT/Codex worker

`run_chatgpt_codex_local_worker.py` is the Launchpad-side bridge for the
already-qualified `run_chatgpt_codex_structural_r001.py` adapter. It is not a
GitHub Actions runner and it is not an API-key loader.

The worker accepts only `agent-conformance-lab.local-inference-job.v1` jobs
that explicitly authorize the local route, pin the Scientia Universalis commit
and challenge digest, and select `gpt-5.6-luna` at high reasoning effort. It
never reads `OPENAI_API_KEY`, writes to GitHub, publishes raw prompts or model
output, or promotes a result. The existing deterministic evaluator remains the
acceptance authority.

## Launchpad invocation

Run from the checked-out repository, after placing an explicitly approved job
JSON in a private local queue:

```text
python tools/run_chatgpt_codex_local_worker.py --queue path/to/queue --state path/to/state --output path/to/output --repo-root . --watch
```

`--watch` is an ordinary bounded polling loop, not a scheduler. Omit it for a
single pass. A completed job produces only a sanitized receipt. Replaying the
same job returns that receipt without invoking inference again. An interrupted
job remains replayable and is retried on the next pass; it cannot produce a
completed receipt until the result passes the source, model, and challenge
identity checks.

This repository change makes the worker available and testable. It does not
claim that a process is currently running on The_Launchpad; that requires a
separate local launch and observation of a receipt.
