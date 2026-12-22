"""Dependency-free structural-state synthetic fixture.

This module models a small, deterministic operation boundary over declared
in-memory state. It does not load a model, contact a provider, open a database,
or execute a live query. Its purpose is to qualify state binding, typed
operations, explicit halts, and content-addressed traces for the Lab's
synthetic capability cohort.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Mapping, Sequence

from .adapter_contract import AdapterDescriptor, RunRequest, RunResult, RunStatus
from .benchmark_contract import (
    BenchmarkManifest,
    BenchmarkTask,
    EvaluationResult,
    exact_structure_metrics,
)
from .benchmark_executor import (
    BenchmarkExecution,
    append_execution_evidence,
    execute_manifest,
    verify_execution_evidence,
)
from .result_store import AppendOnlyResultStore
from .provenance import find_secret_paths

STRUCTURAL_OPERATION_REVISION = "structural-ir-v1"
STRUCTURAL_ADAPTER_ID = "structural-state.synthetic"
STRUCTURAL_ADAPTER_REVISION = "structural-state-v1"
STRUCTURAL_COHORT = "structural-state-synthetic"
STRUCTURAL_BENCHMARK_REVISION = "r1"
STRUCTURAL_SCORER_ID = "structural-trace-exact"
STRUCTURAL_SCORER_REVISION = "r1"

_ALLOWED_OPS = frozenset(
    {"LOOKUP", "CALC", "EMIT", "HALT_CLARIFY", "HALT_RESIDUAL", "OUT_OF_SCOPE"}
)
_ALLOWED_CALC = frozenset({"ADD", "SUB", "MUL", "RATIO"})
_NUMERIC = (int, float)


class StructuralStateError(ValueError):
    """Raised only for malformed fixture declarations."""


@dataclass(frozen=True)
class StructuralState:
    schema_revision: str
    tables: Mapping[str, Mapping[str, Mapping[str, Any]]]

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "StructuralState":
        if not isinstance(value, Mapping):
            raise StructuralStateError("state must be an object")
        if find_secret_paths(value):
            raise StructuralStateError("state contains credential-like fields")
        schema_revision = value.get("schema_revision")
        tables = value.get("tables")
        if not isinstance(schema_revision, str) or not schema_revision.strip():
            raise StructuralStateError("state.schema_revision must be nonempty")
        if not isinstance(tables, Mapping) or not tables:
            raise StructuralStateError("state.tables must be a nonempty object")
        normalized: dict[str, dict[str, dict[str, Any]]] = {}
        for table_name, rows in tables.items():
            if not isinstance(table_name, str) or not table_name.strip():
                raise StructuralStateError("table names must be nonempty strings")
            if not isinstance(rows, Mapping) or not rows:
                raise StructuralStateError(f"table {table_name!r} must contain rows")
            normalized_rows: dict[str, dict[str, Any]] = {}
            for row_key, row in rows.items():
                if not isinstance(row_key, str) or not row_key.strip():
                    raise StructuralStateError("row keys must be nonempty strings")
                if not isinstance(row, Mapping) or not row:
                    raise StructuralStateError(f"row {table_name}.{row_key} must be an object")
                if find_secret_paths(row):
                    raise StructuralStateError("row contains credential-like fields")
                normalized_rows[row_key] = dict(row)
            normalized[table_name] = normalized_rows
        return cls(schema_revision=schema_revision, tables=normalized)

    def digest(self) -> str:
        return _digest(
            {"schema_revision": self.schema_revision, "tables": self.tables}
        )


@dataclass(frozen=True)
class StructuralTrace:
    status: str
    schema_revision: str
    state_digest: str
    operation_revision: str
    operations: tuple[Mapping[str, Any], ...]
    outputs: tuple[Mapping[str, Any], ...] = ()
    halt: Mapping[str, Any] | None = None
    error: Mapping[str, Any] | None = None
    trace_digest: str = ""

    def to_mapping(self) -> dict[str, Any]:
        value: dict[str, Any] = {
            "status": self.status,
            "schema_revision": self.schema_revision,
            "state_digest": self.state_digest,
            "operation_revision": self.operation_revision,
            "operations": [dict(item) for item in self.operations],
            "outputs": [dict(item) for item in self.outputs],
        }
        if self.halt is not None:
            value["halt"] = dict(self.halt)
        if self.error is not None:
            value["error"] = dict(self.error)
        value["trace_digest"] = self.trace_digest
        return value


class _ExecutionFailure(Exception):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


def _digest(value: Any) -> str:
    if find_secret_paths(value):
        raise StructuralStateError("digest input contains credential-like fields")
    try:
        encoded = json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as error:
        raise StructuralStateError("digest input must be finite JSON") from error
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _number(value: Any, label: str) -> float | int:
    if isinstance(value, bool) or not isinstance(value, _NUMERIC):
        raise _ExecutionFailure("TYPE_ERROR", f"{label} must be numeric")
    if isinstance(value, float) and not math.isfinite(value):
        raise _ExecutionFailure("TYPE_ERROR", f"{label} must be finite")
    return value


def _resolve(
    operand: Mapping[str, Any], registers: Mapping[str, Any]
) -> Any:
    if not isinstance(operand, Mapping):
        raise _ExecutionFailure("MALFORMED_OPERAND", "operand must be an object")
    if "literal" in operand:
        return operand["literal"]
    register = operand.get("register")
    if not isinstance(register, str) or not register.strip():
        raise _ExecutionFailure("MALFORMED_OPERAND", "operand needs literal or register")
    if register not in registers:
        raise _ExecutionFailure("UNDEFINED_REGISTER", f"register {register!r} is not defined")
    value = registers[register]
    field = operand.get("field")
    if field is None:
        return value
    if not isinstance(value, Mapping) or field not in value:
        raise _ExecutionFailure(
            "INVALID_FIELD", f"register {register!r} has no field {field!r}"
        )
    return value[field]


def _trace(
    state: StructuralState,
    *,
    status: str,
    operations: Sequence[Mapping[str, Any]],
    outputs: Sequence[Mapping[str, Any]] = (),
    halt: Mapping[str, Any] | None = None,
    error: Mapping[str, Any] | None = None,
    operation_revision: str = STRUCTURAL_OPERATION_REVISION,
) -> StructuralTrace:
    payload: dict[str, Any] = {
        "status": status,
        "schema_revision": state.schema_revision,
        "state_digest": state.digest(),
        "operation_revision": operation_revision,
        "operations": [dict(item) for item in operations],
        "outputs": [dict(item) for item in outputs],
    }
    if halt is not None:
        payload["halt"] = dict(halt)
    if error is not None:
        payload["error"] = dict(error)
    return StructuralTrace(
        status=status,
        schema_revision=state.schema_revision,
        state_digest=payload["state_digest"],
        operation_revision=operation_revision,
        operations=tuple(payload["operations"]),
        outputs=tuple(payload["outputs"]),
        halt=None if halt is None else dict(halt),
        error=None if error is None else dict(error),
        trace_digest=_digest(payload),
    )


def execute_structural_case(
    state: StructuralState,
    operations: Sequence[Mapping[str, Any]],
    *,
    operation_revision: str = STRUCTURAL_OPERATION_REVISION,
) -> StructuralTrace:
    """Execute a closed operation list against one declared state snapshot."""

    if not isinstance(operations, Sequence) or isinstance(operations, (str, bytes)):
        raise StructuralStateError("operations must be a sequence")
    registers: dict[str, Any] = {}
    outputs: list[dict[str, Any]] = []
    executed: list[Mapping[str, Any]] = []

    try:
        for operation in operations:
            if not isinstance(operation, Mapping):
                raise _ExecutionFailure("MALFORMED_OPERATION", "operation must be an object")
            op = operation.get("op")
            if op not in _ALLOWED_OPS:
                raise _ExecutionFailure("UNKNOWN_OPERATION", f"unsupported operation {op!r}")
            executed.append(dict(operation))

            if op == "LOOKUP":
                table = operation.get("table")
                key_col = operation.get("key_col")
                key_val = operation.get("key_val")
                fields = operation.get("fields")
                dst = operation.get("dst")
                if not all(isinstance(item, str) and item.strip()
                           for item in (table, key_col, key_val, dst)):
                    raise _ExecutionFailure("MALFORMED_LOOKUP", "LOOKUP identifiers are required")
                if not isinstance(fields, Sequence) or isinstance(fields, (str, bytes)):
                    raise _ExecutionFailure("MALFORMED_LOOKUP", "LOOKUP fields must be a sequence")
                if table not in state.tables:
                    raise _ExecutionFailure("UNKNOWN_TABLE", f"table {table!r} is not declared")
                rows = state.tables[table]
                if key_val not in rows:
                    raise _ExecutionFailure("MISSING_ROW", f"row {key_val!r} is absent")
                row = rows[key_val]
                if key_col not in row:
                    raise _ExecutionFailure("UNKNOWN_KEY_COLUMN", f"column {key_col!r} is absent")
                if row[key_col] != key_val:
                    raise _ExecutionFailure("KEY_MISMATCH", f"row key does not match {key_col!r}")
                selected: dict[str, Any] = {}
                for field in fields:
                    if not isinstance(field, str) or not field.strip():
                        raise _ExecutionFailure("MALFORMED_LOOKUP", "field names are required")
                    if field not in row:
                        raise _ExecutionFailure("UNKNOWN_COLUMN", f"column {field!r} is absent")
                    selected[field] = row[field]
                registers[dst] = selected
                continue

            if op == "CALC":
                dst = operation.get("dst")
                function = operation.get("function")
                if not isinstance(dst, str) or not dst.strip():
                    raise _ExecutionFailure("MALFORMED_CALC", "CALC dst is required")
                if function not in _ALLOWED_CALC:
                    raise _ExecutionFailure("UNKNOWN_CALC", f"unsupported CALC {function!r}")
                left = _number(_resolve(operation.get("left"), registers), "left operand")
                right = _number(_resolve(operation.get("right"), registers), "right operand")
                if function == "ADD":
                    value = left + right
                elif function == "SUB":
                    value = left - right
                elif function == "MUL":
                    value = left * right
                else:
                    if right == 0:
                        raise _ExecutionFailure("DIVISION_BY_ZERO", "RATIO divisor is zero")
                    value = left / right
                if isinstance(value, float):
                    if not math.isfinite(value):
                        raise _ExecutionFailure("TYPE_ERROR", "CALC result must be finite")
                    value = round(value, 12)
                registers[dst] = value
                continue

            if op == "EMIT":
                source = operation.get("source")
                value = _resolve(source, registers)
                outputs.append({"source": dict(source), "value": value})
                continue

            if op == "HALT_CLARIFY":
                missing = operation.get("missing")
                candidate_ops = operation.get("candidate_ops", [])
                if (not isinstance(missing, Sequence) or isinstance(missing, (str, bytes))
                        or not missing
                        or any(not isinstance(item, str) or not item.strip() for item in missing)):
                    raise _ExecutionFailure("MALFORMED_HALT", "HALT_CLARIFY missing is required")
                if (not isinstance(candidate_ops, Sequence)
                        or isinstance(candidate_ops, (str, bytes))
                        or any(item not in _ALLOWED_OPS for item in candidate_ops)):
                    raise _ExecutionFailure("MALFORMED_HALT", "HALT_CLARIFY candidate_ops invalid")
                return _trace(
                    state,
                    status="HALT_CLARIFY",
                    operations=executed,
                    halt={"missing": list(missing), "candidate_ops": list(candidate_ops)},
                    operation_revision=operation_revision,
                )

            if op == "HALT_RESIDUAL":
                span = operation.get("span")
                if not isinstance(span, str) or not span.strip():
                    raise _ExecutionFailure("MALFORMED_HALT", "HALT_RESIDUAL span is required")
                return _trace(
                    state,
                    status="HALT_RESIDUAL",
                    operations=executed,
                    halt={"span": span},
                    operation_revision=operation_revision,
                )

            concept = operation.get("concept")
            if not isinstance(concept, str) or not concept.strip():
                raise _ExecutionFailure("MALFORMED_OUT_OF_SCOPE", "concept is required")
            return _trace(
                state,
                status="OUT_OF_SCOPE",
                operations=executed,
                halt={"concept": concept},
                operation_revision=operation_revision,
            )

        if not outputs:
            raise _ExecutionFailure("NO_EMIT", "operation list did not emit a result")
        return _trace(
            state,
            status="OK",
            operations=executed,
            outputs=outputs,
            operation_revision=operation_revision,
        )
    except _ExecutionFailure as error:
        return _trace(
            state,
            status="ERROR",
            operations=executed,
            error={"code": error.code, "detail": error.detail},
            operation_revision=operation_revision,
        )


def trace_to_run_result(
    trace: StructuralTrace,
    *,
    run_id: str,
    state: StructuralState,
) -> RunResult:
    """Map a structural trace into the existing typed result contract."""

    if trace.state_digest != state.digest():
        raise StructuralStateError("trace state digest does not match supplied state")
    if trace.status == "OK":
        status = RunStatus.COMPLETED
        failures: tuple[Mapping[str, Any], ...] = ()
    elif trace.status in {"HALT_CLARIFY", "HALT_RESIDUAL", "OUT_OF_SCOPE"}:
        status = RunStatus.REFUSED
        failures = ({"kind": "structural_halt", "status": trace.status},)
    else:
        status = RunStatus.FAILED
        failures = ({"kind": "structural_error", "code": trace.error.get("code", "UNKNOWN")
                     if trace.error else "UNKNOWN"},)

    return RunResult(
        run_id=run_id,
        adapter_id=STRUCTURAL_ADAPTER_ID,
        adapter_revision=STRUCTURAL_ADAPTER_REVISION,
        status=status,
        subject={
            "cohort": STRUCTURAL_COHORT,
            "schema_revision": state.schema_revision,
            "state_digest": trace.state_digest,
            "operation_revision": trace.operation_revision,
        },
        observation=trace.to_mapping(),
        failures=failures,
        receipts={
            "structural_status": trace.status,
            "state_digest": trace.state_digest,
            "trace_digest": trace.trace_digest,
            "operation_revision": trace.operation_revision,
        },
    )



def trace_to_normalized_events(trace: StructuralTrace, *, run_id: str) -> dict[str, Any]:
    """Render a redaction-first normalized trace from a structural result."""

    if not isinstance(run_id, str) or not run_id.strip():
        raise StructuralStateError("run_id must be nonempty")
    outcome = (
        "completed"
        if trace.status == "OK"
        else "refused"
        if trace.status in {"HALT_CLARIFY", "HALT_RESIDUAL", "OUT_OF_SCOPE"}
        else "failed"
    )
    trace_id = trace.trace_digest
    events = [
        {
            "event_id": "evt-001",
            "sequence": 1,
            "kind": "run-start",
            "timestamp": "synthetic:0001",
            "status": "emitted",
            "actor": {"kind": "runner", "id": STRUCTURAL_ADAPTER_ID},
            "visibility": "public",
            "data": {"cohort": STRUCTURAL_COHORT},
        },
        {
            "event_id": "evt-002",
            "sequence": 2,
            "kind": "adapter-start",
            "timestamp": "synthetic:0002",
            "status": "emitted",
            "actor": {"kind": "system", "id": STRUCTURAL_ADAPTER_ID},
            "visibility": "public",
            "parent_event_id": "evt-001",
            "data": {
                "schema_revision": trace.schema_revision,
                "state_digest": trace.state_digest,
                "operation_revision": trace.operation_revision,
            },
        },
        {
            "event_id": "evt-003",
            "sequence": 3,
            "kind": "scorer-result",
            "timestamp": "synthetic:0003",
            "status": "observed",
            "actor": {"kind": "evaluator", "id": "structural-trace-exact"},
            "visibility": "public",
            "parent_event_id": "evt-002",
            "data": {
                "structural_status": trace.status,
                "trace_digest": trace.trace_digest,
            },
        },
        {
            "event_id": "evt-004",
            "sequence": 4,
            "kind": "run-end",
            "timestamp": "synthetic:0004",
            "status": "emitted",
            "actor": {"kind": "runner", "id": STRUCTURAL_ADAPTER_ID},
            "visibility": "public",
            "parent_event_id": "evt-003",
            "data": {"outcome": outcome, "trace_digest": trace.trace_digest},
        },
    ]
    return {
        "schema_version": "agent-conformance-lab.trace-event.v1",
        "trace": {
            "trace_id": trace_id,
            "run_id": run_id,
            "publication_status": "public-sanitized",
            "redaction_policy": "raw state, prompts, outputs and credentials excluded; digests only",
        },
        "events": events,
    }


def load_structural_manifest(path: str | Path) -> tuple[dict[str, Any], ...]:
    """Load and validate the data-only structural fixture manifest."""

    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise StructuralStateError("cannot load structural fixture manifest") from error
    if find_secret_paths(value):
        raise StructuralStateError("manifest contains credential-like fields")
    tasks = value.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        raise StructuralStateError("manifest.tasks must be nonempty")
    cases: list[dict[str, Any]] = []
    for task in tasks:
        if not isinstance(task, Mapping):
            raise StructuralStateError("manifest task must be an object")
        task_id = task.get("task_id")
        task_input = task.get("input")
        expected = task.get("expected_output")
        task_revision = task.get("task_revision")
        if (not isinstance(task_id, str) or not task_id.strip()
                or not isinstance(task_revision, str) or not task_revision.strip()
                or not isinstance(task_input, Mapping)
                or not isinstance(expected, Mapping)):
            raise StructuralStateError("structural task shape is invalid")
        state = StructuralState.from_mapping(task_input.get("state"))
        operations = task_input.get("operations")
        if (not isinstance(operations, Sequence) or isinstance(operations, (str, bytes))
                or any(not isinstance(op, Mapping) for op in operations)):
            raise StructuralStateError(f"{task_id}: operations must be a sequence of objects")
        cases.append({
            "task_id": task_id,
            "task_revision": task_revision,
            "state": state,
            "operations": tuple(dict(op) for op in operations),
            "expected_output": dict(expected),
        })
    return tuple(cases)


class StructuralStateAdapter:
    """Offline adapter exposing the fixture through the neutral lifecycle."""

    def __init__(self) -> None:
        self.descriptor = AdapterDescriptor(
            adapter_id=STRUCTURAL_ADAPTER_ID,
            adapter_revision=STRUCTURAL_ADAPTER_REVISION,
            transport_family="offline-structural-state",
            capabilities=(
                "typed-lookup",
                "deterministic-calculation",
                "explicit-halts",
                "counterfactual-state",
            ),
            request_contract="agent-conformance-lab.structural-state.request.v1",
            response_contract="agent-conformance-lab.structural-state.response.v1",
            execution_policy={
                "network": False,
                "filesystem": False,
                "external_side_effects": False,
            },
            provenance={
                "source": "agent-conformance-lab",
                "revision": STRUCTURAL_ADAPTER_REVISION,
            },
        )

    def discover(self) -> AdapterDescriptor:
        return self.descriptor

    def prepare(self, request: RunRequest) -> None:
        return None

    def execute(self, request: RunRequest) -> RunResult:
        task_input = request.task.get("input")
        if not isinstance(task_input, Mapping):
            return RunResult(
                run_id=request.run_id,
                adapter_id=self.descriptor.adapter_id,
                adapter_revision=self.descriptor.adapter_revision,
                status=RunStatus.FAILED,
                failures=({"kind": "structural_declaration_error"},),
                receipts={"structural_status": "ERROR"},
            )
        try:
            state = StructuralState.from_mapping(task_input.get("state"))
            operations = task_input.get("operations")
            if (not isinstance(operations, Sequence)
                    or isinstance(operations, (str, bytes))
                    or any(not isinstance(item, Mapping) for item in operations)):
                raise StructuralStateError("operations must be a sequence of objects")
            trace = execute_structural_case(state, operations)
            return trace_to_run_result(trace, run_id=request.run_id, state=state)
        except StructuralStateError:
            return RunResult(
                run_id=request.run_id,
                adapter_id=self.descriptor.adapter_id,
                adapter_revision=self.descriptor.adapter_revision,
                status=RunStatus.FAILED,
                failures=({"kind": "structural_declaration_error"},),
                receipts={"structural_status": "ERROR"},
            )

    def collect(self, result: RunResult) -> RunResult:
        return result

    def close(self) -> None:
        return None


def project_structural_observation(observation: Any) -> dict[str, Any]:
    """Remove binding metadata before comparing the declared structural outcome."""
    if not isinstance(observation, Mapping):
        raise StructuralStateError("structural observation must be an object")
    value = dict(observation)
    for key in (
        "schema_revision",
        "state_digest",
        "operation_revision",
        "trace_digest",
        "operations",
    ):
        value.pop(key, None)
    error = value.get("error")
    if isinstance(error, Mapping):
        value["error"] = {"code": error.get("code")}
    return value


def evaluate_structural_task(
    manifest: BenchmarkManifest,
    task: BenchmarkTask,
    result: RunResult,
) -> EvaluationResult:
    """Score only successful declared outcomes; retain halts/errors as typed evidence."""
    identity = {
        "task_id": task.task_id,
        "task_revision": task.task_revision,
        "scorer_id": manifest.scorer_id,
        "scorer_revision": manifest.scorer_revision,
    }
    expected = task.expected_output
    observed_status = result.receipts.get("structural_status")
    expected_status = expected.get("status") if isinstance(expected, Mapping) else None
    if observed_status != expected_status:
        return EvaluationResult(
            **identity,
            scoreable=False,
            reason="unexpected_structural_status",
        )
    if expected_status != "OK":
        return EvaluationResult(
            **identity,
            scoreable=False,
            reason="structural_status_observed",
        )
    if result.status is not RunStatus.COMPLETED or result.observation is None:
        return EvaluationResult(
            **identity,
            scoreable=False,
            reason="structural_observation_unavailable",
        )
    return EvaluationResult(
        **identity,
        scoreable=True,
        metrics=exact_structure_metrics(
            expected, project_structural_observation(result.observation)
        ),
    )


def _validate_structural_manifest(manifest: BenchmarkManifest) -> BenchmarkManifest:
    """Require the pinned structural fixture identity before execution or replay."""
    expected = {
        "benchmark_id": STRUCTURAL_COHORT,
        "benchmark_revision": STRUCTURAL_BENCHMARK_REVISION,
        "modality": "structured-state",
        "scorer_id": STRUCTURAL_SCORER_ID,
        "scorer_revision": STRUCTURAL_SCORER_REVISION,
    }
    if not isinstance(manifest, BenchmarkManifest) or any(
        getattr(manifest, key, None) != value for key, value in expected.items()
    ):
        raise StructuralStateError("manifest is not the pinned structural fixture")
    if not manifest.tasks:
        raise StructuralStateError("structural manifest has no tasks")
    for task in manifest.tasks:
        if not isinstance(task.input, Mapping) or not isinstance(
            task.expected_output, Mapping
        ):
            raise StructuralStateError("structural task is not data-only")
        try:
            StructuralState.from_mapping(task.input.get("state"))
        except (StructuralStateError, TypeError):
            raise StructuralStateError("structural task state is invalid")
        operations = task.input.get("operations")
        if (not isinstance(operations, Sequence)
                or isinstance(operations, (str, bytes))
                or any(not isinstance(item, Mapping) for item in operations)):
            raise StructuralStateError("structural task operations are invalid")
    return manifest


def load_structural_benchmark_manifest(path: str | Path) -> BenchmarkManifest:
    """Load the structural fixture through the generic manifest contract."""
    # Import lazily to avoid a module cycle: synthetic_benchmark imports the
    # generic executor, while this fixture supplies its bounded evaluator.
    from .synthetic_benchmark import load_manifest

    return _validate_structural_manifest(load_manifest(path))


def execute_structural_manifest(path: str | Path) -> tuple[BenchmarkExecution, ...]:
    """Execute all declared cases and capture content bindings for each."""
    manifest = load_structural_benchmark_manifest(path)
    return execute_manifest(
        manifest,
        StructuralStateAdapter,
        evaluator=evaluate_structural_task,
    )


def _single_structural_task(
    manifest: BenchmarkManifest, task_id: str
) -> BenchmarkManifest:
    tasks = tuple(task for task in manifest.tasks if task.task_id == task_id)
    if len(tasks) != 1:
        raise StructuralStateError("structural task is absent or ambiguous")
    return replace(manifest, tasks=(tasks[0],))


def append_structural_fixture_evidence(
    store: AppendOnlyResultStore,
    manifest: BenchmarkManifest,
    task_id: str,
    provenance: Mapping[str, Any],
    *,
    recorded_at: str,
) -> str:
    """Persist one offline fixture result using the existing evidence store."""
    _validate_structural_manifest(manifest)
    single = _single_structural_task(manifest, task_id)
    execution = execute_manifest(
        single,
        StructuralStateAdapter,
        evaluator=evaluate_structural_task,
    )[0]
    return append_execution_evidence(
        store,
        single,
        execution,
        provenance,
        recorded_at=recorded_at,
    )


def verify_structural_fixture_replay(
    store: AppendOnlyResultStore,
    expected_record_id: str,
    manifest: BenchmarkManifest,
    task_id: str,
    *,
    expected_provenance_fields: Mapping[str, Any] | None = None,
) -> Mapping[str, Any]:
    """Verify stored binding and reproduce the same fixture binding offline.

    This confirms deterministic replay of the declared fixture only. It does
    not authenticate a provider, model, execution environment, or operator.
    """
    _validate_structural_manifest(manifest)
    verification = verify_execution_evidence(
        store,
        expected_record_id,
        manifest,
        task_id,
        expected_provenance_fields=expected_provenance_fields,
    )
    single = _single_structural_task(manifest, task_id)
    replay = execute_manifest(
        single,
        StructuralStateAdapter,
        evaluator=evaluate_structural_task,
    )[0]
    if replay.binding is None:
        raise StructuralStateError("structural replay did not produce a binding")
    replay_digests = {
        key: getattr(replay.binding, key)
        for key in (
            "request_digest",
            "task_digest",
            "result_digest",
            "evaluation_digest",
            "observation_digest",
        )
    }
    if replay_digests != verification["binding_digests"]:
        raise StructuralStateError("structural replay differs from stored binding")
    return {
        **verification,
        "fixture_replay_verified": True,
        "replayed_run_id": replay.result.run_id,
    }
