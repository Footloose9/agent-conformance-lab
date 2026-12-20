# Normalized trace events

The trace contract is a small, redaction-first event envelope for correlating
runner, adapter, model, tool, protocol, evaluator, and lifecycle observations.
It is deliberately independent of any provider, protocol, telemetry backend, or
wire format.

## Event model

Events represent discrete occurrences such as run start/end, model requests and
responses, tool calls, protocol messages, scorer results, failures, and
redactions. Operations with duration may be mapped to spans by an external
instrumentation layer; the normalized contract does not require a tracing vendor.

Each event has an ordered sequence, actor identity, status, visibility, optional
parent, and structured data. Parent events must precede child events. Public
sanitized traces cannot contain private or excluded events.

## Redaction boundary

Credentials and sensitive credential-shaped fields are rejected by the offline
validator. Raw prompts, tool arguments, model outputs, and user data should be
omitted, redacted, or represented by approved external references and digests.
The schema records that boundary; it does not make a redaction decision safe by
itself.

OpenTelemetry GenAI semantic conventions can be used as an interoperability
mapping for optional attributes such as agent, conversation, tool-call, and
evaluator identity. They are not a dependency or authority for this core.

## Validation

```bash
python3 tools/validate_trace_event.py examples/trace-event.v1.example.json
python3 -m unittest discover -s tests -p 'test_trace_event_validator.py' -v
```
