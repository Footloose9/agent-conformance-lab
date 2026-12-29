# Scientia R002 Cross-Family Audit Checkpoint

Recorded: 2026-12-29
Scope: Federated Scientia Universalis → Agent Conformance Lab

## Audited source

- Scientia main pin: `1bbf819dca64651f5692d32577e6287adb335c4e`
- Three R002 family ledgers:
  - `scientia.diffusion-foundation.r002`
  - `scientia.coordinate-hamiltonian.r002`
  - `scientia.transport-optimization-certificates.r002`
- Five immutable R001 parent ledgers.
- Twelve boundary controls, all uniquely identified.

## Cross-family adversarial rules

The audit `tools/audit_scientia_r002_cross_family.py` fails closed when:

1. a family identity is missing, duplicated, or differs from the registered expectation;
2. a composite or singular family has an invalid source-to-parent binding;
3. accepted-family shape or exact fixture counts change;
4. accepted-family IDs or boundary-control IDs are duplicated;
5. any refusal control is not explicitly `outside_premises` and `refused`;
6. a parent ledger is not exactly five cases with one accepted in-scope case and four refused outside-premise cases; or
7. a repeated read of a family or parent ledger produces a different canonical SHA-256 replay digest.

## Verified result

- Consumer tests: 4 passed.
- Cross-family audit tests: 5 passed.
- Combined The_Launchpad run: 9 passed.
- Existing family verifier: valid, zero errors.
- Cross-family audit: valid, zero errors.
- Stable replay digests: true.
- Unique family identities: true.
- Unique source connections: true.
- Unique boundary-control IDs: true.
- Parent-ledger count: 5.

Canonical family digests:

| Family manifest | SHA-256 |
|---|---|
| `docs/data/diffusion_family_r002.json` | `c2eadb155a68cb9da193c7dc37d626838624601aa57ef7b7e2998609ef39ff55` |
| `docs/data/coordinate_hamiltonian_family_r002.json` | `76612b58a30879a36ac96329db17b2aa29c016a4fe6ded36e2179b56d8272b6a` |
| `docs/data/transport_optimization_certificates_family_r002.json` | `a96cfa06d13681204ef5819351eaab3d8425c6eed46f3781cc896206d82614af` |

This audit supplements, rather than replaces, the existing exact pin and family-consumption verifier.
