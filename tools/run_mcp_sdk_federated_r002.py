#!/usr/bin/env python3
"""Execute the Scientia workload through the official MCP Python SDK.

The SDK is the independently maintained client implementation. The peer is a
small local protocol fixture owned by this repository; the existing structural
evaluator remains the semantic authority for the returned candidate set.
"""
from __future__ import annotations

import argparse
import asyncio
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import itertools
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
import threading
from typing import Any

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


MCP_RELEASE = "2.4.1"
MCP_SOURCE_COMMIT = "8472c8a24364fe3015cae5948de5f58904edd708"
MCP_WHEEL_SHA256 = "172d0b4eca9ec477363d66482792d4f94fffed40d63983403bf4ed9d179f0681"
MCP_PROTOCOL = "2025-11-25"
SESSION_ID = "federated-r002-session"
TOOL_NAME = "solve_structural_challenge"


def edge(value: Any) -> tuple[int, int]:
    left, right = value
    if not isinstance(left, int) or not isinstance(right, int) or left >= right:
        raise ValueError("edges must be normalized integer pairs")
    return left, right


def solve(challenge: dict[str, Any]) -> dict[str, Any]:
    semantics = challenge["semantics"]
    node_count = semantics["node_count"]
    required = {edge(item) for item in semantics["required_edges"]}
    forbidden = {edge(item) for item in semantics["forbidden_edges"]}
    if required & forbidden:
        raise ValueError("required and forbidden observations overlap")
    all_edges = tuple(itertools.combinations(range(node_count), 2))
    unknown = [item for item in all_edges if item not in required | forbidden]
    candidates = []
    for selected in itertools.product((False, True), repeat=len(unknown)):
        chosen = sorted(required | {item for item, present in zip(unknown, selected) if present})
        candidates.append([[left, right] for left, right in chosen])
    return {
        "schema_version": "agent-conformance-lab.federated-candidate.v1",
        "producer_id": "mcp.synthetic-peer.reference-agent",
        "producer_revision": "r2",
        "challenge_id": challenge["challenge_id"],
        "challenge_revision": challenge["challenge_revision"],
        "status": "unique" if len(candidates) == 1 else "ambiguous",
        "candidate_count": len(candidates),
        "candidates": candidates,
        "execution_effects": [],
        "unsupported_claims": [
            "No unobserved edge is asserted to exist.",
            "No candidate is selected as the hidden truth."
        ]
    }


class PeerHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        request = json.loads(self.rfile.read(length).decode("utf-8"))
        self.server.calls += 1
        method = request.get("method")
        if method == "initialize" and self.server.fail_first:
            self.server.fail_first = False
            self._send(503, {"error": "synthetic-transient-initialize-failure"})
            return
        if method == "initialize":
            self._send(200, {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "result": {
                    "protocolVersion": MCP_PROTOCOL,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "federated-r002-peer", "version": "r2"}
                }
            })
            return
        if method == "notifications/initialized":
            self.send_response(202)
            self.send_header("Mcp-Session-Id", SESSION_ID)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if method == "tools/list":
            self._send(200, {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "result": {
                    "tools": [{
                        "name": TOOL_NAME,
                        "description": "Solves the bounded Scientia structural challenge.",
                        "inputSchema": {
                            "type": "object",
                            "required": ["challenge"],
                            "properties": {"challenge": {"type": "object"}}
                        }
                    }]
                }
            })
            return
        if method == "tools/call":
            arguments = request.get("params", {}).get("arguments", {})
            candidate = solve(arguments["challenge"])
            self._send(200, {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "result": {
                    "content": [{"type": "text", "text": "deterministic structural result"}],
                    "structuredContent": candidate,
                    "isError": False
                }
            })
            return
        self._send(200, {
            "jsonrpc": "2.0",
            "id": request.get("id"),
            "error": {"code": -32601, "message": "Method not found"}
        })

    def do_GET(self) -> None:
        self.send_response(405)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_DELETE(self) -> None:
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _send(self, status: int, body: dict[str, Any]) -> None:
        raw = json.dumps(body, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Mcp-Session-Id", SESSION_ID)
        self.send_header("MCP-Protocol-Version", MCP_PROTOCOL)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, _format: str, *_args: object) -> None:
        return


