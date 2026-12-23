"""MCP JSON-RPC transformations for the provider-neutral adapter layer.

This module implements the first bounded MCP interoperability increment:
constructing and validating the initialize, initialized-notification, tools/list,
and tools/call JSON-RPC envelopes. The HTTP adapter remains network-disabled by
default. These helpers do not claim full MCP conformance or authorize a target.
"""

from __future__ import annotations

from typing import Any, Mapping

from .adapter_contract import RunRequest, validate_request
from .http_json_adapter import HttpJsonAdapter, HttpJsonConfig
from .provenance import find_secret_paths


class MCPProtocolError(ValueError):
    """Raised when an MCP JSON-RPC envelope violates the declared contract."""


def _nonempty(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise MCPProtocolError(f"{field} must be a nonempty string")
    return value


def _request_id(value: Any) -> int | str:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise MCPProtocolError("request_id must be an integer or string")
    if isinstance(value, str) and not value:
        raise MCPProtocolError("request_id must not be empty")
    return value


def _mapping(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise MCPProtocolError(f"{field} must be an object")
    if find_secret_paths(value):
        raise MCPProtocolError(f"{field} contains credential-like fields")
    return dict(value)


def _safe_request(request: RunRequest) -> None:
    errors = validate_request(request)
    if errors:
        raise MCPProtocolError("request contract invalid")
    if find_secret_paths({"manifest": request.manifest, "task": request.task}):
        raise MCPProtocolError("request contains credential-like fields")


def build_mcp_initialize_request(
    request: RunRequest,
    *,
    protocol_version: str,
    client_name: str = "agent-conformance-lab",
    client_version: str = "r1",
    capabilities: Mapping[str, Any] | None = None,
    request_id: int | str = 1,
) -> dict[str, Any]:
    """Build an MCP initialize request without contacting an endpoint."""
    _safe_request(request)
    return {
        "jsonrpc": "2.0",
        "id": _request_id(request_id),
        "method": "initialize",
        "params": {
            "protocolVersion": _nonempty(protocol_version, "protocol_version"),
            "capabilities": _mapping(capabilities or {}, "capabilities"),
            "clientInfo": {
                "name": _nonempty(client_name, "client_name"),
                "version": _nonempty(client_version, "client_version"),
            },
        },
    }


def build_mcp_initialized_notification() -> dict[str, Any]:
    """Build the required post-initialize notification envelope."""
    return {
        "jsonrpc": "2.0",
        "method": "notifications/initialized",
        "params": {},
    }


def build_mcp_tools_list_request(
    *,
    cursor: str | None = None,
    request_id: int | str = 2,
) -> dict[str, Any]:
    """Build a tools/list request with an optional pagination cursor."""
    params: dict[str, Any] = {}
    if cursor is not None:
        params["cursor"] = _nonempty(cursor, "cursor")
    return {
        "jsonrpc": "2.0",
        "id": _request_id(request_id),
        "method": "tools/list",
        "params": params,
    }


def build_mcp_tools_call_request(
    name: str,
    arguments: Mapping[str, Any] | None = None,
    *,
    request_id: int | str = 3,
) -> dict[str, Any]:
    """Build a tools/call request while preserving the declared arguments."""
    return {
        "jsonrpc": "2.0",
        "id": _request_id(request_id),
        "method": "tools/call",
        "params": {
            "name": _nonempty(name, "name"),
            "arguments": _mapping(arguments or {}, "arguments"),
        },
    }


def parse_mcp_jsonrpc_response(value: Any) -> dict[str, Any]:
    """Normalize one JSON-RPC response and preserve protocol errors explicitly."""
    message = _mapping(value, "response")
    if message.get("jsonrpc") != "2.0":
        raise MCPProtocolError("response.jsonrpc must be '2.0'")
    if "id" not in message:
        raise MCPProtocolError("response must contain id")
    has_result = "result" in message
    has_error = "error" in message
    if has_result == has_error:
        raise MCPProtocolError("response must contain exactly one of result or error")

    if has_error:
        error = _mapping(message["error"], "response.error")
        code = error.get("code")
        if isinstance(code, bool) or not isinstance(code, int):
            raise MCPProtocolError("response.error.code must be an integer")
        _nonempty(error.get("message"), "response.error.message")
        return {
            "kind": "error",
            "id": message["id"],
            "error": error,
        }

    return {
        "kind": "result",
        "id": message["id"],
        "result": message["result"],
    }


def _result_or_raise(value: Any, operation: str) -> Mapping[str, Any]:
    envelope = parse_mcp_jsonrpc_response(value)
    if envelope["kind"] == "error":
        error = envelope["error"]
        raise MCPProtocolError(
            f"MCP {operation} returned JSON-RPC error {error['code']}"
        )
    return _mapping(envelope["result"], f"{operation} result")


def parse_mcp_initialize_response(value: Any) -> dict[str, Any]:
    """Validate the successful result of an MCP initialize exchange."""
    result = _result_or_raise(value, "initialize")
    capabilities = _mapping(result.get("capabilities"), "capabilities")
    server_info = _mapping(result.get("serverInfo"), "serverInfo")
    return {
        "protocol_version": _nonempty(
            result.get("protocolVersion"), "protocolVersion"
        ),
        "capabilities": capabilities,
        "server_info": {
            "name": _nonempty(server_info.get("name"), "serverInfo.name"),
            "version": _nonempty(server_info.get("version"), "serverInfo.version"),
        },
        "instructions": result.get("instructions"),
    }


def parse_mcp_tools_list_response(value: Any) -> dict[str, Any]:
    """Validate the successful result of an MCP tools/list exchange."""
    result = _result_or_raise(value, "tools/list")
    tools = result.get("tools")
    if not isinstance(tools, list):
        raise MCPProtocolError("tools/list result.tools must be an array")

    normalized: list[dict[str, Any]] = []
    for index, tool in enumerate(tools):
        item = _mapping(tool, f"tools[{index}]")
        name = _nonempty(item.get("name"), f"tools[{index}].name")
        input_schema = _mapping(
            item.get("inputSchema"), f"tools[{index}].inputSchema"
        )
        normalized_item = {
            "name": name,
            "input_schema": input_schema,
        }
        if "description" in item:
            normalized_item["description"] = _nonempty(
                item["description"], f"tools[{index}].description"
            )
        normalized.append(normalized_item)

    next_cursor = result.get("nextCursor")
    if next_cursor is not None:
        next_cursor = _nonempty(next_cursor, "nextCursor")
    return {"tools": normalized, "next_cursor": next_cursor}


def create_mcp_initialize_adapter(
    endpoint_url: str,
    *,
    protocol_version: str,
    client_name: str = "agent-conformance-lab",
    client_version: str = "r1",
    subject: Mapping[str, Any] | None = None,
    capabilities: Mapping[str, Any] | None = None,
    allow_network: bool = False,
    timeout_seconds: float = 30.0,
) -> HttpJsonAdapter:
    """Create an opt-in HTTP adapter for the MCP initialize exchange."""
    return HttpJsonAdapter(
        HttpJsonConfig(
            endpoint_url=endpoint_url,
            adapter_id="protocol.mcp.initialize",
            adapter_revision="r1",
            subject=dict(
                subject
                or {"protocol": "MCP", "protocol_revision": protocol_version}
            ),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
            },
            request_builder=lambda request: build_mcp_initialize_request(
                request,
                protocol_version=protocol_version,
                client_name=client_name,
                client_version=client_version,
                capabilities=capabilities,
            ),
            response_parser=parse_mcp_initialize_response,
            allow_network=allow_network,
            timeout_seconds=timeout_seconds,
        )
    )
