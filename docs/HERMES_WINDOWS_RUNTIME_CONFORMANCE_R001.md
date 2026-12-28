# Hermes Windows runtime conformance R001

This offline fixture defines the evidence boundary for the Windows SQLite worker-handoff failure described in Hermes issue #178060 and mitigation PR #178076.

The contract requires:

- connection leases and cursor ownership to be explicit;
- no prepared statement or cursor to cross a worker handoff after its lease ends;
- the runtime configuration and affected-environment metadata to be recorded;
- a native crash or abrupt interruption to produce a durable unknown/interrupted execution state;
- recovery to hold unknown execution rather than replaying an admission;
- database integrity checks to be recorded as supporting evidence, not as proof that the affected Windows crash is resolved.

The fixture is not a Windows crash reproduction and makes no claim of resolution. It is a provider-neutral recovery and evidence contract that can be populated by a real Windows run.
