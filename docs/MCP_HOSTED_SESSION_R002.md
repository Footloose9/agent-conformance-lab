# MCP hosted session qualification R002

**Status:** qualified for the bounded hosted synthetic session scope

## Purpose

R001 established JSON-RPC envelope construction and parsing through a local mock
contract. R002 advances one increment to an actual hosted transport exchange:
the Agent Conformance Lab client and a deterministic synthetic MCP peer run as
separate HTTP participants on a GitHub-hosted Ubuntu runner.

The lane is deliberately bounded. It qualifies the Lab's session adapter and
failure/recovery handling against a synthetic peer. It is not a live-provider
test and is not a claim of complete MCP conformance.

## Session sequence

The hosted job exercises:

1. initialize over HTTP/JSON;
2. a transient HTTP 503 on the first initialize attempt;
3. retry and successful initialize response parsing;
4. notifications/initialized;
5. tools/list response normalization;
6. tools/call response preservation;
7. a typed trace and run-result written to the hosted workspace.

The negative control disables the retry (--max-retries 0) and requires the
session to fail. The restored run re-enables the declared retry policy and
requires the complete session to pass again.

## Pinned subject and policy

| Field | Value |
| --- | --- |
| Protocol revision | MCP-2025-11-25 |
| Adapter | protocol.mcp.hosted-session |
| Adapter revision | r2 |
| Peer | Repository-owned deterministic synthetic MCP peer |
| Transport | HTTP/JSON over loopback on GitHub-hosted Ubuntu 24.04 |
| Credentials | None |
| External network | Not used by the session peer |
| Side effects | Temporary hosted-run files and short-lived CI artifact |
| Workflow | Manual workflow_dispatch, read-only repository permission |

The run records only sanitized protocol metadata, counts, statuses, and content
digests. It does not retain endpoint URLs, raw tool arguments, credentials,
provider responses, or user data.

## Hosted result

| Stage | Result | Evidence |
| --- | --- | --- |
| Baseline session | PASS | 5 messages, 1 recovery attempt; run-result and trace validators passed |
| Deliberate no-retry control | PASS as falsification | Exit 1; typed failure result and trace validators passed |
| Restored session | PASS | 5 messages, 1 recovery attempt; run-result and trace validators passed |
| Workflow | [51691258326](https://github.com/Footloose9/agent-conformance-lab/actions/runs/51691258326) | Hosted job 159789985692, GitHub Actions, Ubuntu 24.04 |

## Qualification boundary

A passing run supports:

- actual hosted HTTP transport exchange through the Lab's MCP boundary;
- initialize, initialized notification, tools/list, and tools/call sequencing;
- transient initialize failure detection;
- retry/recovery behavior;
- typed failure and redaction-first trace generation;
- restored-session reproducibility.

It does not establish:

- interoperability with a third-party MCP server;
- full MCP specification or TCK conformance;
- Streamable HTTP variants, authentication, authorization, cancellation, or
  production deployment;
- ACP or A2A behavior;
- model, provider, tool quality, or safety.

ACP and A2A remain separate source-pinned lanes. Their qualification must not be
inferred from this MCP result.
