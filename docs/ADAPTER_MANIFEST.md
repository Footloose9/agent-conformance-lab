# Neutral adapter manifest

The adapter manifest is the extension boundary for the federated suite. It lets a
benchmark, protocol, runner, scorer, telemetry source, model, agent, or tool be
described without making that subject part of the neutral core.

The contract is intentionally provider- and protocol-neutral. Named protocols,
providers, transports, and model families may appear in an adapter's declared
metadata, but they are not required by the schema and do not acquire canonical
status merely by being listed.

## Required evidence boundary

Every manifest records:

- adapter identity, version, kind, and lifecycle status;
- the exact subject source and revision when the adapter is experimental or qualified;
- public source references;
- input modalities and output artifacts;
- execution mode, network policy, credential policy, and declared side effects;
- evidence status, test commands, and limitations;
- license state, public artifacts, and excluded material.

A `qualified` adapter means only that the declared adapter contract and evidence
have passed the repository's stated checks. It does not mean that the subject is
universally capable, safe, interoperable, or suitable for production.

## Execution policy

- `offline` requires disabled network access and no credentials.
- `sandboxed` may use only the declared network policy and cannot declare
  unrestricted network access.
- `manual-opt-in` and `live-declared` make the boundary explicit; they do not
  grant permission by themselves.

The manifest is descriptive. A runner must enforce the policy independently and
must preserve failures, refusals, timeouts, cancellations, and infrastructure
errors as typed outcomes.

## Validation

Validate the example locally:

```bash
python3 tools/validate_adapter_manifest.py examples/adapter-manifest.v1.example.json
python3 -m unittest discover -s tests -p 'test_adapter_manifest_validator.py' -v
```

The validator performs offline semantic checks and secret-marker checks. It is
not a substitute for license review, sandbox enforcement, source verification,
or Public Integrity review.
