"""Opt-in provider-neutral HTTP/JSON adapter extension.

The core benchmark contracts do not require HTTP. This adapter is a replaceable
extension for services that expose an HTTP/JSON boundary. Request and response
transforms are explicit callables so the adapter does not assume Ollama,
OpenAI, REST, GraphQL, a vendor schema, or any particular hosted service.

Network execution and credential use are disabled by design. Public adapter
configuration must not contain credentials; an independently authorized
deployment wrapper may provide protected headers outside this module.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import re
import socket
from numbers import Real
from typing import Any, Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlparse
from urllib.request import Request, urlopen

from .adapter_contract import (
    AdapterDescriptor,
    RunRequest,
    RunResult,
    RunStatus,
    validate_request,
)
from .provenance import find_secret_paths


RequestBuilder = Callable[[RunRequest], Any]
ResponseParser = Callable[[Any], Any]


def _default_request_builder(request: RunRequest) -> dict[str, Any]:
    return {
        "run_id": request.run_id,
        "manifest": request.manifest,
        "task": request.task,
    }


def _identity_response_parser(response: Any) -> Any:
    return response


@dataclass(frozen=True)
class HttpJsonConfig:
    """Explicit HTTP/JSON policy with no credential fields."""

    endpoint_url: str
    subject: Mapping[str, Any] = field(default_factory=dict)
    adapter_id: str = "http-json.json"
    adapter_revision: str = "r1"
    method: str = "POST"
    headers: Mapping[str, str] = field(
        default_factory=lambda: {"Content-Type": "application/json"}
    )
    request_builder: RequestBuilder = _default_request_builder
    response_parser: ResponseParser = _identity_response_parser
    timeout_seconds: float = 30.0
    max_response_bytes: int = 1_048_576
    max_request_bytes: int = 1_048_576
    allow_network: bool = False


class HttpJsonAdapter:
    """Run one explicit HTTP/JSON request without credential lookup."""

    def __init__(self, config: HttpJsonConfig) -> None:
        self.config = config
        self._prepared_payload: bytes | None = None
        self._validate_config()

    def _validate_config(self) -> None:
        parsed = urlparse(self.config.endpoint_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("endpoint_url must be an absolute http or https URL")
        if parsed.username or parsed.password:
            raise ValueError("endpoint_url must not contain userinfo")
        for key, _value in parse_qsl(parsed.query, keep_blank_values=True):
            if find_secret_paths({key: "redacted"}) or _credential_like_name(key):
                raise ValueError("credential-like endpoint query fields are not permitted")

        if not isinstance(self.config.subject, Mapping):
            raise ValueError("subject must be a mapping")
        if find_secret_paths({"subject": self.config.subject}):
            raise ValueError("credential-like subject fields are not permitted")
        if not isinstance(self.config.adapter_id, str) or not self.config.adapter_id.strip():
            raise ValueError("adapter_id must be a nonempty string")
        if not isinstance(self.config.adapter_revision, str) or not self.config.adapter_revision.strip():
            raise ValueError("adapter_revision must be a nonempty string")
        if not isinstance(self.config.method, str) or not self.config.method.strip():
            raise ValueError("method must be a nonempty string")
        if not isinstance(self.config.headers, Mapping) or any(
            not isinstance(key, str) or not isinstance(value, str)
            for key, value in self.config.headers.items()
        ):
            raise ValueError("headers must map strings to strings")
        if find_secret_paths({"headers": self.config.headers}) or any(
            _credential_like_name(key) for key in self.config.headers
        ):
            raise ValueError("credential-like headers are not permitted")
        if not callable(self.config.request_builder) or not callable(
            self.config.response_parser
        ):
            raise ValueError("request_builder and response_parser must be callable")
        if (
            isinstance(self.config.timeout_seconds, bool)
            or not isinstance(self.config.timeout_seconds, Real)
            or self.config.timeout_seconds <= 0
        ):
            raise ValueError("timeout_seconds must be a positive number")
        for name, value in (
            ("max_response_bytes", self.config.max_response_bytes),
            ("max_request_bytes", self.config.max_request_bytes),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        if not isinstance(self.config.allow_network, bool):
            raise ValueError("allow_network must be boolean")

    def discover(self) -> AdapterDescriptor:
        return AdapterDescriptor(
            adapter_id=self.config.adapter_id,
            adapter_revision=self.config.adapter_revision,
            transport_family="http-json",
            capabilities=("structured-json-http",),
            request_contract="explicit JSON request builder over HTTP",
            response_contract="explicit JSON response parser over HTTP",
            execution_policy={
                "network": "explicit opt-in",
                "credential_lookup": False,
                "credential_fields_in_public_config": False,
                "timeout_enforced": True,
                "response_limit_enforced": True,
                "raw_output_retention": False,
            },
            provenance={
                "source": "agent-conformance-lab",
                "source_revision": self.config.adapter_revision,
                "maintenance_status": "open-source-replaceable-adapter",
            },
            replacement={
                "offline_fallback": "local-process.json",
                "compatible_adapter": "any adapter implementing BenchmarkAdapter",
                "exit_test": "remove HTTP extension without changing core contracts",
            },
        )

    def prepare(self, request: RunRequest) -> None:
        request_errors = validate_request(request)
        if request_errors:
            raise ValueError("request contract invalid")
        secret_paths = find_secret_paths(
            {"manifest": request.manifest, "task": request.task}
        )
        if secret_paths:
            raise ValueError("credential-like request fields are not permitted")
        try:
            body = self.config.request_builder(request)
            if find_secret_paths({"body": body}):
                raise ValueError("credential-like request fields are not permitted")
            payload = json.dumps(
                body,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
            if len(payload) > self.config.max_request_bytes:
                raise ValueError("request_limit_exceeded")
            self._prepared_payload = payload
        except ValueError:
            raise
        except (TypeError, json.JSONDecodeError):
            raise ValueError("request body must be JSON-serializable") from None

    def execute(self, request: RunRequest) -> RunResult:
        if self._prepared_payload is None:
            raise RuntimeError("prepare must complete before execute")

        if not self.config.allow_network:
            return self._result(
                request,
                RunStatus.FAILED,
                failures=({"kind": "network_disabled", "phase": "execute"},),
            )

        timeout = (
            request.timeout_seconds
            if request.timeout_seconds is not None
            else self.config.timeout_seconds
        )
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, Real)
            or timeout <= 0
        ):
            return self._result(
                request,
                RunStatus.INVALIDATED,
                failures=({"kind": "invalid_timeout", "phase": "execute"},),
            )

        try:
            response = urlopen(
                Request(
                    self.config.endpoint_url,
                    data=self._prepared_payload,
                    headers=dict(self.config.headers),
                    method=self.config.method.upper(),
                ),
                timeout=float(timeout),
            )
            with response:
                http_status = getattr(response, "status", None)
                raw = response.read(self.config.max_response_bytes + 1)
        except HTTPError as error:
            return self._result(
                request,
                RunStatus.FAILED,
                failures=(
                    {
                        "kind": "http_status",
                        "phase": "execute",
                        "http_status": getattr(error, "code", None),
                    },
                ),
            )
        except (TimeoutError, socket.timeout):
            return self._result(
                request,
                RunStatus.TIMED_OUT,
                failures=({"kind": "network_timeout", "phase": "execute"},),
            )
        except URLError as error:
            if isinstance(getattr(error, "reason", None), (TimeoutError, socket.timeout)):
                return self._result(
                    request,
                    RunStatus.TIMED_OUT,
                    failures=({"kind": "network_timeout", "phase": "execute"},),
                )
            return self._result(
                request,
                RunStatus.FAILED,
                failures=(
                    {
                        "kind": "network_error",
                        "phase": "execute",
                        "exception_type": type(error).__name__,
                    },
                ),
            )
        except OSError as error:
            return self._result(
                request,
                RunStatus.FAILED,
                failures=(
                    {
                        "kind": "network_error",
                        "phase": "execute",
                        "exception_type": type(error).__name__,
                    },
                ),
            )

        receipts = {
            "endpoint_sha256": _sha256_text(self.config.endpoint_url),
            "http_status": http_status,
            "response_sha256": _sha256_bytes(raw),
            "response_bytes": len(raw),
            "timeout_seconds": float(timeout),
        }
        if isinstance(http_status, int) and not 200 <= http_status < 300:
            return self._result(
                request,
                RunStatus.FAILED,
                failures=(
                    {
                        "kind": "http_status",
                        "phase": "execute",
                        "http_status": http_status,
                    },
                ),
                receipts=receipts,
            )
        if len(raw) > self.config.max_response_bytes:
            return self._result(
                request,
                RunStatus.FAILED,
                failures=({"kind": "response_limit_exceeded", "phase": "collect"},),
                receipts=receipts,
            )

        try:
            parsed = json.loads(raw.decode("utf-8"))
            observation = self.config.response_parser(parsed)
        except (UnicodeDecodeError, json.JSONDecodeError):
            return self._result(
                request,
                RunStatus.FAILED,
                failures=({"kind": "malformed_output", "phase": "collect"},),
                receipts=receipts,
                output_reference=_output_reference(raw),
            )
        except Exception as error:
            return self._result(
                request,
                RunStatus.FAILED,
                failures=(
                    {
                        "kind": "response_parser_failed",
                        "phase": "collect",
                        "exception_type": type(error).__name__,
                    },
                ),
                receipts=receipts,
                output_reference=_output_reference(raw),
            )

        status = RunStatus.COMPLETED
        if isinstance(observation, Mapping) and "status" in observation:
            declared_status = observation["status"]
            if not isinstance(declared_status, str) or declared_status not in {
                item.value for item in RunStatus
            }:
                return self._result(
                    request,
                    RunStatus.FAILED,
                    failures=({"kind": "unsupported_output_status", "phase": "collect"},),
                    receipts=receipts,
                    output_reference=_output_reference(raw),
                )
            status = RunStatus(declared_status)

        return self._result(
            request,
            status,
            receipts=receipts,
            output_reference=_output_reference(raw),
            observation=observation,
        )

    def collect(self, result: RunResult) -> RunResult:
        return result

    def close(self) -> None:
        self._prepared_payload = None

    def _result(
        self,
        request: RunRequest,
        status: RunStatus,
        *,
        failures: tuple[Mapping[str, Any], ...] = (),
        receipts: Mapping[str, Any] | None = None,
        output_reference: str | None = None,
        observation: Any = None,
    ) -> RunResult:
        return RunResult(
            run_id=request.run_id,
            adapter_id=self.config.adapter_id,
            adapter_revision=self.config.adapter_revision,
            status=status,
            subject=dict(self.config.subject),
            observation=observation,
            failures=failures,
            receipts=dict(receipts or {}),
            output_reference=output_reference,
        )


def _credential_like_name(value: str) -> bool:
    normalized = re.sub(r"[^a-z0-9]", "", value.lower())
    markers = ("secret", "token", "password", "credential", "apikey", "authorization", "cookie", "privatekey", "sessionid")
    return any(marker in normalized for marker in markers)


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _sha256_text(value: str) -> str:
    return _sha256_bytes(value.encode("utf-8"))


def _output_reference(value: bytes) -> str:
    return f"sha256:{_sha256_bytes(value)}"
