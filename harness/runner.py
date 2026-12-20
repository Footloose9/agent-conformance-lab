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
)

_UNKNOWN_ADAPTER = "unidentified"
_UNKNOWN_REVISION = "unresolved"


def _failure(kind: str, phase: str, **details: Any) -> dict[str, Any]:
    return {"kind": kind, "phase": phase, **details}


def _new_result(
    request: RunRequest,
    status: RunStatus,
    descriptor: AdapterDescriptor | None = None,
    failures: tuple[dict[str, Any], ...] = (),
) -> RunResult:
    return RunResult(
        run_id=request.run_id,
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
    errors: list[str] = []
    if result.run_id != request.run_id:
        errors.append("result run_id does not match request")
    if result.adapter_id != descriptor.adapter_id:
        errors.append("result adapter_id does not match descriptor")
    if result.adapter_revision != descriptor.adapter_revision:
        errors.append("result adapter_revision does not match descriptor")
    if not isinstance(result.status, RunStatus):
        errors.append("result status must be a RunStatus")
    return errors


def _invalidated(result: RunResult, errors: list[str]) -> RunResult:
    failures = tuple(result.failures) + (
        _failure("contract_violation", "result", errors=tuple(errors)),
    )
    return replace(result, status=RunStatus.INVALIDATED, failures=failures)


def run(adapter: BenchmarkAdapter, request: RunRequest) -> RunResult:
    """Run one bounded adapter lifecycle and return a neutral result.

    The adapter remains responsible for concrete execution policy, including
    network access, process management, model loading, and enforcement of any
    declared timeout. This function always attempts close and converts
    lifecycle exceptions into explicit non-success results.
    """

    descriptor: AdapterDescriptor | None = None
    outcome: RunResult | None = None
    close_error: Exception | None = None

    try:
        try:
            descriptor = adapter.discover()
        except Exception as error:
            outcome = _new_result(
                request,
                RunStatus.FAILED,
                failures=(_exception_failure("discover", error),),
            )
            return outcome

        if not isinstance(descriptor, AdapterDescriptor):
            outcome = _new_result(
                request,
                RunStatus.INVALIDATED,
                failures=(
                    _failure(
                        "contract_violation",
                        "discover",
                        errors=("discover must return AdapterDescriptor",),
                    ),
                ),
            )
            return outcome

        descriptor_errors = validate_descriptor(descriptor)
        if descriptor_errors:
            outcome = _new_result(
                request,
                RunStatus.INVALIDATED,
                descriptor,
                (_failure("contract_violation", "discover", errors=tuple(descriptor_errors)),),
            )
            return outcome

        request_errors = validate_request(request)
        if request_errors:
            outcome = _new_result(
                request,
                RunStatus.INVALIDATED,
                descriptor,
                (_failure("invalid_request", "prepare", errors=tuple(request_errors)),),
            )
            return outcome

        if request.cancellation_requested:
            outcome = _new_result(request, RunStatus.CANCELLED, descriptor)
            return outcome

        try:
            adapter.prepare(request)
        except Exception as error:
            outcome = _new_result(
                request,
                RunStatus.FAILED,
                descriptor,
                (_exception_failure("prepare", error),),
            )
            return outcome

        if request.cancellation_requested:
            outcome = _new_result(request, RunStatus.CANCELLED, descriptor)
            return outcome

        try:
            executed = adapter.execute(request)
        except Exception as error:
            outcome = _new_result(
                request,
                RunStatus.FAILED,
                descriptor,
                (_exception_failure("execute", error),),
            )
            return outcome

        if not isinstance(executed, RunResult):
            outcome = _new_result(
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
            )
            return outcome

        identity_errors = _result_identity_errors(executed, request, descriptor)
        if identity_errors:
            outcome = _invalidated(executed, identity_errors)
            return outcome

        try:
            collected = adapter.collect(executed)
        except Exception as error:
            outcome = replace(
                executed,
                status=RunStatus.FAILED,
                failures=executed.failures + (_exception_failure("collect", error),),
            )
            return outcome

        if not isinstance(collected, RunResult):
            outcome = _invalidated(executed, ["collect must return RunResult"])
            return outcome

        identity_errors = _result_identity_errors(collected, request, descriptor)
        if identity_errors:
            outcome = _invalidated(collected, identity_errors)
            return outcome

        outcome = collected
        return outcome
    finally:
        try:
            adapter.close()
        except Exception as error:
            close_error = error

        if close_error is not None:
            failure = _exception_failure("close", close_error)
            if outcome is None:
                outcome = _new_result(
                    request,
                    RunStatus.FAILED,
                    descriptor,
                    (failure,),
                )
            else:
                outcome = replace(
                    outcome,
                    status=RunStatus.FAILED,
                    failures=outcome.failures + (failure,),
                )

        # The return in the try block is evaluated after finally, so callers
        # receive cleanup failures as part of the neutral result.
        if outcome is not None:
            return outcome
