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

## Invocation

```text
python -m harness.import_results --input result.json --store results.jsonl
```

The importer returns the content-derived record identifier on success.

## Deliberate limits

The importer:

- reads local files only;
- does not retrieve the source URL;
- does not verify the external claim;
- does not invoke an adapter;
- does not infer missing revision, date, or classification;
- preserves declared subject identity and non-success statuses;
- rejects unsupported statuses and credential-like fields.

Source verification and benchmark comparison remain separate review stages.
