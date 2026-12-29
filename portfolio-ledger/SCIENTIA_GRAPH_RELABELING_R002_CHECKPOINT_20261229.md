# Scientia Graph-Relabeling R002 Checkpoint

Date: 2026-12-29

## Scientia source

- Pull request: [Scientia Universalis #62](https://github.com/Footloose9/scientia-universalis/pull/62)
- Merged commit: `e60978dd73854ed17449b3683f367d3069efe4e4`
- Branch head tested before merge: `37023248f4aa74bb5e9d22b848d67d36dc4157b8`
- Hosted Validate atlas run: #445, run ID `52475559943`
- Hosted job: `validate`, conclusion `success`
- The_Launchpad focused tests: 6 passed
- The_Launchpad full Scientia suite: 233 passed

## Ledger evidence

- Family ID: `scientia.graph-relabeling.r002`
- Accepted fixtures: 8,424
- Factorization: 26 nonempty weighted three-vertex graphs × 27 bounded states × 6 vertex bijections × 2 admissible steps
- Refused boundary controls: 4
- Parent ledger: `docs/data/graph_relabeling_falsifiers.json`
- Parent connection: `graph-relabeling`

## Federation integration

- Consumed by the federation verifier and adversarial cross-family audit.
- Federation now tracks 5 R002 families, 7 linked R001 parent ledgers, and 20 globally unique refusal controls.
- The federation manifest pins Scientia main exactly to `e60978dd73854ed17449b3683f367d3069efe4e4`.
- The workflow remains the existing `Scientia diffusion family R002 consumer` gate, now covering graph-relabeling as well.
