from __future__ import annotations

import unittest

from harness.adapter_contract import RunRequest
from harness.mcp_protocol import (
    build_mcp_initialize_request,
    build_mcp_initialized_notification,
    build_mcp_tools_call_request,
    build_mcp_tools_list_request,
    parse_mcp_initialize_response,
    parse_mcp_jsonrpc_response,
    parse_mcp_tools_list_response,
)


class MCPProtocolLifecycleTests(unittest.TestCase):
    """Exercise the bounded MCP lifecycle without contacting an endpoint."""

    def setUp(self) -> None:
        self.request = RunRequest(
            run_id="mcp-lifecycle-r001",
            manifest={
                "benchmark_id": "mcp-protocol-lifecycle-v1",
                "benchmark_revision": "r001",
            },
            task={"task_id": "offline-lifecycle"},
        )

    def test_initialize_to_tools_call_round_trip_preserves_order_and_ids(self) -> None:
        initialize = build_mcp_initialize_request(
            self.request,
            protocol_version="2025-11-25",
            client_name="offline-fixture-client",
            client_version="r001",
            request_id=1,
        )
        initialized = build_mcp_initialized_notification()
        tools_list = build_mcp_tools_list_request(request_id=2)
        tools_call = build_mcp_tools_call_request(
            "weather",
            {"city": "Concord"},
            request_id=3,
        )

        self.assertEqual(
            [initialize["method"], initialized["method"], tools_list["method"], tools_call["method"]],
            [
                "initialize",
                "notifications/initialized",
                "tools/list",
                "tools/call",
            ],
        )
        self.assertNotIn("id", initialized)
        self.assertEqual(
            [initialize["id"], tools_list["id"], tools_call["id"]],
            [1, 2, 3],
        )

        initialize_result = parse_mcp_initialize_response(
            {
                "jsonrpc": "2.0",
                "id": initialize["id"],
                "result": {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "offline-fixture-server", "version": "r001"},
                },
            }
        )
        tools_result = parse_mcp_tools_list_response(
            {
                "jsonrpc": "2.0",
                "id": tools_list["id"],
                "result": {
                    "tools": [
                        {
                            "name": "weather",
                            "description": "Synthetic forecast",
                            "inputSchema": {
                                "type": "object",
                                "properties": {"city": {"type": "string"}},
                                "required": ["city"],
                            },
                        }
                    ]
                },
            }
        )
        call_result = parse_mcp_jsonrpc_response(
            {
                "jsonrpc": "2.0",
                "id": tools_call["id"],
                "result": {
                    "content": [{"type": "text", "text": "Synthetic forecast for Concord"}],
                    "isError": False,
                },
            }
        )

        self.assertEqual(initialize_result["protocol_version"], "2025-11-25")
        self.assertEqual(tools_result["tools"][0]["name"], "weather")
        self.assertEqual(call_result["kind"], "result")
        self.assertEqual(call_result["id"], tools_call["id"])
        self.assertFalse(call_result["result"]["isError"])
        self.assertEqual(
            call_result["result"]["content"][0]["text"],
            "Synthetic forecast for Concord",
        )

    def test_offline_fixture_keeps_transport_uncontacted(self) -> None:
        initialize = build_mcp_initialize_request(
            self.request,
            protocol_version="2025-11-25",
        )

        self.assertEqual(initialize["method"], "initialize")
        self.assertNotIn("endpoint", initialize)
        self.assertNotIn("url", initialize)
        self.assertNotIn("credentials", initialize)


if __name__ == "__main__":
    unittest.main()
