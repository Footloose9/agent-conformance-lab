# MCP interoperability — bounded increment R002

This increment extends the existing provider-neutral MCP JSON-RPC lane with a
pinned, offline Streamable HTTP response contract.

## Pinned source

The transport rules are aligned with the MCP specification version
`2025-11-25`, [transport source at official commit
`fb2bcf7ed6be7c262d60b4323690b08d08b8c1ad`](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/fb2bcf7ed6be7c262d60b4323690b08b8c1ad/docs/specification/2025-11-25/basic/transports.mdx).
The public MCP conformance reference remains pinned to
`42652fa94e5797dab97380c765564ecb2d4ccbbe`.

## Implemented

- deterministic initialization and follow-up HTTP header construction;
- explicit omission of protocol/session headers during initialization;
- explicit preservation of negotiated protocol, session, and Last-Event-ID headers
  for declared follow-up/reconnection requests;
- parsing of complete SSE events, including empty priming events, event IDs,
  retry values, comments, and multiline JSON data fields;
- normalization of either `application/json` or `text/event-stream` response
  bodies into transient JSON message objects;
- rejection of invalid UTF-8, unsupported media types, malformed JSON, malformed
  retry fields, empty streams, and unsafe header values.

## Evidence boundary

This is an offline transport-format contract. It does not open sockets, contact
an MCP server, reconnect, schedule retries, manage sessions, validate Origin,
authenticate, perform GET/DELETE lifecycle operations, run the upstream TCK, or
establish server identity, tool authority, model capability, or full MCP
conformance. The existing network-disabled-by-default policy remains unchanged.

## Test

```sh
python -m unittest discover -s tests -p 'test_mcp_streamable_http.py' -v
```
