# Scientia graph profile and inference R002 checkpoint

- Scientia PR #67 merged at `4952ff1cdcc27e820c13581e5893723da865f2f2`.
- Tested Scientia PR head: `821e20df8a020e4ecec970c01bc47d646a2078fa`.
- Hosted Validate atlas PR-context run #476 (`52490162973`) completed successfully.
- Scientia verification: focused graph tests 8 passed; full suite 259 tests passed.
- Graph R002 records 91 accepted fixtures: 64 four-node graph relabeling/profile checks and 27 three-node partial-observation completion checks.
- Four boundary controls remain refused: profile collision, partial ambiguity, contradictory observation, and completion-bound overflow.
- The original graph R001 ledger uses a finite-computation schema with `ledger_id`, `evidence_class`, and `review_status`; federation validates that schema directly without inventing promotion fields.
- Federation integration advances the estate to 10 R002 families, 12 parent ledgers, and 40 unique refusal controls.
- The federation live-branch manifest preserves the current main-line changes and pins Scientia exactly to `4952ff1cdcc27e820c13581e5893723da865f2f2`.
- This checkpoint is provisional until the replacement federation PR gates and post-merge verification complete.
