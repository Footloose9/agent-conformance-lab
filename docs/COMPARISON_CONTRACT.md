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

Each result must also carry a nonempty open subject identity mapping. The
subject may identify a model, runtime, device, simulator, human-review process,
or another future subject class. A missing subject makes the result
non-comparable rather than silently substituting an adapter or provider name.

## Decision semantics

A comparable decision means only that the declared contexts are aligned for
direct comparison. It does not mean:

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
