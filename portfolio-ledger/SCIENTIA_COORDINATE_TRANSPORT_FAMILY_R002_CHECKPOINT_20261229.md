# Scientia Coordinate and Transport Family R002 Checkpoint

Recorded: 2026-12-29
Scope: Federated Scientia Universalis → Agent Conformance Lab consumption

## Scientia source

- Scientia PR #60 merged.
- Merged Scientia main SHA: `1bbf819dca64651f5692d32577e6287adb335c4e`
- Hosted Validate atlas run: #433, run ID `52469396837`, conclusion: success.
- The_Launchpad full Scientia suite after the change: 222 tests, all passed.

## Newly consumed R002 families

| Family | Ledger | Accepted fixture count | Refused boundary controls |
|---|---|---:|---:|
| Coordinate-Hamiltonian invariance | `scientia.coordinate-hamiltonian.r002` | 1,728 | 4 |
| LP transport certificates | `scientia.transport-optimization-certificates.r002` | 243 | 4 |

The existing diffusion foundation family remains consumed at 156 and 324 accepted fixtures with four refused boundary controls.

## Federation consumer

The consumer `tools/verify_scientia_diffusion_family.py` now validates all three R002 family manifests at the exact pinned Scientia SHA:

- `docs/data/diffusion_family_r002.json`
- `docs/data/coordinate_hamiltonian_family_r002.json`
- `docs/data/transport_optimization_certificates_family_r002.json`

It also validates all five immutable R001 parent ledgers: three diffusion parents, the coordinate-Hamiltonian parent, and the transport-certificate parent. Each parent must retain exactly one accepted in-scope case and four refused outside-premise controls.

The live branch-head manifest is refreshed to Scientia SHA `1bbf819dca64651f5692d32577e6287adb335c4e`. The prior Scientia pin was `38f9a10f7a2e24aa34efec54de6e4398fe44850e`.

## Verification rule

No family is promoted from the pinned Scientia snapshot unless:

1. the public Scientia main ref equals the manifest pin;
2. the family identity and ledger type match;
3. the exact accepted fixture count matches;
4. four boundary controls are explicitly outside-premise and refused; and
5. every declared R001 parent retains its expected connection binding and five-case disposition.

This checkpoint preserves the prior diffusion-family record while documenting the additional coordinate and transport consumers.
