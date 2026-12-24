"""Bounded Streamable HTTP response and header helpers for MCP.

This module is a transport-format extension only. It parses a supplied response
body and constructs declared headers; it does not open sockets, reconnect,
authenticate, manage sessions, or authorize a target server.
"""

from __future__ import annotations

import json
from typing import Any, Mapping


class MCPStreamableHTTPError(ValueError):
    """Raised when a bounded Streamable HTTP fixture violates its contract."""


def _decode_body(value: str | bytes) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8")
        except UnicodeDecodeError as error:
            raise MCPStreamableHTTPError("response body must be valid UTF-8") from error
    raise MCPStreamableHTTPError("response body must be text or UTF-8 bytes")


def _visible_header_value(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value:
        raise MCPStreamableHTTPError(f"{field} must be a nonempty string")
    if any(ord(char) < 0x21 or ord(char) > 0x7E for char in value):
        raise MCPStreamableHTTPError(f"{field} must contain visible ASCII characters only")
    return value


def build_mcp_streamable_http_headers(
    *,
    protocol_version: str | None = None,
    session_id: str | None = None,
    last_event_id: str | None = None,
    include_content_type: bool = False,
) -> dict[str, str]:
    """Build safe headers for a declared MCP Streamable HTTP request.

    Initialization must omit protocol_version and session_id. Follow-up
    requests may include the negotiated protocol version and session ID.
    Reconnection requests may include Last-Event-ID.
    """

    headers = {"Accept": "application/json, text/event-stream"}
    if include_content_type:
        headers["Content-Type"] = "application/json"
    if protocol_version is not None:
        headers["MCP-Protocol-Version"] = _visible_header_value(
            protocol_version, "protocol_version"
        )
    if session_id is not None:
        headers["MCP-Session-Id"] = _visible_header_value(session_id, "session_id")
    if last_event_id is not None:
        headers["Last-Event-ID"] = _visible_header_value(
            last_event_id, "last_event_id"
        )
    return headers


def _dispatch_sse_event(
    events: list[dict[str, Any]],
    *,
    event_name: str | None,
    event_id: str | None,
    retry_ms: int | None,
    data_lines: list[str],
) -> None:
    if event_name is None and event_id is None and retry_ms is None and not data_lines:
        return

    data = "\n".join(data_lines)
    message: Mapping[str, Any] | None = None
    if data:
        try:
            parsed = json.loads(data)
        except json.JSONDecodeError as error:
            raise MCPStreamableHTTPError("SSE data must contain valid JSON") from error
        if not isinstance(parsed, Mapping):
            raise MCPStreamableHTTPError("SSE data must contain a JSON object")
        message = dict(parsed)

    events.append(
        {
            "event": event_name or "message",
            "id": event_id,
            "retry_ms": retry_ms,
            "data": data,
            "message": message,
        }
    )


def parse_mcp_sse_event_stream(value: str | bytes) -> list[dict[str, Any]]:
    """Parse complete SSE events carrying JSON MCP messages.

    Empty-data events are retained because Streamable HTTP may use an event ID
    to prime resumability. Multiple data fields are joined with a newline.
    Unknown SSE fields and comment lines are ignored. This parser does not
    implement reconnect, retry scheduling, or stream lifecycle management.
    """

    text = _decode_body(value).replace("\r\n", "\n").replace("\r", "\n")
    events: list[dict[str, Any]] = []
    event_name: str | None = None
    event_id: str | None = None
    retry_ms: int | None = None
    data_lines: list[str] = []

    def dispatch() -> None:
        nonlocal event_name, event_id, retry_ms, data_lines
        _dispatch_sse_event(
            events,
            event_name=event_name,
            event_id=event_id,
            retry_ms=retry_ms,
            data_lines=data_lines,
        )
        event_name = None
        event_id = None
        retry_ms = None
        data_lines = []

    for line in text.split("\n"):
        if line == "":
            dispatch()
            continue
        if line.startswith(":"):
            continue

        if ":" in line:
            field, field_value = line.split(":", 1)
            if field_value.startswith(" "):
                field_value = field_value[1:]
        else:
            field, field_value = line, ""

        if field == "event":
            event_name = field_value
        elif field == "id":
            event_id = field_value
        elif field == "retry":
            if not field_value or any(char < "0" or char > "9" for char in field_value):
                raise MCPStreamableHTTPError("SSE retry must be an ASCII integer")
            retry_ms = int(field_value)
        elif field == "data":
            data_lines.append(field_value)
        # Unknown SSE fields are ignored by the event-stream format.

    dispatch()
    if not events:
        raise MCPStreamableHTTPError("SSE response contained no events")
    return events


def parse_mcp_streamable_http_response(
    content_type: str,
    body: str | bytes,
) -> dict[str, Any]:
    """Normalize one JSON or SSE Streamable HTTP response body.

    The result preserves the transport kind, parsed SSE event metadata, and
    JSON message objects. It does not validate a particular MCP method or
    establish execution authenticity.
    """

    if not isinstance(content_type, str) or not content_type.strip():
        raise MCPStreamableHTTPError("content_type must be a nonempty string")

    media_type = content_type.split(";", 1)[0].strip().lower()
    if media_type == "application/json":
        text = _decode_body(body)
        try:
            message = json.loads(text)
        except json.JSONDecodeError as error:
            raise MCPStreamableHTTPError("JSON response must be valid JSON") from error
        if not isinstance(message, Mapping):
            raise MCPStreamableHTTPError("JSON response must contain an object")
        return {
            "transport": "json",
            "events": [],
            "messages": [dict(message)],
        }

    if media_type == "text/event-stream":
        events = parse_mcp_sse_event_stream(body)
        return {
            "transport": "sse",
            "events": events,
            "messages": [
                event["message"] for event in events if event["message"] is not None
            ],
        }

    raise MCPStreamableHTTPError(
        "unsupported Streamable HTTP content type: " + media_type
    )
