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
