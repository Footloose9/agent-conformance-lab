#!/usr/bin/env python3
"""Verify the revision-bound Scientia R003 cross-family evidence index."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

SHA40 = re.compile(r"^[0-9a-f]{40}$")
CORPUS_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
RUN_URL = re.compile(
    r"^https://github\.com/Footloose9/agent-conformance-lab/actions/runs/[0-9]+$"
)

SOURCE_REVISION = "6a091c31d3b359204d70f24195179874f45de19c"
DESTINATION_REVISION = "b0940ba795c77fe9e4c4c9f3366ab9ccf3dddffa"
EXPECTED_ENTRIES = {
    "scientia.graph-completion.federated-r003-corpus": {
        "kind": "typed-run-evidence",
        "validation_head": "28bdc978642747343349f9717b0772a759562e14",
        "run_id": 52503505101,
        "metrics": {
            "corpus_cases": 3,
            "accepted_cases": 6,
            "adversarial_rejections": 3,
            "minimum_completion_count": 2,
            "maximum_completion_count": 8,
        },
    },
    "scientia.graph-completion.federated-r003-negative-matrix": {
        "kind": "typed-negative-control-evidence",
        "validation_head": "48c5020082ecfdfcf8859422d973b1c2339b62a0",
        "run_id": 52505237362,
        "metrics": {
            "corpus_cases": 3,
            "independent_fault_classes": 6,
            "baseline_acceptances": 3,
            "fault_variants": 18,
            "fault_rejections": 18,
        },
    },
}


def fail(message: str) -> None:
    raise ValueError(message)


def verify(index: dict[str, Any]) -> None:
    if index.get("schema_version") != (
        "public-integrity.federated-structural-evidence-index.v1"
    ):
        fail("unexpected evidence-index schema")
    if index.get("index_id") != "scientia-structural-r003-cross-family":
        fail("unexpected index identity")
    if index.get("authority") != "observation":
        fail("index authority must remain observation")
    if index.get("promotion_status") != "not-promoted":
        fail("index cannot authorize promotion")

    source = index.get("source")
    if not isinstance(source, dict):
        fail("source must be an object")
    if source.get("repository") != "Footloose9/scientia-universalis":
        fail("source repository mismatch")
    if source.get("branch") != "main":
        fail("source branch mismatch")
    if source.get("revision") != SOURCE_REVISION or not SHA40.fullmatch(
        source.get("revision", "")
    ):
        fail("source revision mismatch")
    if source.get("corpus_path") != (
        "challenges/federated-structural-r003-corpus.json"
    ):
        fail("corpus path mismatch")
    if not CORPUS_DIGEST.fullmatch(source.get("corpus_digest", "")):
        fail("invalid corpus digest")
    if source.get("corpus_cases") != 3:
        fail("corpus case count mismatch")

    destination = index.get("destination")
    if not isinstance(destination, dict):
        fail("destination must be an object")
    if destination.get("repository") != "Footloose9/agent-conformance-lab":
        fail("destination repository mismatch")
    if destination.get("branch") != "main":
        fail("destination branch mismatch")
    if destination.get("integrated_revision") != DESTINATION_REVISION:
        fail("integrated destination revision mismatch")
    if not SHA40.fullmatch(destination.get("integrated_revision", "")):
        fail("invalid integrated destination revision")

    entries = index.get("entries")
    if not isinstance(entries, list):
        fail("entries must be an array")
    if {entry.get("entry_id") for entry in entries} != set(EXPECTED_ENTRIES):
        fail("evidence entry coverage mismatch")

    for entry in entries:
        entry_id = entry.get("entry_id")
        expected = EXPECTED_ENTRIES.get(entry_id)
        if expected is None:
            fail("unexpected evidence entry")
        if entry.get("kind") != expected["kind"]:
            fail(f"{entry_id}: kind mismatch")
        if entry.get("validation_head") != expected["validation_head"]:
            fail(f"{entry_id}: validation head mismatch")
        if not SHA40.fullmatch(entry.get("validation_head", "")):
            fail(f"{entry_id}: invalid validation head")
        if entry.get("result_schema") != "agent-conformance-lab.run-result.v1":
            fail(f"{entry_id}: result schema mismatch")
        if entry.get("trace_schema") != "agent-conformance-lab.trace-event.v1":
            fail(f"{entry_id}: trace schema mismatch")
        workflow = entry.get("workflow")
        if not isinstance(workflow, dict):
            fail(f"{entry_id}: workflow missing")
        if workflow.get("run_id") != expected["run_id"]:
            fail(f"{entry_id}: workflow run mismatch")
        if workflow.get("conclusion") != "success":
            fail(f"{entry_id}: workflow conclusion is not success")
        if not RUN_URL.fullmatch(workflow.get("url", "")):
            fail(f"{entry_id}: invalid workflow URL")
        if workflow.get("url", "").endswith(str(workflow["run_id"])) is False:
            fail(f"{entry_id}: workflow URL/run mismatch")
        if entry.get("metrics") != expected["metrics"]:
            fail(f"{entry_id}: metric invariant mismatch")

    relations = index.get("relations")
    if not isinstance(relations, list) or len(relations) != 1:
        fail("exactly one cross-family relation is required")
    relation = relations[0]
    if relation.get("source") != "Footloose9/scientia-universalis":
        fail("relation source mismatch")
    if relation.get("source_revision") != SOURCE_REVISION:
        fail("relation source revision mismatch")
    if relation.get("target") != "Footloose9/agent-conformance-lab":
        fail("relation target mismatch")
    if relation.get("target_revision") != DESTINATION_REVISION:
        fail("relation target revision mismatch")
    if relation.get("relation") != "pinned-challenge-consumed-by-federated-runner":
        fail("relation type mismatch")

    reconciliation = index.get("reconciliation")
    if not isinstance(reconciliation, dict):
        fail("reconciliation record missing")
    if reconciliation.get("status") != "reconciled":
        fail("reconciliation status mismatch")
    if reconciliation.get("existing_r003_evidence_preserved") is not True:
        fail("existing R003 evidence preservation is not recorded")
    counts = reconciliation.get("existing_r002_family_counts_preserved")
    if counts != {
        "family_count": 13,
        "parent_ledger_count": 15,
        "unique_refusal_controls": 52,
    }:
        fail("existing R002 counts were not preserved")
    if reconciliation.get("promotion_required") is not True:
        fail("promotion requirement missing")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--index",
        type=Path,
        default=Path(
            "portfolio-ledger/federated-structural-evidence-index-20261229.json"
        ),
    )
    args = parser.parse_args()
    verify(json.loads(args.index.read_text(encoding="utf-8")))
    print(
        "FEDERATED EVIDENCE INDEX VALID: exact Scientia revision, "
        "workflow evidence, cross-family relation, and reconciliation invariants passed"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
