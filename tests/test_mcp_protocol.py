from __future__ import annotations

import json
import unittest
from pathlib import Path

from harness.adapter_contract import RunRequest, RunStatus
from harness.mcp_protocol import (
    MCPProtocolError,
    build_mcp_initialize_request,
    build_mcp_initialized_notification,
    build_mcp_tools_call_request,
    build_mcp_tools_list_request,
    create_mcp_initialize_adapter,
    parse_mcp_initialize_response,
    parse_mcp_jsonrpc_response,
    parse_mcp_tools_list_response,
)
from harness.qualification_manifest import (
    validate_descriptor_match,
    validate_qualification_manifest,
)
from harness.runner import run


def request(task_input: dict[str, object] | None = None) -> RunRequest:
    return RunRequest(
        run_id="run-1",
        manifest={"benchmark_id": "mcp", "benchmark_revision": "r1"},
        task={"task_id": "initialize", "input": task_input or {}},
    )


class MCPProtocolTests(unittest.TestCase):
    def test_initialize_request_has_declared_jsonrpc_shape(self) -> None:
        value = build_mcp_initialize_request(
            request(),
            protocol_version="2025-11-25",
            client_name="fixture-client",
            client_version="1.2.3",
            capabilities={"roots": {"listChanged": True}},
            request_id=7,
        )

        self.assertEqual(value["jsonrpc"], "2.0")
        self.assertEqual(value["id"], 7)
        self.assertEqual(value["method"], "initialize")
        self.assertEqual(value["params"]["protocolVersion"], "2025-11-25")
        self.assertEqual(value["params"]["clientInfo"]["name"], "fixture-client")
        self.assertTrue(value["params"]["capabilities"]["roots"]["listChanged"])

    def test_initialized_notification_has_no_request_id(self) -> None:
        value = build_mcp_initialized_notification()

        self.assertEqual(value["method"], "notifications/initialized")
        self.assertNotIn("id", value)
        self.assertEqual(value["params"], {})

    def test_tools_requests_preserve_pagination_and_arguments(self) -> None:
        listing = build_mcp_tools_list_request(cursor="page-2", request_id="list")
        calling = build_mcp_tools_call_request(
            "weather",
            {"city": "Concord"},
            request_id="call",
        )

        self.assertEqual(listing["params"], {"cursor": "page-2"})
        self.assertEqual(calling["params"]["name"], "weather")
        self.assertEqual(calling["params"]["arguments"], {"city": "Concord"})

    def test_initialize_response_is_normalized(self) -> None:
        value = parse_mcp_initialize_response(
            {
                "jsonrpc": "2.0",
                "id": 7,
                "result": {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "fixture-server", "version": "2.0.0"},
                    "instructions": "Synthetic server only",
                },
            }
        )

        self.assertEqual(value["protocol_version"], "2025-11-25")
        self.assertEqual(value["server_info"]["name"], "fixture-server")
        self.assertEqual(value["instructions"], "Synthetic server only")

    def test_tools_list_response_is_normalized(self) -> None:
        value = parse_mcp_tools_list_response(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "result": {
                    "tools": [
                        {
                            "name": "weather",
                            "description": "Returns a synthetic forecast",
                            "inputSchema": {
                                "type": "object",
                                "properties": {"city": {"type": "string"}},
                            },
                        }
                    ],
                    "nextCursor": "page-3",
                },
            }
        )

        self.assertEqual(value["tools"][0]["name"], "weather")
        self.assertEqual(value["tools"][0]["input_schema"]["type"], "object")
        self.assertEqual(value["next_cursor"], "page-3")

    def test_jsonrpc_error_is_preserved_by_generic_parser(self) -> None:
        value = parse_mcp_jsonrpc_response(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "error": {"code": -32601, "message": "Method not found"},
            }
        )

        self.assertEqual(value["kind"], "error")
        self.assertEqual(value["error"]["code"], -32601)

    def test_operation_parser_rejects_protocol_error(self) -> None:
        with self.assertRaises(MCPProtocolError):
            parse_mcp_initialize_response(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "error": {"code": -32602, "message": "Invalid params"},
                }
            )

    def test_malformed_response_is_rejected(self) -> None:
        with self.assertRaises(MCPProtocolError):
            parse_mcp_initialize_response(
                {"jsonrpc": "2.0", "id": 1, "result": {}}
            )

    def test_credentials_are_rejected_before_network(self) -> None:
        with self.assertRaises(MCPProtocolError):
            build_mcp_initialize_request(
                request({"apiKey": "not-allowed"}),
                protocol_version="2025-11-25",
            )

    def test_qualification_manifest_matches_adapter_descriptor(self) -> None:
        root = Path(__file__).resolve().parents[1]
        manifest = json.loads(
            (root / "adapters" / "mcp-jsonrpc-initialize-v1" / "qualification.json")
            .read_text(encoding="utf-8")
        )
        adapter = create_mcp_initialize_adapter(
            "http://127.0.0.1:1/mcp",
            protocol_version="2025-11-25",
        )

        self.assertEqual(validate_qualification_manifest(manifest), [])
        self.assertEqual(validate_descriptor_match(manifest, adapter.discover()), [])

    def test_factory_is_network_disabled_by_default(self) -> None:
        adapter = create_mcp_initialize_adapter(
            "http://127.0.0.1:1/mcp",
            protocol_version="2025-11-25",
        )
        result = run(adapter, request())

        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(result.failures[0]["kind"], "network_disabled")
        self.assertEqual(adapter.discover().adapter_id, "protocol.mcp.initialize")


if __name__ == "__main__":
    unittest.main()
