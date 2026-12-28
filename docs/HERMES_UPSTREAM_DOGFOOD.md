# Hermes upstream dogfood

Hermes upstream contribution work is executed by the
.github/workflows/hermes-upstream-dogfood.yml workflow.

Each manifest under portfolio-ledger/upstream-dogfood/ binds one public Hermes
pull-request head to:

- the exact upstream repository and 40-character revision;
- the upstream pull request number and contribution claim;
- an allowlisted source suite;
- the local Agent Conformance Lab revision running the dogfood;
- the required source and destination checks.

The runner fetches the exact upstream revision into a disposable checkout, verifies
the fetched commit, runs the allowlisted Hermes tests, runs the local upstream
contribution contract tests, and emits a content-addressed JSON receipt plus logs.
It never writes to the upstream repository and never treats a successful dogfood
run as merge authority.

A failed run preserves its receipt artifact and blocks the workflow. Updating a
manifest or the runner automatically starts the dogfood workflow on a pull
request; maintainers may also run an exact manifest manually. This makes
external contribution qualification reproducible inside the owned repository
rather than relying on an undocumented manual test or a static claim.
