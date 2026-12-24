# Synthetic result import R001

Status: repository-owned synthetic fixture only.

This fixture exercises the public-result importer with a complete local payload and an exact registry identity. The subject and metric are fabricated test values. They are not a model evaluation, benchmark result, ranking input, or current capability claim.

## Boundary

- No third-party result row or benchmark dataset is redistributed.
- No external URL is retrieved.
- No provider, model, credential, network, or local inference is used.
- The importer must preserve the declared subject, provenance, and non-success semantics without inventing comparability.

## Validation

```sh
python -m unittest discover -s tests -p 'test_synthetic_public_result_fixture.py' -v
```
