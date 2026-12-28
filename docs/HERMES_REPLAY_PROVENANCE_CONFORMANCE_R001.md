# Hermes replay, provenance, and artifact-delivery conformance R001

This fixture is a provider-neutral contract between Agent Conformance Lab, Hermes Agent, and the Hermes Paperclip Adapter. It is intentionally offline: it performs no provider call, approval, upload, wallet action, or network request.

The fixture makes five boundaries executable:

1. A replay cursor resumes at a monotonic event sequence without duplicating an already committed event.
2. A repeated approval submission is idempotent and returns the original approval receipt.
3. A completed tool side effect is represented by a durable receipt rather than inferred from assistant text.
4. A generated artifact is complete only when its content hash, size, artifact identity, and durable delivery state are present.
5. A failed tool response and a local-only file cannot unlock a completion claim.

The machine-readable source is `tests/fixtures/hermes_replay_provenance_conformance_r001.json`. The test is deliberately implemented with Python's standard library so it can run in a clean checkout and remain independent of providers, credentials, operating systems, and hosted services.

Required evidence-envelope fields are: run ID, session ID, event ID, monotonic sequence, event type, causal parent, route identity, schema version, status, error class, content hash where content exists, artifact identity where an artifact exists, and delivery state where delivery is claimed.

This is a conformance fixture, not a claim that any upstream implementation already satisfies every assertion. Upstream adapters can consume the fixture as a regression target and report which assertions are native, shimmed, or unsupported.
