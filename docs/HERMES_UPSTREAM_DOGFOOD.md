# Hermes upstream dogfood

Hermes upstream contribution work is executed by the
.github/workflows/hermes-upstream-dogfood.yml workflow.

Each manifest under portfolio-ledger/upstream-dogfood/ binds one public Hermes
pull-request head to:

- the canonical upstream repository under review;
- the exact source repository containing the pull-request head (canonical or an
  explicitly allowlisted contributor fork);
- the exact 40-character revision;
- the upstream pull request number and contribution claim;
- an allowlisted source suite;
- the local Agent Conformance Lab revision running the dogfood;
- the required source and destination checks.

The currently qualified executable contributions are:

| Manifest | Contribution | Focused source suite | Boundary |
| --- | --- | --- | --- |
| hermes-agent-165059.json | hermes-agent PR #165059 | local-runtime | Hermes agent local-runtime tests |
| hermes-agent-self-evolution-581.json | self-evolution PR #581 | verification-evidence | Failed-reply and follow-up-anchor provenance |
| hermes-agent-self-evolution-590.json | self-evolution PR #590 | targets-search | Sequential stale-GEPA-checkpoint rejection |

The runner fetches the exact source revision into a disposable checkout, verifies
the fetched commit, runs the allowlisted source tests, runs the local upstream
contribution contract tests, and emits a content-addressed JSON receipt plus
logs. It never writes to the upstream repository and never treats a successful
dogfood run as merge authority.

A failed run preserves its receipt artifact and blocks the workflow. Updating a
manifest or the runner automatically starts the dogfood workflow on a pull
request; maintainers may also run an exact manifest manually. This makes
external contribution qualification reproducible inside the owned repository
rather than relying on an undocumented manual test or a static claim.

Design-only comments and unqualified upstream revisions are not manifests.
Concurrency safety, promotion authority, and upstream acceptance remain separate
claims unless they receive their own executable checks and evidence.
