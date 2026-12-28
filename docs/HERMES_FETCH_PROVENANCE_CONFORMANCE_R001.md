# Hermes fetch-provenance conformance R001

This fixture extends the replay/provenance contract with source-fetch evidence for Hermes-backed research adapters. It is offline and provider-neutral: the URLs and response metadata are synthetic, and no network request is made.

Each fetch evidence event must preserve:

- the originating tool call and exact URL;
- provider-honest HTTP status handling, including null when the provider does not expose a status;
- capture time, distinct from source publication time;
- SHA-256 of the raw response body captured by the agent;
- finding references that point back to the evidence event;
- durable delivery state.

The negative cases reject synthesized prose without a linked fetch, references to an unknown tool call, and fabricated HTTP status values. This is a conformance target for the Paperclip structured-evidence proposal; it does not claim that the adapter currently emits these records.
