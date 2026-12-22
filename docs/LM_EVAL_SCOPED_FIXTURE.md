# Scoped upstream evaluator fixture

The [pinned plugin guide](https://github.com/EleutherAI/lm-evaluation-harness/blob/2b2c5eab4806f2f54d4131289a6eadb01eb50d69/docs/plugins.md) separates model plugins from task configurations. The lab registers an authored deterministic generation backend and supplies an inline task config to the pinned TaskManager with built-in tasks disabled. A custom dataset function constructs four arithmetic cases in memory. No external dataset, tokenizer, model weights or provider service is used.

The two fixtures deliberately differ: correct returns all four answers correctly, while one-error returns one incorrect answer. Independent expected exact-match scores are 1.0 and 0.75. The runner uses the actual upstream evaluator and aggregate writer, validates the resulting JSON and emits artifact hashes and checkout identity. These are synthetic pipeline checks, **not model performance scores**.

The upstream git identity may be a shortened Git describe value rather than a full SHA. The runner verifies the full source checkout separately and requires the emitted field to match Git describe; it does not rewrite the aggregate or pass it to the stricter synthetic format importer. The [aggregate format probe](LM_EVAL_AGGREGATE_PROBE.md) remains separate until the full-revision/raw-artifact interchange is qualified.

The dedicated workflow downloads the exact upstream commit and installs its base dependencies in an ephemeral GitHub runner virtual environment. Transitive dependency versions are not locked; pip freeze is logged. Offline environment settings and a Python socket audit guard apply during the fixture evaluation, not dependency installation. This is not an operating-system sandbox. Nothing is installed on the user's laptop and no external inference is requested. The workflow runs only on relevant PR changes or manual dispatch.

Local dependency-free tests: `python -m unittest discover -s tests -p test_lm_eval_fixture.py -v`.
