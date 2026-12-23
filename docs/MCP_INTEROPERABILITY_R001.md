# MCP interoperability — bounded increment R001

This increment adds a provider-neutral JSON-RPC boundary for the first MCP
initialize exchange. It is a replaceable adapter extension over the existing
HTTP/JSON transport.

## Implemented

- deterministic initialize request construction;
- post-initialize notification construction;
- tools/list and tools/call request construction;
- initialize and tools/list response validation;
- explicit JSON-RPC error preservation;
- network-disabled-by-default adapter construction;
- qualification metadata that limits the evidence to one initialize
  request/response exchange.

## Not established

This does not establish full MCP conformance, a complete session lifecycle,
Streamable HTTP behavior, transport coverage, server identity, tool authority,
provider quality, or model capability. The official MCP conformance manifest
remains a separate proposed lane.

The local mock qualification is a contract test. Any future live run must pin
the MCP specification revision, conformance-suite revision, role, transport,
endpoint policy, credentials policy, expected failures, and sanitized result
artifacts.

## Test

Run:

    python -m unittest discover -s tests -p test_mcp_protocol.py -v
