# Protocol Transformations

Protocol transformations are concrete extensions layered on the generic
HTTP/JSON adapter. They do not alter the benchmark core or create a closed
provider list.

## Current transformations

| Transformation | Request boundary | Observation |
| --- | --- | --- |
| Ollama native chat | Ollama /api/chat with stream disabled | assistant message object |
| Ollama native generate | Ollama /api/generate with stream disabled | response text and completion state |
| OpenAI-compatible chat | /v1/chat/completions-compatible request | first assistant message object |

The endpoint remains explicit. A caller can point these transformations at a
local service, a compatible gateway, or another authorized deployment. Network
execution remains disabled by default, and credentials are not accepted in
public adapter configuration.

## Task mapping

Chat transformations accept either:

- an input messages array; or
- a prompt string, converted to one user message.

The generate transformation requires a prompt string. Generation settings are
passed as explicit JSON extension data, with streaming forced off because the
current HTTP/JSON adapter consumes one bounded response.

## Response mapping

The transformations preserve the meaningful assistant observation rather than
forcing every protocol into one vendor-shaped envelope:

- Ollama chat returns the message object;
- Ollama generate returns response text plus completion state;
- OpenAI-compatible chat returns the first choice's message object.

Tool calls, structured content, multimodal content, and streaming require
separate transformations and qualification evidence. They are not silently
claimed by these text-oriented helpers.

## Evidence boundary

The qualification manifests and tests cover request/response transformation
logic and local contract behavior. They do not establish provider correctness,
model capability, local service availability, hosted-service behavior, or
credential safety.
