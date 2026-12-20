from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import time
import unittest

from harness.adapter_contract import RunRequest, RunStatus
from harness.http_json_adapter import HttpJsonAdapter, HttpJsonConfig
from harness.qualification_manifest import (
    validate_descriptor_match,
    validate_qualification_manifest,
)
from harness.runner import run


QUALIFICATION = (
    Path(__file__).resolve().parents[1]
    / "adapters"
    / "http-json-v1"
    / "qualification.json"
)


def request(*, timeout_seconds: float | None = None) -> RunRequest:
    return RunRequest(
        run_id="run-1",
        manifest={"benchmark_id": "b", "benchmark_revision": "r1"},
        task={"task_id": "t", "input": {"value": "x"}},
        timeout_seconds=timeout_seconds,
    )


@contextmanager
def mock_server(
    body: bytes,
    *,
    status: int = 200,
    delay_seconds: float = 0,
):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            self.server.received_body = self.rfile.read(length)
            if delay_seconds:
                time.sleep(delay_seconds)
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionAbortedError):
                pass

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server, f"http://127.0.0.1:{server.server_port}/invoke"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


class HttpJsonAdapterTests(unittest.TestCase):
    def test_qualification_manifest_matches_descriptor_without_network(self) -> None:
        value = json.loads(QUALIFICATION.read_text(encoding="utf-8"))
        adapter = HttpJsonAdapter(
            HttpJsonConfig("http://127.0.0.1:1/invoke")
        )

        self.assertEqual(validate_qualification_manifest(value), [])
        self.assertEqual(validate_descriptor_match(value, adapter.discover()), [])

    def test_network_is_disabled_by_default(self) -> None:
        adapter = HttpJsonAdapter(
            HttpJsonConfig("http://127.0.0.1:1/invoke")
        )
        result = run(adapter, request())

        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(result.failures[0]["kind"], "network_disabled")

    def test_success_exposes_parsed_observation_and_sanitized_receipts(self) -> None:
        with mock_server(b'{"answer":"ok"}') as (server, endpoint):
            adapter = HttpJsonAdapter(
                HttpJsonConfig(
                    endpoint,
                    subject={"model_id": "mock-http", "model_revision": "r1"},
                    allow_network=True,
                )
            )
            result = run(adapter, request())

        self.assertEqual(result.status, RunStatus.COMPLETED)
        self.assertEqual(result.observation, {"answer": "ok"})
        self.assertIn("endpoint_sha256", result.receipts)
        self.assertNotIn(endpoint, str(result.receipts))
        self.assertNotIn("apiKey", str(result.receipts))
        self.assertEqual(
            json.loads(server.received_body.decode("utf-8"))["task"]["task_id"],
            "t",
        )

    def test_response_parser_supports_concrete_schema_without_core_change(self) -> None:
        with mock_server(b'{"data":{"answer":"ok"}}') as (_server, endpoint):
            adapter = HttpJsonAdapter(
                HttpJsonConfig(
                    endpoint,
                    allow_network=True,
                    response_parser=lambda value: value["data"],
                )
            )
            result = run(adapter, request())

        self.assertEqual(result.status, RunStatus.COMPLETED)
        self.assertEqual(result.observation, {"answer": "ok"})

    def test_non_success_http_status_is_failed(self) -> None:
        with mock_server(b'{"error":"no"}', status=503) as (_server, endpoint):
            result = run(
                HttpJsonAdapter(
                    HttpJsonConfig(endpoint, allow_network=True)
                ),
                request(),
            )

        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(result.failures[0]["kind"], "http_status")

    def test_malformed_response_is_failed_without_body_disclosure(self) -> None:
        with mock_server(b"not-json") as (_server, endpoint):
            result = run(
                HttpJsonAdapter(
                    HttpJsonConfig(endpoint, allow_network=True)
                ),
                request(),
            )

        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(result.failures[0]["kind"], "malformed_output")
        self.assertNotIn("not-json", str(result.failures))
        self.assertNotIn("not-json", str(result.receipts))

    def test_response_limit_is_enforced(self) -> None:
        with mock_server(b'{"large":"' + b"x" * 64 + b'"}') as (_server, endpoint):
            result = run(
                HttpJsonAdapter(
                    HttpJsonConfig(
                        endpoint,
                        allow_network=True,
                        max_response_bytes=16,
                    )
                ),
                request(),
            )

        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(result.failures[0]["kind"], "response_limit_exceeded")

    def test_timeout_is_preserved(self) -> None:
        with mock_server(b'{"answer":"late"}', delay_seconds=0.2) as (_server, endpoint):
            result = run(
                HttpJsonAdapter(
                    HttpJsonConfig(
                        endpoint,
                        allow_network=True,
                        timeout_seconds=0.03,
                    )
                ),
                request(),
            )

        self.assertEqual(result.status, RunStatus.TIMED_OUT)

    def test_credential_like_headers_and_query_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            HttpJsonAdapter(
                HttpJsonConfig(
                    "http://127.0.0.1:1/invoke?access_token=bad"
                )
            )
        with self.assertRaises(ValueError):
            HttpJsonAdapter(
                HttpJsonConfig(
                    "http://127.0.0.1:1/invoke",
                    headers={"X-API-Key": "bad"},
                )
            )

    def test_credential_like_request_body_is_rejected(self) -> None:
        adapter = HttpJsonAdapter(
            HttpJsonConfig(
                "http://127.0.0.1:1/invoke",
                request_builder=lambda _request: {"apiKey": "bad"},
            )
        )
        with self.assertRaises(ValueError):
            adapter.prepare(request())

    def test_request_limit_is_enforced(self) -> None:
        with self.assertRaises(ValueError):
            adapter = HttpJsonAdapter(
                HttpJsonConfig(
                    "http://127.0.0.1:1/invoke",
                    max_request_bytes=8,
                )
            )
            adapter.prepare(request())


if __name__ == "__main__":
    unittest.main()
