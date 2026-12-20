# Synthetic adapter dogfood

`tools/run_synthetic_adapter.py` is a dependency-free offline fixture that
exercises the adapter, run-result, and normalized-trace contracts together.

It emits:

- `normalized-result.json` with a content digest;
- `run-result.json` with a typed success outcome, cohort, evaluator, artifact, and replay metadata;
- `trace-event.json` with ordered lifecycle and scorer events.

The fixture is intentionally not a model benchmark. It establishes only that the
contracts can be generated, linked by digest, and validated end to end without
network access, credentials, provider calls, or live side effects.

```bash
output_dir="$(mktemp -d)"
python3 tools/run_synthetic_adapter.py --output-dir "$output_dir"
python3 tools/validate_run_result.py "$output_dir/run-result.json"
python3 tools/validate_trace_event.py "$output_dir/trace-event.json"
```
