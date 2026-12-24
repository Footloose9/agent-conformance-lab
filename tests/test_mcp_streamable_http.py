from __future__ import annotations

import unittest

from harness.mcp_streamable_http import (
    MCPStreamableHTTPError,
    build_mcp_streamable_http_headers,
    parse_mcp_sse_event_stream,
    parse_mcp_streamable_http_response,
)


class MCPStreamableHTTPTests(unittest.TestCase):
    def test_initialization_headers_omit_session_and_version(self) -> None:
        headers = build_mcp_streamable_http_headers(include_content_type=True)

        self.assertEqual(
            headers,
            {
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
            },
        )

    def test_follow_up_headers_preserve_version_session_and_cursor(self) -> None:
        headers = build_mcp_streamable_http_headers(
            protocol_version="2025-11-25",
            session_id="session-1",
            last_event_id="event-7",
        )

        self.assertEqual(headers["Accept"], "application/json, text/event-stream")
        self.assertEqual(headers["MCP-Protocol-Version"], "2025-11-25")
        self.assertEqual(headers["MCP-Session-Id"], "session-1")
        self.assertEqual(headers["Last-Event-ID"], "event-7")

    def test_sse_preserves_priming_event_retry_and_json_message(self) -> None:
        body = (
            ": transport comment\n"
            "id: prime-1\n"
            "data:\n"
            "\n"
            "id: response-1\n"
            "retry: 250\n"
            "data: {\"jsonrpc\":\"2.0\",\n"
            "data: \"id\":1,\n"
            "data: \"result\":{}}\n"
            "\n"
        )

        events = parse_mcp_sse_event_stream(body)

        self.assertEqual(len(events), 2)
        self.assertEqual(events[0]["id"], "prime-1")
        self.assertIsNone(events[0]["message"])
        self.assertEqual(events[1]["retry_ms"], 250)
        self.assertEqual(events[1]["message"]["jsonrpc"], "2.0")
        self.assertEqual(events[1]["message"]["id"], 1)

    def test_response_normalizer_accepts_json_and_sse(self) -> None:
        json_result = parse_mcp_streamable_http_response(
            "application/json; charset=utf-8",
            '{"jsonrpc":"2.0","id":1,"result":{}}',
        )
        sse_result = parse_mcp_streamable_http_response(
            "text/event-stream",
            'data: {"jsonrpc":"2.0","id":1,"result":{}}\n\n',
        )

        self.assertEqual(json_result["transport"], "json")
        self.assertEqual(json_result["messages"][0]["id"], 1)
        self.assertEqual(sse_result["transport"], "sse")
        self.assertEqual(sse_result["messages"][0]["id"], 1)

    def test_invalid_sse_retry_and_json_are_rejected(self) -> None:
        with self.assertRaises(MCPStreamableHTTPError):
            parse_mcp_sse_event_stream("retry: soon\n\n")
        with self.assertRaises(MCPStreamableHTTPError):
            parse_mcp_sse_event_stream("data: not-json\n\n")

    def test_invalid_header_values_are_rejected(self) -> None:
        with self.assertRaises(MCPStreamableHTTPError):
            build_mcp_streamable_http_headers(session_id="bad\nvalue")
        with self.assertRaises(MCPStreamableHTTPError):
            build_mcp_streamable_http_headers(protocol_version="")

    def test_empty_stream_is_rejected(self) -> None:
        with self.assertRaises(MCPStreamableHTTPError):
            parse_mcp_sse_event_stream(": comment only\n")
