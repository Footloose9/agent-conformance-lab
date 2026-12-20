# Adapter Qualification Manifests

A qualification manifest is a public declaration of the exact adapter boundary
that was tested. It is evidence metadata, not an approval, model benchmark, or
production-safety claim.

## Required declarations

Each manifest identifies:

- qualification ID and revision;
- adapter ID, revision, and open transport family;
- capabilities;
- execution policy;
- provenance;
- explicit limitations;
- qualification suite identity, mode, and network-access flag.

Credential-like fields are rejected recursively. Unknown extension fields remain
allowed so future runtimes and modalities can be described without changing the
core validator.

## Descriptor matching

The manifest can be checked against the adapter's live, non-executing
discover() descriptor. Identity, capabilities, execution policy, and
provenance must match exactly. This prevents a report from silently describing a
different adapter revision than the one that produced it.

## Current local-process declaration

adapters/local-process-v1/qualification.json records the qualification boundary
for the generic local-process adapter. Its evidence is limited to offline
synthetic process fixtures. It does not establish:

- model capability;
- provider correctness;
- process-tree containment;
- operating-system resource isolation;
- network behavior;
- credential safety beyond the declared checks;
- reproducibility on another machine.

Concrete remote, local-model, device, batch, or imported-result adapters must
publish separate manifests. No adapter is admitted merely because it shares a
transport family.
