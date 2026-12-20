# Optional Protocol Transformation Examples

This document describes a small set of concrete extension examples layered on
the generic HTTP/JSON adapter. They are not the benchmark core, the canonical
interface, or a preferred provider path.

The core remains protocol-agnostic. Any protocol, runtime, transport, model
family, modality, or future system can supply its own replaceable adapter when
it satisfies the neutral adapter contract. The examples below exist only to
prove that concrete transformations can be isolated behind that boundary.

## Example transformations

| Example extension | Request boundary | Observation |
| --- | --- | --- |
| Native chat-shaped service | A service-specific chat request | assistant message object |
| Native generate-shaped service | A service-specific generate request | response text and completion state |
| Chat-completion-compatible service | A declared compatible chat-completion request | first assistant message object |

The implementation currently includes reference profiles for three public
wire shapes. Their names are implementation labels, not project standards.
Adding a new wire shape must not require changing the neutral benchmark,
comparison, provenance, or result-store contracts.

The endpoint remains explicit. A caller can point an extension at a local
service, a compatible gateway, or another authorized deployment. Network
execution remains disabled by default, and credentials are not accepted in
public adapter configuration.

## Task mapping

The reference chat-shaped transformations accept either:

- an input messages array; or
- a prompt string, converted to one user message.

The reference generate-shaped transformation requires a prompt string.
Generation settings are passed as explicit JSON extension data, with streaming
forced off because the current HTTP/JSON adapter consumes one bounded response.

These mappings are examples, not universal semantics. Other adapters may expose
different input, output, streaming, tool, or modality contracts while remaining
valid members of the lab.

## Response mapping

The reference transformations preserve the meaningful observation declared by
their own wire contracts rather than forcing every protocol into one
vendor-shaped envelope. Tool calls, structured content, multimodal content, and
streaming require separate transformations and qualification evidence. They are
not silently claimed by these text-oriented examples.

## Evidence boundary

The qualification manifests and tests cover request/response transformation
logic and local contract behavior. They do not establish provider correctness,
model capability, local service availability, hosted-service behavior, or
credential safety. No example extension receives preferential status merely
because it is included in this repository.
