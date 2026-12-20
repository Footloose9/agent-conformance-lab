# Public/private publication boundary

This repository is a public research and conformance surface. It must not
disclose the private architecture, private control-plane composition, private
operational data, or potentially novel implementation details of any external
system that consumes these contracts.

## Default rule

Potentially novel, uniquely composed, private, or uncertain material remains
private until explicitly cleared. Public visibility is not permission to
redistribute code, data, prompts, traces, or configuration.

## Publication classes

| Class | Meaning | Default destination |
| --- | --- | --- |
| `PUBLIC_SAFE` | Generic method, schema, validator, synthetic fixture, or independently authored documentation | Public repository |
| `PUBLIC_AFTER_REVIEW` | Useful public material with nontrivial provenance, license, security, or IP questions | Public only after explicit review |
| `PRIVATE_NOVEL_HOLD` | Potentially novel mechanism, composition, control-plane logic, or private operational knowledge | Private repository or encrypted quarantine |
| `UNKNOWN_PRIVATE_HOLD` | Classification is uncertain or evidence is incomplete | Private until resolved |

## Public-safe material

Appropriate public material includes:

- neutral schemas and validators;
- synthetic fixtures that do not reproduce private behavior or data;
- public-source catalogs with exact revisions and license status;
- thin adapters to openly documented systems;
- sanitized conformance reports;
- reproducible tests and failure classifications;
- generic contribution, security, provenance, and release guidance.

## Private material

Keep the following private by default:

- private prompts, system instructions, raw traces, and user data;
- local paths, credentials, tokens, private endpoints, and deployment details;
- worker identities, routing policies, private memory/index structures, and orchestration graphs;
- authority, reconciliation, proof, self-healing, and control-plane mechanisms;
- failure fingerprints derived from private operation;
- implementation details whose novelty or strategic value has not been reviewed;
- derived artifacts that could allow reconstruction of a private system from public evidence.

## Pre-publication checklist

Before publishing a commit, issue, pull request, release, workflow artifact, or
generated report, verify:

1. The material contains no private paths, identifiers, credentials, prompts, raw traces, or user data.
2. It does not disclose a potentially novel mechanism or private system composition.
3. All source code, data, examples, and dependencies have known provenance and permitted reuse terms.
4. Claims are limited to the exact evidence, revision, evaluator, cohort, and environment recorded.
5. Private behavior is represented, if needed, only by a synthetic or sanitized fixture.
6. Public Integrity and repository checks have been run where applicable.
7. Any `PUBLIC_AFTER_REVIEW` item has an explicit human publication decision.

## Evidence boundary

Passing CI, a Public Integrity observation, a public repository, or a successful
benchmark run does not establish permission to publish, legal clearance,
novelty status, authority, correctness, or security certification.

## Contributor handling

External contributions that improve generic schemas, validators, adapters,
documentation, synthetic tests, reproducibility, or public-source research may
be reviewed normally. Contributions containing private architecture, raw traces,
unverified third-party material, or unusually specific control-plane details must
be placed on an IP/provenance hold until cleared.

This policy is intentionally conservative. When in doubt, preserve the material
privately and publish only the neutral contract or a synthetic analogue.
