"""Opt-in local subprocess adapter with a provider-neutral JSON boundary.

This module is a replaceable transport adapter. It does not identify a model,
provider, API, protocol family, or hosting service. Execution is disabled by
default and must be explicitly enabled by the caller.

The process receives one UTF-8 JSON object on stdin containing the run ID,
manifest, and task. It may emit one UTF-8 JSON value on stdout. A successful
process may optionally emit a supported lifecycle status in a top-level
`status` field; raw stdout and stderr are never copied into RunResult.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
from numbers import Real
import subprocess
from typing import Any, Mapping, Sequence

from .adapter_contract import (
    AdapterDescriptor,
    RunRequest,
    RunResult,
    RunStatus,
    validate_request,
)
from .provenance import find_secret_paths


@dataclass(frozen=True)
class LocalProcessConfig:
    """Explicit process policy.

    `command` is an argv sequence, never a shell string. `environment` is
    an explicit replacement environment; the parent environment is not
    inherited. The adapter cannot execute until `allow_execution` is true.
    """

    command: tuple[str, ...]
    adapter_id: str = "local-process.json"
    adapter_revision: str = "r1"
    subject: Mapping[str, Any] = field(default_factory=dict)
    working_directory: str | None = None
    environment: Mapping[str, str] = field(default_factory=dict)
    timeout_seconds: float = 30.0
    max_stdout_bytes: int = 1_048_576
    max_stderr_bytes: int = 65_536
    allow_execution: bool = False


class LocalProcessAdapter:
    """Run one explicitly configured local process without shell evaluation."""

    def __init__(self, config: LocalProcessConfig) -> None:
        self.config = config
        self._prepared_payload: bytes | None = None
        self._validate_config()

    def _validate_config(self) -> None:
        if not isinstance(self.config.command, (tuple, list)) or not self.config.command or any(
            not isinstance(item, str) or not item.strip() for item in self.config.command
        ):
            raise ValueError("command must be a nonempty argv sequence")
        if not isinstance(self.config.adapter_id, str) or not self.config.adapter_id.strip():
            raise ValueError("adapter_id must be a nonempty string")
        if not isinstance(self.config.adapter_revision, str) or not self.config.adapter_revision.strip():
            raise ValueError("adapter_revision must be a nonempty string")
        if not isinstance(self.config.subject, Mapping):
            raise ValueError("subject must be a mapping")
        if find_secret_paths({"subject": self.config.subject}):
            raise ValueError("credential-like subject fields are not permitted")
        if self.config.working_directory is not None and not isinstance(
            self.config.working_directory, str
        ):
            raise ValueError("working_directory must be a string or null")
        if not isinstance(self.config.environment, Mapping) or any(
            not isinstance(key, str) or not isinstance(value, str)
            for key, value in self.config.environment.items()
        ):
            raise ValueError("environment must map strings to strings")
        if find_secret_paths({"environment": self.config.environment}):
            raise ValueError("credential-like environment names are not permitted")
        if (
            isinstance(self.config.timeout_seconds, bool)
            or not isinstance(self.config.timeout_seconds, Real)
            or self.config.timeout_seconds <= 0
        ):
            raise ValueError("timeout_seconds must be a positive number")
        for name, value in (
            ("max_stdout_bytes", self.config.max_stdout_bytes),
            ("max_stderr_bytes", self.config.max_stderr_bytes),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        if not isinstance(self.config.allow_execution, bool):
            raise ValueError("allow_execution must be boolean")

    def discover(self) -> AdapterDescriptor:
        return AdapterDescriptor(
            adapter_id=self.config.adapter_id,
            adapter_revision=self.config.adapter_revision,
            transport_family="local-process",
            capabilities=("structured-json-stdin", "structured-json-stdout"),
            request_contract="one UTF-8 JSON object on stdin: run_id, manifest, task",
            response_contract=(
                "one UTF-8 JSON value on stdout; optional top-level status uses "
                "the shared RunStatus vocabulary"
            ),
            execution_policy={
                "shell": False,
                "environment": "explicit-replacement",
                "credential_lookup": False,
                "execution_default": "disabled",
                "timeout_enforced": True,
                "direct_child_termination_on_timeout": True,
                "raw_output_retention": False,
            },
            provenance={
                "source": "agent-conformance-lab",
                "source_revision": self.config.adapter_revision,
                "maintenance_status": "open-source-replaceable-adapter",
            },
            replacement={
                "offline_fallback": "synthetic-adapter",
                "compatible_adapter": "any adapter implementing BenchmarkAdapter",
                "exit_test": "remove adapter without changing benchmark contracts",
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
            payload = json.dumps(
                {
                    "run_id": request.run_id,
                    "manifest": request.manifest,
                    "task": request.task,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
        except (TypeError, ValueError):
            raise ValueError("request must be JSON-serializable") from None
        self._prepared_payload = payload.encode("utf-8")

    def execute(self, request: RunRequest) -> RunResult:
        if self._prepared_payload is None:
            raise RuntimeError("prepare must complete before execute")

        if not self.config.allow_execution:
            return self._result(
                request,
                RunStatus.FAILED,
                failures=({"kind": "execution_disabled", "phase": "execute"},),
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
            process = subprocess.Popen(
                self.config.command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=self.config.working_directory,
                env=dict(self.config.environment),
                shell=False,
            )
        except OSError as error:
            return self._result(
                request,
                RunStatus.FAILED,
                failures=(
                    {
                        "kind": "process_start_failed",
                        "phase": "execute",
                        "exception_type": type(error).__name__,
                    },
                ),
            )

        try:
            stdout, stderr = process.communicate(
                input=self._prepared_payload,
                timeout=float(timeout),
            )
        except subprocess.TimeoutExpired:
            process.kill()
            stdout, stderr = process.communicate()
            return self._result(
                request,
                RunStatus.TIMED_OUT,
                receipts=self._receipts(stdout, stderr, None, float(timeout)),
                output_reference=self._output_reference(stdout),
            )

        receipts = self._receipts(stdout, stderr, process.returncode, float(timeout))
        if len(stdout) > self.config.max_stdout_bytes:
            return self._result(
                request,
                RunStatus.FAILED,
                failures=({"kind": "stdout_limit_exceeded", "phase": "collect"},),
                receipts=receipts,
            )
        if len(stderr) > self.config.max_stderr_bytes:
            return self._result(
                request,
                RunStatus.FAILED,
                failures=({"kind": "stderr_limit_exceeded", "phase": "collect"},),
                receipts=receipts,
            )
        if process.returncode != 0:
            return self._result(
                request,
                RunStatus.FAILED,
                failures=(
                    {
                        "kind": "process_exit",
                        "phase": "execute",
                        "exit_code": process.returncode,
                    },
                ),
                receipts=receipts,
                output_reference=self._output_reference(stdout),
            )

        try:
            response = json.loads(stdout.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return self._result(
                request,
                RunStatus.FAILED,
                failures=({"kind": "malformed_output", "phase": "collect"},),
                receipts=receipts,
                output_reference=self._output_reference(stdout),
            )

        status = RunStatus.COMPLETED
        if isinstance(response, Mapping) and "status" in response:
            declared_status = response["status"]
            if not isinstance(declared_status, str) or declared_status not in {
                item.value for item in RunStatus
            }:
                return self._result(
                    request,
                    RunStatus.FAILED,
                    failures=({"kind": "unsupported_output_status", "phase": "collect"},),
                    receipts=receipts,
                    output_reference=self._output_reference(stdout),
                )
            status = RunStatus(declared_status)

        return self._result(
            request,
            status,
            receipts=receipts,
            output_reference=self._output_reference(stdout),
            observation=response,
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
        failures: Sequence[Mapping[str, Any]] = (),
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
            failures=tuple(failures),
            receipts=dict(receipts or {}),
            output_reference=output_reference,
        )

    def _receipts(
        self,
        stdout: bytes,
        stderr: bytes,
        exit_code: int | None,
        timeout: float,
    ) -> dict[str, Any]:
        return {
            "command_sha256": _sha256_json(list(self.config.command)),
            "stdout_sha256": _sha256_bytes(stdout),
            "stderr_sha256": _sha256_bytes(stderr),
            "stdout_bytes": len(stdout),
            "stderr_bytes": len(stderr),
            "exit_code": exit_code,
            "timeout_seconds": timeout,
        }

    @staticmethod
    def _output_reference(stdout: bytes) -> str | None:
        return f"sha256:{_sha256_bytes(stdout)}" if stdout else None


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _sha256_json(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return _sha256_bytes(encoded)
