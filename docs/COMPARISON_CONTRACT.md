# Comparison Compatibility Contract

The observatory must not treat every numeric result as directly comparable.
This contract records whether two observations share the conditions required for
direct comparison. It does not calculate scores, averages, ranks, winners, or a
universal metric.

## Required alignment

A comparison decision checks equality of:

- benchmark and benchmark revision;
- task and task revision;
- input/output modality label;
- scorer and scorer revision;
- prompt settings;
- generation settings;
- tool policy;
- adapter behavior and normalization revision;
- execution environment;
- aggregation policy.

Each result must declare a nonempty `subject_id` and `source_revision`, using the
existing wire-result identity fields. Older runtime model records may use the
`model_id` and `model_revision` pair until migration. The subject can be any
class, not only a model. Arbitrary nonempty metadata is not an identity.

Each policy/environment mapping must be explicitly declared. An empty mapping
or `applicability: unknown` does not establish alignment. A declaration of
`applicability: not_applicable` must include a nonempty reason; equality of such
declarations does not prove they are true.

## Decision semantics

`declared_context_aligned` reports equality of structurally valid declared
contexts. It is not independent evidence that those contexts governed execution.
`comparable` remains false until a separate result-to-context evidence binding
is implemented and qualified. No numeric result or public ranking may rely on
declared alignment alone. Qualification must bind the exact task, configuration,
scorer, subject and metric semantics to the actual result and provenance.

Even an aligned declaration does not mean:

- the subjects are equivalent;
- either run is successful;
- the outputs are safe or truthful;
- the benchmark is representative;
- a ranking or aggregate is valid.

Non-success states such as refusal or timeout remain preserved. The compatibility
gate does not rewrite them into zero scores or completed runs.

## Adapter neutrality

Adapters may differ in transport and implementation. They may be compared only
when their declared behavior and normalization context match. Vendor names,
protocol names, and runtime names are extension data; the comparison contract
does not maintain a closed allowlist.
