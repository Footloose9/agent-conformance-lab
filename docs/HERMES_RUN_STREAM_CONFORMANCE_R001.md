# Hermes structured run-stream conformance R001

This fixture focuses on the transport contract for structured run events and resumable SSE, complementing the replay/provenance fixture with wire-level invariants.

The contract requires:

- one durable, monotonic event sequence per run;
- SSE `id` values that are replay cursors, not presentation-only labels;
- events persisted before they are emitted;
- `Last-Event-ID` or equivalent cursor replay of only unseen events;
- multiple subscribers converging on the same ordered event stream;
- terminal events remaining replayable after reconnect;
- repeated approval or clarify submissions returning the original receipt without creating a second side effect.

No server, provider, approval, upload, or network call is used. The fixture is a deterministic acceptance target for Hermes structured run APIs.
