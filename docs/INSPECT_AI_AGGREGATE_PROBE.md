# Inspect AI JSON aggregate format probe

Reviewed source: [Inspect AI log models](https://github.com/UKGovernmentBEIS/inspect_ai/blob/4c57ffad654a341886b8277ee85c81548bafb2cc/src/inspect_ai/log/_log.py)
at registered revision `4c57ffad654a341886b8277ee85c81548bafb2cc`.
The pinned log models distinguish log version/status, evaluation identity,
planned/completed/logged sample counts, named scores, reducers, scored counts,
and named/grouped scalar metrics. A historical version-2 [test log](https://github.com/UKGovernmentBEIS/inspect_ai/blob/4c57ffad654a341886b8277ee85c81548bafb2cc/tests/analysis/test_logs/2025-05-12T20-28-13-04-00_no-samples.json)
has cancelled status despite equal planned/completed counts; counts alone
cannot establish successful execution.

The dependency-free `harness.inspect_ai_aggregate.import_synthetic_aggregate`
accepts only locally authored synthetic version-2 JSON logs of a narrow shape.
Select a unique score name explicitly; other scores and headline declarations
are excluded. Successful, non-invalidated, nonempty logs with equal planned and
completed counts are required. Known logged, accepted, scored and unscored
counts must agree with complete scoring; missing optional counts remain null.
Limited, early-stopped, edited-config, cancelled, errored, legacy or ambiguous
logs are rejected. Metric keys, names, group labels and numeric values are
preserved without inventing direction or meaning.

The source pin identifies reviewed wire format, not fixture execution.
No Inspect AI code is imported or executed. Its upstream resolver's optional
trusted-log mode can import a task file; this probe never resolves code,
dependencies, scorers, task files, models or reducers. Caller-declared fixture
revision and backend are not authenticated. Samples, prompts, parameter values,
model roles/configuration and raw scorer metadata are not retained. A raw-byte
SHA-256 is recorded. Completed status means format import completed; neither
comparison nor publication is qualified.

Tests use authored fixtures only. No third-party test data is copied, no
provider call, inference, installation or paid job is required. Real-log
admission and runtime execution are a separate review.