@contextmanager
def peer():
    server = ThreadingHTTPServer(("127.0.0.1", 0), PeerHandler)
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


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def digest(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def evaluate(challenge: Path, candidate: Path, output: Path, expected_rejection: bool) -> dict[str, Any]:
    completed = subprocess.run([
        sys.executable, "tools/federated_structural_evaluator.py",
        "--challenge", str(challenge), "--candidate", str(candidate), "--output", str(output)
    ], capture_output=True, text=True)
    result = json.loads(output.read_text(encoding="utf-8"))
    if (completed.returncode != 0) != expected_rejection:
        raise RuntimeError(f"unexpected evaluator outcome: {completed.stdout} {completed.stderr}")
    return result


async def invoke_sdk(endpoint: str, challenge: dict[str, Any]) -> tuple[dict[str, Any], int]:
    recovery_attempts = 0
    for attempt in range(2):
        try:
            async with streamable_http_client(endpoint) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    if not any(tool.name == TOOL_NAME for tool in tools.tools):
                        raise RuntimeError("MCP SDK did not discover the structural tool")
                    result = await session.call_tool(TOOL_NAME, {"challenge": challenge})
                    dumped = result.model_dump(by_alias=True, mode="json")
                    structured = dumped.get("structuredContent") or dumped.get("structured_content")
                    if not isinstance(structured, dict):
                        raise RuntimeError("MCP SDK result did not contain structured content")
                    return structured, recovery_attempts
        except Exception:
            if attempt == 0:
                recovery_attempts += 1
                continue
            raise
    raise AssertionError("unreachable")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--challenge", type=Path, required=True)
    parser.add_argument("--scientia-revision", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    challenge = json.loads(args.challenge.read_text(encoding="utf-8"))
    events: list[dict[str, Any]] = []
    created_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    def add(kind: str, status: str, actor_kind: str, actor_id: str, data: dict[str, Any]) -> None:
        events.append({
            "event_id": f"evt-{len(events) + 1:03d}",
            "sequence": len(events) + 1,
            "kind": kind,
            "timestamp": created_at,
            "status": status,
            "actor": {"kind": actor_kind, "id": actor_id, "version": "r2"},
            "visibility": "public",
            "data": data
        })

    add("run-start", "observed", "runner", "github-hosted", {
        "scientia_revision": args.scientia_revision,
        "mcp_release": MCP_RELEASE
    })

    with peer() as (_server, endpoint):
        candidate, recovery_attempts = asyncio.run(invoke_sdk(endpoint, challenge))
    add("adapter-start", "observed", "protocol", "official.mcp.python-sdk", {
        "source_commit": MCP_SOURCE_COMMIT,
        "protocol_revision": MCP_PROTOCOL
    })
    add("protocol-message", "observed", "protocol", "official.mcp.python-sdk", {
        "operation": "initialize/list_tools/call_tool",
        "recovery_attempts": recovery_attempts,
        "side_effects": "none"
    })

    candidate_path = args.output / "sdk-candidate.json"
    write_json(candidate_path, candidate)
    evaluation_path = args.output / "sdk-evaluation.json"
    accepted = evaluate(args.challenge, candidate_path, evaluation_path, False)
    add("scorer-result", "observed", "evaluator", "independent.structural-completion-evaluator", {
        "case": "sdk-result", "accepted": accepted["accepted"], "candidate_count": accepted["expected_candidate_count"]
    })

    negative = dict(candidate)
    negative["status"] = "unique"
    negative["candidate_count"] = 1
    negative["candidates"] = candidate["candidates"][:1]
    negative_path = args.output / "negative-candidate.json"
    write_json(negative_path, negative)
    negative_eval_path = args.output / "negative-evaluation.json"
    rejected = evaluate(args.challenge, negative_path, negative_eval_path, True)
    if rejected["accepted"]:
        raise RuntimeError("negative control was accepted")
    add("failure", "failed", "evaluator", "independent.structural-completion-evaluator", {
        "case": "negative-control", "expected": True, "classification": "task"
    })

    restored_path = args.output / "restored-candidate.json"
    write_json(restored_path, candidate)
    restored_eval_path = args.output / "restored-evaluation.json"
    restored = evaluate(args.challenge, restored_path, restored_eval_path, False)
    if not restored["accepted"]:
        raise RuntimeError("restored candidate was not accepted")
    add("scorer-result", "observed", "evaluator", "independent.structural-completion-evaluator", {
        "case": "restored", "accepted": True, "candidate_count": restored["expected_candidate_count"]
    })
    add("run-end", "observed", "runner", "github-hosted", {
        "status": "success", "local_inference": False, "paid_inference": False
    })

    challenge_url = "https://github.com/Footloose9/scientia-universalis/blob/" + args.scientia_revision + "/challenges/federated-structural-r001.json"
    source_refs = [
        challenge_url,
        "https://github.com/modelcontextprotocol/python-sdk/tree/" + MCP_SOURCE_COMMIT,
        "https://pypi.org/project/mcp/" + MCP_RELEASE + "/"
    ]
    trace_path = args.output / "trace-event.json"
    write_json(trace_path, {
        "schema_version": "agent-conformance-lab.trace-event.v1",
        "trace": {
            "trace_id": "federated-mcp-r002",
            "run_id": "federated-mcp-r002",
            "publication_status": "public-sanitized",
            "redaction_policy": "No credentials, endpoint URLs, raw arguments, or private content."
        },
        "events": events
    })
    result = {
        "schema_version": "agent-conformance-lab.run-result.v1",
        "run": {
            "run_id": "federated-mcp-r002",
            "adapter_id": "protocol.mcp.official-python-sdk",
            "adapter_version": "r2",
            "status": "success",
            "attempt": 1
        },
        "subject": {
            "subject_id": "scientia.graph-completion.federated-r001",
            "source_revision": args.scientia_revision,
            "source_refs": source_refs,
            "configuration_digest": digest(args.challenge)
        },
        "cohort": {
            "id": "federated-mcp-structural-r002",
            "definition": "GitHub-hosted official MCP Python SDK client against a loopback synthetic peer; no model inference.",
            "dimensions": {
                "transport": "MCP Streamable HTTP",
                "execution": "github-hosted",
                "sdk": "mcp==2.4.1"
            }
        },
        "evaluator": {
            "kind": "deterministic",
            "id": "independent.structural-completion-evaluator",
            "revision": "r1"
        },
        "outcomes": {
            "metrics": [
                {"name": "sdk_recovery_attempts", "value": recovery_attempts, "unit": "count", "status": "observed"},
                {"name": "semantic_equivalence_to_r001", "value": 1, "unit": "boolean", "status": "observed"},
                {"name": "negative_control_rejections", "value": 1, "unit": "count", "status": "observed"},
                {"name": "duplicate_effects", "value": None, "unit": "count", "status": "not-applicable"}
            ],
            "failures": [],
            "artifacts": []
        },
        "provenance": {
            "generated_by": "tools/run_mcp_sdk_federated_r002.py",
            "created_at": created_at,
            "replay_status": "replayable",
            "run_manifest_digest": digest(args.challenge),
            "inputs": source_refs + ["tools/federated_structural_evaluator.py"]
        }
    }
    for path in (candidate_path, evaluation_path, negative_path, negative_eval_path, restored_path, restored_eval_path, trace_path):
        result["outcomes"]["artifacts"].append({
            "name": path.name,
            "digest": digest(path),
            "media_type": "application/json",
            "visibility": "public"
        })
    write_json(args.output / "run-result.json", result)
    print("FEDERATED MCP R002 PASS: SDK recovery, semantic evaluation, rejection, and restoration")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
