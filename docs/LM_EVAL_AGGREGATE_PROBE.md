# lm-evaluation-harness aggregate format probe

Reviewed against [the pinned result schema](https://github.com/EleutherAI/lm-evaluation-harness/blob/2b2c5eab4806f2f54d4131289a6eadb01eb50d69/lm_eval/result_schema.py), [evaluator](https://github.com/EleutherAI/lm-evaluation-harness/blob/2b2c5eab4806f2f54d4131289a6eadb01eb50d69/lm_eval/evaluator.py), and [aggregate writer](https://github.com/EleutherAI/lm-evaluation-harness/blob/2b2c5eab4806f2f54d4131289a6eadb01eb50d69/lm_eval/loggers/evaluation_tracker.py).

`harness.lm_eval_aggregate.import_synthetic_aggregate` imports one caller-selected, independently fabricated task into the existing registered-source result pipeline. It keeps metric/filter pairs and numeric standard errors distinct, records unavailable standard errors without substituting zero, retains declared task version, model revision, backend, few-shot and sample counts, binds the raw input bytes by SHA-256, and persists explicit synthetic benchmark and scorer identifiers with their revisions in the result receipts. These identifiers bind the fixture conversion contract; they do not establish external benchmark authenticity, evaluator execution, or score comparability. It does not retain raw configuration, sample contents or prompts.

This is a narrow format probe, not an lm-eval adapter or a claim of full schema support. Only fixture-prefixed task/model identities, the pinned revision, complete nonempty sample counts and scalar metrics are admitted. Missing or ambiguous task identity, credential-like fields anywhere in the aggregate, group aggregates, per-sample traces, incomplete/limited runs, nonscalar metrics and other upstream versions are rejected by this revision. Fixture prefixes are an input convention, not proof that the values are synthetic. A successful import is not a successful model run, and distinct imported records are not automatically comparable.

Run the fictional fixture tests with:

```sh
python -m unittest discover -s tests -p test_lm_eval_aggregate.py -v
```

No upstream software, data, or result content is included. Real upstream import remains unqualified until task/data and artifact rights, actual format compatibility, identity and execution context have been reviewed. Root repository license metadata alone is insufficient. No network calls or provider dependencies are required by this probe.
