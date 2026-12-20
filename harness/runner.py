"""Provider-neutral lifecycle orchestration for benchmark adapters.

The runner performs validation and lifecycle coordination only. It does not
make network requests, load models, look up credentials, enforce wall-clock
timeouts, or calculate scores. Adapters own those concrete concerns and must
declare them through the neutral contract.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from .adapter_contract import (
    AdapterDescriptor,
    BenchmarkAdapter,
    RunRequest,
    RunResult,
    RunStatus,
    validate_descriptor,
    validate_request,
    validate_result,
)

_UNKNOWN_ADAPTER = "unidentified"
_UNKNOWN_REVISION = "unresolved"
_UNKNOWN_RUN = "unidentified-run"


def _failure(kind: str, phase: str, **details: Any) -> dict[str, Any]:
    return {"kind": kind, "phase": phase, **details}


def _new_result(
    request: Any,
    status: RunStatus,
    descriptor: AdapterDescriptor | None = None,
    failures: tuple[dict[str, Any], ...] = (),
) -> RunResult:
    run_id = (
        request.run_id
        if isinstance(request, RunRequest) and isinstance(request.run_id, str)
        else _UNKNOWN_RUN
    )
    return RunResult(
        run_id=run_id,
        adapter_id=descriptor.adapter_id if descriptor else _UNKNOWN_ADAPTER,
        adapter_revision=descriptor.adapter_revision if descriptor else _UNKNOWN_REVISION,
        status=status,
        failures=failures,
    )


def _exception_failure(phase: str, error: Exception) -> dict[str, Any]:
    # Do not copy exception text into a public result: adapters may receive
    # endpoint, credential, or private-data details in their exception messages.
    return _failure(
        "adapter_exception",
        phase,
        exception_type=type(error).__name__,
    )


def _result_identity_errors(
    result: RunResult,
    request: RunRequest,
    descriptor: AdapterDescriptor,
) -> list[str]:
    errors = validate_result(result)
    if isinstance(request, RunRequest) and result.run_id != request.run_id:
        errors.append("result run_id does not match request")
    if result.adapter_id != descriptor.adapter_id:
        errors.append("result adapter_id does not match descriptor")
    if result.adapter_revision != descriptor.adapter_revision:
        errors.append("result adapter_revision does not match descriptor")
    return errors


def _invalidated(result: RunResult, errors: list[str]) -> RunResult:
    existing = result.failures if isinstance(result.failures, (tuple, list)) else ()
    failures = tuple(existing) + (
        _failure("contract_violation", "result", errors=tuple(errors)),
    )
    return replace(result, status=RunStatus.INVALIDATED, failures=failures)


def _run_lifecycle(
    adapter: BenchmarkAdapter,
    request: Any,
) -> tuple[RunResult, AdapterDescriptor | None]:
    descriptor: AdapterDescriptor | None = None

    try:
        descriptor = adapter.discover()
    except Exception as error:
        return (
            _new_result(
                request,
                RunStatus.FAILED,
                failures=(_exception_failure("discover", error),),
            ),
            descriptor,
        )

    descriptor_errors = validate_descriptor(descriptor)
    if descriptor_errors:
        return (
            _new_result(
                request,
                RunStatus.INVALIDATED,
                descriptor if isinstance(descriptor, AdapterDescriptor) else None,
                (_failure("contract_violation", "discover", errors=tuple(descriptor_errors)),),
            ),
            descriptor if isinstance(descriptor, AdapterDescriptor) else None,
        )

    request_errors = validate_request(request)
    if request_errors:
        return (
            _new_result(
                request,
                RunStatus.INVALIDATED,
                descriptor,
                (_failure("invalid_request", "prepare", errors=tuple(request_errors)),),
            ),
            descriptor,
        )

    if request.cancellation_requested:
        return _new_result(request, RunStatus.CANCELLED, descriptor), descriptor

    try:
        adapter.prepare(request)
    except Exception as error:
        return (
            _new_result(
                request,
                RunStatus.FAILED,
                descriptor,
                (_exception_failure("prepare", error),),
            ),
            descriptor,
        )

    if request.cancellation_requested:
        return _new_result(request, RunStatus.CANCELLED, descriptor), descriptor

    try:
        executed = adapter.execute(request)
    except Exception as error:
        return (
            _new_result(
                request,
                RunStatus.FAILED,
                descriptor,
                (_exception_failure("execute", error),),
            ),
            descriptor,
        )

    if not isinstance(executed, RunResult):
        return (
            _new_result(
                request,
                RunStatus.INVALIDATED,
                descriptor,
                (
                    _failure(
                        "contract_violation",
                        "execute",
                        errors=("execute must return RunResult",),
                    ),
                ),
            ),
            descriptor,
        )

    identity_errors = _result_identity_errors(executed, request, descriptor)
    if identity_errors:
        return _invalidated(executed, identity_errors), descriptor

    try:
        collected = adapter.collect(executed)
    except Exception as error:
        existing = executed.failures if isinstance(executed.failures, (tuple, list)) else ()
        return (
            replace(
                executed,
                status=RunStatus.FAILED,
                failures=tuple(existing) + (_exception_failure("collect", error),),
            ),
            descriptor,
        )

    if not isinstance(collected, RunResult):
        return _invalidated(executed, ["collect must return RunResult"]), descriptor

    identity_errors = _result_identity_errors(collected, request, descriptor)
    if identity_errors:
        return _invalidated(collected, identity_errors), descriptor

    return collected, descriptor


def run(adapter: BenchmarkAdapter, request: RunRequest) -> RunResult:
    """Run one bounded adapter lifecycle and return a neutral result.

    The adapter remains responsible for concrete execution policy, including
    network access, process management, model loading, and enforcement of any
    declared timeout. This function always attempts close and converts
    lifecycle exceptions into explicit non-success results.
    """

    descriptor: AdapterDescriptor | None = None
    try:
        outcome, descriptor = _run_lifecycle(adapter, request)
    except Exception as error:
        outcome = _new_result(
            request,
            RunStatus.FAILED,
            descriptor,
            (_exception_failure("runner", error),),
        )

    try:
        adapter.close()
    except Exception as error:
        existing = outcome.failures if isinstance(outcome.failures, (tuple, list)) else ()
        outcome = replace(
            outcome,
            status=RunStatus.FAILED,
            failures=tuple(existing) + (_exception_failure("close", error),),
        )

    return outcome
