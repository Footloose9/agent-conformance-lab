# Local Provenance Importer

The importer accepts one local JSON object containing a declared result and provenance, then writes it through the append-only result store.

## Accepted input shape

The input must contain:

- `recorded_at`;
- `result.run_id`;
- `result.adapter_id`;
- `result.adapter_revision`;
- `result.status`;
- optional `result.subject` identity mapping, preserved exactly as declared after validation;
- optional named metrics, failures, receipts, and opaque output reference;
- `provenance.source`;
- `provenance.source_revision`;
- `provenance.observed_at`;
- `provenance.classification`.

The classification is free-form. It may identify a public import, reproduction, synthetic result, derived result, or another declared evidence class.

## Catalog-bound public imports

For a public result, callers may use:

```python
from harness.benchmark_source_registry import load_source_catalog
from harness.import_results import import_public_payload

registry = load_source_catalog("benchmarks/source-registry-v1.json")
import_public_payload(payload, store, registry)
```

A catalog-bound public payload must additionally declare:

- `provenance.source_id`;
- `provenance.source_ref`.

The importer requires the exact `source_id` plus `source_revision` to exist in
the local catalog, and requires `source_ref` to be one of that entry's declared
references. It preserves those fields in the durable provenance record.

## Invocation

```text
python -m harness.import_results --input result.json --store results.jsonl
```

The command remains the general declared-import path. It does not implicitly
load a catalog or contact any source. Catalog-bound imports use the explicit
API above until a separate CLI configuration contract is qualified.

## Deliberate limits

The importer:

- reads local files only;
- does not retrieve source URLs or source references;
- does not verify external claims;
- does not invoke an adapter;
- does not infer missing revision, date, classification, source identity, or source reference;
- preserves declared subject identity, source identity, and non-success statuses;
- rejects unsupported statuses and credential-like fields;
- does not make imported results comparable or calculate scores.

Source verification, license review, benchmark comparison, and scorecard
generation remain separate review stages.
