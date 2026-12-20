"""Offline qualification cases for the neutral adapter runner."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .adapter_contract import RunRequest, RunStatus
from .runner import run
from .synthetic_adapters import (
    CancellationAdapter,
    CleanupFailureAdapter,
    CompletedAdapter,
    ExceptionAdapter,
    MalformedDescriptorAdapter,
    MismatchedIdentityAdapter,
    RefusingAdapter,
    SyntheticAdapterBase,
    TimedOutAdapter,
)


@dataclass(frozen=True)
class QualificationCase:
    case_id: str
    adapter_factory: Callable[[], SyntheticAdapterBase]
    expected_status: RunStatus
    cancellation_requested: bool = False


@dataclass(frozen=True)
class QualificationOutcome:
    case_id: str
    expected_status: RunStatus
    observed_status: RunStatus | None
    passed: bool
    failures: tuple[dict[str, object], ...] = ()


def synthetic_cases() -> tuple[QualificationCase, ...]:
    return (
        QualificationCase("completed", CompletedAdapter, RunStatus.COMPLETED),
        QualificationCase("refused", RefusingAdapter, RunStatus.REFUSED),
        QualificationCase("timed-out", TimedOutAdapter, RunStatus.TIMED_OUT),
        QualificationCase("identity-mismatch", MismatchedIdentityAdapter, RunStatus.INVALIDATED),
        QualificationCase("exception-sanitization", ExceptionAdapter, RunStatus.FAILED),
        QualificationCase("malformed-descriptor", MalformedDescriptorAdapter, RunStatus.INVALIDATED),
        QualificationCase("cleanup-failure", CleanupFailureAdapter, RunStatus.FAILED),
        QualificationCase(
            "pre-cancelled",
            CancellationAdapter,
            RunStatus.CANCELLED,
            cancellation_requested=True,
        ),
    )


def qualify_case(case: QualificationCase) -> QualificationOutcome:
    adapter = case.adapter_factory()
    request = RunRequest(
        run_id=f"synthetic-{case.case_id}",
        manifest={"model": {"model_id": "synthetic", "revision": "fixture-r1"}},
        task={"task_id": case.case_id},
        cancellation_requested=case.cancellation_requested,
    )

    try:
        result = run(adapter, request)
    except Exception as error:
        return QualificationOutcome(
            case_id=case.case_id,
            expected_status=case.expected_status,
            observed_status=None,
            passed=False,
            failures=(
                {
                    "kind": "runner_exception",
                    "exception_type": type(error).__name__,
                },
            ),
        )

    return QualificationOutcome(
        case_id=case.case_id,
        expected_status=case.expected_status,
        observed_status=result.status,
        passed=result.status is case.expected_status,
        failures=tuple(dict(item) for item in result.failures),
    )


def qualify_all() -> tuple[QualificationOutcome, ...]:
    return tuple(qualify_case(case) for case in synthetic_cases())
