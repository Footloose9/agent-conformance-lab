#!/usr/bin/env python3
"""Run a bounded MCP session against a loopback peer on a hosted runner.

This is a transport-level integration fixture. It uses the Lab's real MCP
request builders/parsers over an explicit HTTP/JSON transport, but the peer is
synthetic and local to the GitHub-hosted job. It does not contact a provider or
establish full MCP conformance.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.adapter_contract import RunRequest
from harness.mcp_protocol import (
    MCPProtocolError,
    build_mcp_initialize_request,
    build_mcp_initialized_notification,
    build_mcp_tools_call_request,
    build_mcp_tools_list_request,
    parse_mcp_initialize_response,
    parse_mcp_jsonrpc_response,
    parse_mcp_tools_list_response,
)


PROTOCOL_REVISION = "MCP-2025-11-25"
ADAPTER_ID = "protocol.mcp.hosted-session"
ADAPTER_VERSION = "r2"
SUBJECT_ID = "agent-conformance-lab.synthetic-mcp-peer"
SUBJECT_REFS = [
    "https://github.com/modelcontextprotocol/modelcontextprotocol",
    "https://modelcontextprotocol.io/specification/2025-11-25",
    "https://github.com/Footloose9/agent-conformance-lab",
]


class SessionFailure(RuntimeError):
    """A bounded session failed its declared recovery contract."""


class MCPPeerHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        self.server.calls += 1
        try:
            message = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "malformed"})
            return

        if self.server.fail_first and self.server.calls == 1:
            self._send_json(503, {"error": "synthetic-transient-failure"})
            return

        method = message.get("method")
        request_id = message.get("id")
        if method == "initialize":
            self._send_json(
                200,
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "protocolVersion": PROTOCOL_REVISION.removeprefix("MCP-"),
                        "capabilities": {"tools": {"listChanged": False}},
                        "serverInfo": {
                            "name": "agent-conformance-lab-synthetic-peer",
                            "version": "r2",
                        },
                    },
                },
            )
            return
        if method == "notifications/initialized":
            self.send_response(202)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if method == "tools/list":
            self._send_json(
                200,
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "tools": [
                            {
                                "name": "synthetic_echo",
                                "description": "Returns a deterministic synthetic value",
                                "inputSchema": {
                                    "type": "object",
                                    "properties": {"value": {"type": "string"}},
                                    "required": ["value"],
                                },
                            }
                        ]
                    },
                },
            )
            return
        if method == "tools/call":
            arguments = message.get("params", {}).get("arguments", {})
            self._send_json(
                200,
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": f"echo:{arguments.get('value', '')}",
                            }
                        ],
                        "isError": False,
                    },
                },
            )
            return
        self._send_json(
            200,
            {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32601, "message": "Method not found"},
            },
        )

    def _send_json(self, status: int, value: dict[str, Any]) -> None:
        body = json.dumps(value, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, _format: str, *_args: object) -> None:
        return


@contextmanager
def synthetic_peer():
    server = ThreadingHTTPServer(("127.0.0.1", 0), MCPPeerHandler)
    server.calls = 0
    server.fail_first = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server, f"http://127.0.0.1:{server.server_port}/mcp"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def post_json(endpoint: str, message: dict[str, Any]) -> tuple[int, dict[str, Any] | None]:
    payload = json.dumps(message, sort_keys=True, separators=(",", ":")).encode("utf-8")
    try:
        with urlopen(
            Request(
                endpoint,
                data=payload,
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                },
                method="POST",
            ),
            timeout=5,
        ) as response:
            raw = response.read()
            if not raw:
                return int(response.status), None
            return int(response.status), json.loads(raw.decode("utf-8"))
    except HTTPError as error:
        return int(error.code), None
    except (URLError, TimeoutError, OSError) as error:
        raise SessionFailure(f"transport_{type(error).__name__}") from error


def event(
    events: list[dict[str, Any]],
    *,
    timestamp: str,
    kind: str,
    status: str,
    actor_kind: str,
    actor_id: str,
    data: dict[str, Any],
    parent_event_id: str | None = None,
) -> str:
    event_id = f"evt-{len(events) + 1:03d}"
    value: dict[str, Any] = {
        "event_id": event_id,
        "sequence": len(events) + 1,
        "kind": kind,
        "timestamp": timestamp,
        "status": status,
        "actor": {"kind": actor_kind, "id": actor_id, "version": ADAPTER_VERSION},
        "visibility": "public",
        "data": data,
    }
    if parent_event_id:
        value["parent_event_id"] = parent_event_id
    events.append(value)
    return event_id


def write_evidence(
    output_dir: Path,
    *,
    run_id: str,
    status: str,
    failures: list[dict[str, Any]],
    messages_sent: int,
    recovery_attempts: int,
    events: list[dict[str, Any]],
    created_at: str,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    trace = {
        "schema_version": "agent-conformance-lab.trace-event.v1",
        "trace": {
            "trace_id": f"trace-{run_id}",
            "run_id": run_id,
            "publication_status": "public-sanitized",
            "redaction_policy": "No credentials, endpoint URLs, raw arguments, or private content; only protocol metadata and digests are retained.",
        },
        "events": events,
    }
    trace_bytes = json.dumps(trace, indent=2, sort_keys=True).encode("utf-8")
    trace_path = output_dir / "trace-event.json"
    trace_path.write_bytes(trace_bytes)
    trace_digest = f"sha256:{hashlib.sha256(trace_bytes).hexdigest()}"

    result = {
        "schema_version": "agent-conformance-lab.run-result.v1",
        "run": {
            "run_id": run_id,
            "adapter_id": ADAPTER_ID,
            "adapter_version": ADAPTER_VERSION,
            "status": status,
            "attempt": 1,
        },
        "subject": {
            "subject_id": SUBJECT_ID,
            "source_revision": PROTOCOL_REVISION,
            "source_refs": SUBJECT_REFS,
            "configuration_digest": "sha256:synthetic-loopback-session-r2",
        },
        "cohort": {
            "id": "mcp-hosted-synthetic-session-v1",
            "definition": "GitHub-hosted Ubuntu loopback peer; deterministic synthetic MCP session; no live provider or external endpoint.",
            "dimensions": {
                "transport": "HTTP/JSON loopback",
                "execution": "hosted-synthetic",
                "credentials": "none",
            },
        },
        "evaluator": {
            "kind": "deterministic",
            "id": "mcp-hosted-session-evaluator",
            "revision": ADAPTER_VERSION,
        },
        "outcomes": {
            "metrics": [
                {
                    "name": "messages_sent",
                    "value": messages_sent,
                    "unit": "count",
                    "status": "observed",
                },
                {
                    "name": "recovery_attempts",
                    "value": recovery_attempts,
                    "unit": "count",
                    "status": "observed",
                },
            ],
            "failures": failures,
            "artifacts": [
                {
                    "name": "trace-event.json",
                    "digest": trace_digest,
                    "media_type": "application/json",
                    "visibility": "public",
                }
            ],
        },
        "provenance": {
            "generated_by": "tools/run_mcp_hosted_session.py",
            "created_at": created_at,
            "replay_status": "replayable",
            "run_manifest_digest": "sha256:synthetic-loopback-session-r2",
            "inputs": ["docs/MCP_HOSTED_SESSION_R002.md"],
        },
    }
    (output_dir / "run-result.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def run_session(output_dir: Path, max_retries: int) -> int:
    created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    run_id = f"mcp-hosted-session-{('baseline' if max_retries else 'negative')}"
    events: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    messages_sent = 0
    recovery_attempts = 0
    root_event = event(
        events,
        timestamp=created_at,
        kind="run-start",
        status="emitted",
        actor_kind="runner",
        actor_id="github-hosted-runner",
        data={"adapter_id": ADAPTER_ID, "protocol_revision": PROTOCOL_REVISION},
    )

    request = RunRequest(
        run_id=run_id,
        manifest={"benchmark_id": "mcp-hosted-session", "benchmark_revision": ADAPTER_VERSION},
        task={"task_id": "initialize-tools-call", "input": {"value": "r2"}},
    )

    try:
        with synthetic_peer() as (_server, endpoint):
            initialize = build_mcp_initialize_request(
                request,
                protocol_version=PROTOCOL_REVISION.removeprefix("MCP-"),
                capabilities={"tools": {}},
                client_name="agent-conformance-lab-hosted-client",
                client_version=ADAPTER_VERSION,
                request_id=1,
            )
            initialized = None
            for attempt in range(1, max_retries + 2):
                messages_sent += 1
                request_event = event(
                    events,
                    timestamp=created_at,
                    kind="protocol-message",
                    status="emitted",
                    actor_kind="protocol",
                    actor_id="mcp-client",
                    data={"direction": "request", "method": "initialize", "request_id": 1, "attempt": attempt},
                    parent_event_id=root_event,
                )
                http_status, response = post_json(endpoint, initialize)
                if http_status == 200 and response is not None:
                    parse_mcp_initialize_response(response)
                    event(
                        events,
                        timestamp=created_at,
                        kind="protocol-message",
                        status="observed",
                        actor_kind="protocol",
                        actor_id="mcp-server",
                        data={"direction": "response", "method": "initialize", "request_id": 1, "attempt": attempt, "http_status": 200},
                        parent_event_id=request_event,
                    )
                    initialized = response
                    break
                event(
                    events,
                    timestamp=created_at,
                    kind="failure",
                    status="failed",
                    actor_kind="protocol",
                    actor_id="mcp-client",
                    data={"code": "initialize_transport_failure", "method": "initialize", "attempt": attempt, "http_status": http_status},
                    parent_event_id=request_event,
                )
                if attempt <= max_retries:
                    recovery_attempts += 1
            if initialized is None:
                failures.append(
                    {
                        "code": "recovery_not_observed",
                        "message": "initialize did not recover within the declared retry policy",
                        "class": "protocol",
                    }
                )
                raise SessionFailure("recovery_not_observed")

            messages_sent += 1
            notification_event = event(
                events,
                timestamp=created_at,
                kind="protocol-message",
                status="emitted",
                actor_kind="protocol",
                actor_id="mcp-client",
                data={"direction": "notification", "method": "notifications/initialized"},
                parent_event_id=root_event,
            )
            http_status, _ = post_json(endpoint, build_mcp_initialized_notification())
            if http_status != 202:
                failures.append(
                    {
                        "code": "initialized_notification_failed",
                        "message": "initialized notification was not accepted",
                        "class": "protocol",
                    }
                )
                raise SessionFailure("initialized_notification_failed")
            event(
                events,
                timestamp=created_at,
                kind="protocol-message",
                status="observed",
                actor_kind="protocol",
                actor_id="mcp-server",
                data={"direction": "ack", "method": "notifications/initialized", "http_status": 202},
                parent_event_id=notification_event,
            )

            messages_sent += 1
            list_request = build_mcp_tools_list_request(request_id=2)
            list_event = event(
                events,
                timestamp=created_at,
                kind="protocol-message",
                status="emitted",
                actor_kind="protocol",
                actor_id="mcp-client",
                data={"direction": "request", "method": "tools/list", "request_id": 2},
                parent_event_id=root_event,
            )
            http_status, response = post_json(endpoint, list_request)
            if http_status != 200 or response is None:
                failures.append(
                    {
                        "code": "tools_list_failed",
                        "message": "tools/list did not return HTTP 200",
                        "class": "protocol",
                    }
                )
                raise SessionFailure("tools_list_failed")
            parsed_tools = parse_mcp_tools_list_response(response)
            event(
                events,
                timestamp=created_at,
                kind="protocol-message",
                status="observed",
                actor_kind="protocol",
                actor_id="mcp-server",
                data={"direction": "response", "method": "tools/list", "request_id": 2, "tool_count": len(parsed_tools["tools"])},
                parent_event_id=list_event,
            )

            messages_sent += 1
            call_request = build_mcp_tools_call_request(
                "synthetic_echo",
                {"value": "r2"},
                request_id=3,
            )
            call_event = event(
                events,
                timestamp=created_at,
                kind="protocol-message",
                status="emitted",
                actor_kind="protocol",
                actor_id="mcp-client",
                data={"direction": "request", "method": "tools/call", "request_id": 3, "tool_name": "synthetic_echo"},
                parent_event_id=root_event,
            )
            http_status, response = post_json(endpoint, call_request)
            if http_status != 200 or response is None:
                failures.append(
                    {
                        "code": "tools_call_failed",
                        "message": "tools/call did not return HTTP 200",
                        "class": "protocol",
                    }
                )
                raise SessionFailure("tools_call_failed")
            parsed_call = parse_mcp_jsonrpc_response(response)
            if parsed_call["kind"] != "result":
                failures.append(
                    {
                        "code": "tools_call_error",
                        "message": "tools/call returned a JSON-RPC error",
                        "class": "protocol",
                    }
                )
                raise SessionFailure("tools_call_error")
            event(
                events,
                timestamp=created_at,
                kind="protocol-message",
                status="observed",
                actor_kind="protocol",
                actor_id="mcp-server",
                data={"direction": "response", "method": "tools/call", "request_id": 3, "is_error": False},
                parent_event_id=call_event,
            )
    except MCPProtocolError:
        failures.append(
            {
                "code": "protocol_parse_failed",
                "message": "MCP response violated the declared parser contract",
                "class": "protocol",
            }
        )
        status = "failure"
    except SessionFailure:
        status = "failure"
    else:
        status = "success"

    event(
        events,
        timestamp=created_at,
        kind="run-end",
        status="emitted" if status == "success" else "failed",
        actor_kind="runner",
        actor_id="github-hosted-runner",
        data={"outcome": status, "messages_sent": messages_sent, "recovery_attempts": recovery_attempts},
        parent_event_id=root_event,
    )
    write_evidence(
        output_dir,
        run_id=run_id,
        status=status,
        failures=failures,
        messages_sent=messages_sent,
        recovery_attempts=recovery_attempts,
        events=events,
        created_at=created_at,
    )
    if status != "success":
        print("MCP hosted session did not satisfy its declared lifecycle", file=sys.stderr)
        return 1
    print(f"MCP hosted session passed: {messages_sent} messages, {recovery_attempts} recovery attempt(s)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--max-retries", type=int, default=1)
    args = parser.parse_args()
    if args.max_retries < 0:
        parser.error("--max-retries must not be negative")
    return run_session(args.output_dir, args.max_retries)


if __name__ == "__main__":
    raise SystemExit(main())
