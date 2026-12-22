# ACPX fork upgrade: scoped runtime qualification

The candidate is the exact fork merge commit
`52ecc50e7541ca1a016fdcce30ff6139673fba6d`, tree
`0035653ef90918f6c8b53116233c6a9b41703636`. The fork's main branch
is not a test execution target.

The lab workflow fetches the public candidate without persistent checkout
credentials; pins Node 24.24.0 and pnpm 11.29.1; installs the frozen lockfile
with lifecycle scripts disabled; and runs build, test compilation, typecheck
and four maintained named test suites. It verifies installed ACP SDK 2.15.0
and fs-safe 0.29.0. Tests must report positive counts, all passing and zero
failures, skips, cancellations or TODOs. Source changes fail qualification.

After dependency acquisition, build and test execute in a new Linux network
namespace with loopback only, no default routes, a non-root UID and no inherited
environment beyond explicit path, temporary home and CI settings. The runtime
model-control suite uses an in-repository mock peer via process I/O. This is a
bounded hosted runner check, not a general hostile-code sandbox or proof of
all runtime paths. The dependency acquisition step requires public network
access and executes the pinned package manager. No provider secrets are
referenced, no native laptop dependencies are installed, and the workflow
never dispatches the fork's release, nightly, Pages or external runner jobs.

The evidence artifact is time-limited; the PR records the resulting pinned
identity and suite outcomes. Passing this scope does not imply full upstream
CI, live adapter qualification, deployment or authorization to promote main.


## Upstream reconciliation and portfolio ownership

The candidate's model-control source is inherited from upstream commit
`a8f638a10014787c058e63376a65829e53e6d12e`, which is an ancestor of the
candidate parent `489a204f60bfb509df12079ab951cb141cca84a9`. That upstream
commit contains the padded CLI model-selector normalization and regression
coverage for both idle and active queue owners whose stored model catalog is
absent. The candidate's corresponding source blobs match the upstream source
at the observed revision.

The Lab therefore classifies the historical R029 patch intent as
`UPSTREAM_RESOLVED_AND_PRESENT` and does not replay it. R030 remains a
preserved historical transport alternative; no separate current-head failure
has been demonstrated. If a new regression is reproduced, create a minimal
candidate-specific test and compare it against the current upstream before
proposing a patch.

The portfolio-level derived crosswalk and responsibility map is maintained in
[Hyperfabric Evolution PR #158](https://github.com/Footloose9/hyperfabric-evolution/pull/158).
This document remains the Lab's authoritative qualification record; the
Hyperfabric crosswalk is coordination metadata and does not replace this
bounded test evidence.
