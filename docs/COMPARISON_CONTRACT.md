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
`comparable` remains false until full result-to-context evidence binding is
independently qualified. The generic executor now captures a narrower content
binding; this does not establish actual execution conditions. No numeric result or public ranking may rely on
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

## Capturing and verifying execution content

The generic `execute_manifest` path captures finite canonical JSON SHA-256
identities of the request and full task (including expected outcome and resource
limits) before adapter execution. It retains fingerprints of the persisted
result, evaluation, and available transient observation after execution. If the
before/after request/task snapshots differ or data cannot be bound, the result is retained but its
binding is absent. This does not alter the adapter lifecycle or scorer.

`append_execution_evidence` verifies the captured content and persists it in the
existing append-only result store's provenance, without copying raw task data or
transient observation into new fields. This is opt-in; old records remain valid
but unbound. The caller must retain the returned record ID independently and
supply the expected manifest/task to `verify_execution_evidence`, which validates
the full store chain and the pinned request/task/result/evaluation binding.

A successful verification means the pinned record and declared execution
content agree. It is **not** independent execution authentication, proof of
actual model weights or runtime configuration, observation replay, a rights
clearance, or comparative qualification. Digests are not anonymization and
must not be published without separate data review. External and live provider
results still require independently qualified measurement and context binding.
The verification verdict explicitly keeps `execution_authenticity_verified`
and `comparable` false.

## Independently replayed synthetic-only comparison

The existing data-driven synthetic adapter now exposes an opt-in replay path.
`append_synthetic_fixture_evidence` runs exactly one task and stores the fixture
declaration digest in the existing provenance fields. Supply the independently
retained record pin, manifest, task and expected fixture declaration to
`verify_synthetic_replay`; it re-executes the task through the existing executor,
checks all five binding digests, and independently checks the declared fixture
outcome, scoreability, and strict JSON equality oracle against the scorer.
A self-consistent but forged binding or an alternative fixture declaration is
not an accepted reproduction. The oracle refuses coercive scorer equivalence
(such as a boolean equaling a number) rather than silently changing historical
scoring behavior.

`compare_synthetic_fixtures` returns a positive verdict only for two distinct
pinned, replayed, scoreable records of the same task and qualified scorer, and
returns the two task metric mappings with scope `synthetic-fixture-only`. Refusals,
timeouts and other non-scoreable states remain recorded but are not scored.
The verdict is confined to deterministic fixture comparisons; no provider,
model quality, execution authenticity of historical records, performance,
price, general comparison, certification, or aggregate ranking is inferred.
The generic comparison gate still requires independently qualified actual
execution context for real workloads.
