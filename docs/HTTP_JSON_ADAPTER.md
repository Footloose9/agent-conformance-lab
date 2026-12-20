# HTTP/JSON Adapter Extension

The HTTP/JSON adapter is an optional transport extension, not the benchmark
core. It provides a common boundary for services that expose HTTP and JSON
without declaring that any particular vendor schema, API family, or protocol is
canonical.

## Policy

The adapter:

- is disabled unless network execution is explicitly enabled;
- accepts an explicit endpoint, method, headers, request builder, and response
  parser;
- rejects credential-like endpoint query fields, headers, subjects, and
  request-body fields;
- does not look up, receive, or persist credentials;
- enforces request, response, and timeout limits;
- preserves network timeout as timed_out;
- records only endpoint and response hashes, sizes, HTTP status, and sanitized
  failures;
- exposes parsed response data only as a transient in-memory observation;
- stores no raw response body in append-only result records.

A deployment-specific authenticated adapter may wrap this extension using a
protected secret mechanism outside the public configuration. That wrapper must
publish its own qualification manifest and evidence limits.

## Agnostic transformation

Concrete adapters provide request and response transformations as explicit
functions. This allows separate extensions for Ollama, OpenAI-compatible
services, vendor APIs, gateways, or future protocols without adding vendor
branches to the benchmark core.

The core sees only:

- neutral run request;
- HTTP/JSON lifecycle status;
- subject identity;
- transient parsed observation;
- sanitized receipts;
- durable result references.

## Qualification boundary

The tests use a local mock HTTP server only. They establish transport-boundary
behavior, not provider correctness, model capability, endpoint availability,
credential safety of an external deployment, or production security.
