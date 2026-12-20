# Publication Status

Status: implemented core with explicit unqualified areas; this is a working declaration, not a certification.

## Repository identity

- Repository: Footloose9/agent-conformance-lab
- Reviewed commit: 6250e78aaed3f1d7f1a248d2f2cdbf044cb0e191
- Suite role: neutral conformance and evidence core
- Lineage: original
- Canonicality: canonical for this public lab only

## Scope

The lab defines neutral contracts for adapters, benchmark sources, runs, results, provenance, public imports, and cohort-specific comparisons. It does not certify models, providers, protocols, agents, repositories, legal claims, or private systems.

## Evidence and validation

- Profile validator: python3 tools/validate_repository_profile.py --repository Footloose9/agent-conformance-lab
- Validator tests: python3 -m unittest discover -s tests -p 'test_repository_profile_validator.py' -v
- Evidence classes: observed, reproduced, derived, proposed, unknown

## Public/private boundary

Public artifacts may include schemas, synthetic fixtures, sanitized manifests, scoped reports, and documented adapters.

The repository must not publish credentials, private prompts, private conversations, wallet material, unrestricted endpoints, or private raw traces.

## Side effects

Declared policy: offline by default. Any network, credential, device, filesystem, or external-state effect must be declared by the relevant adapter or workflow and must not be inferred from the neutral core.

## Licensing and attribution

License qualification remains a separate repository-governance task. External benchmark and protocol sources require independent license, attribution, and data-term review.

## Limitations

- This profile does not certify correctness, security, interoperability, or authority.
- External benchmark and protocol integrations remain separately qualified.
- A passing validator establishes declaration integrity and publication hygiene only.
