#!/usr/bin/env python3
"""Adversarial cross-family audit for the pinned Scientia R002 ledgers."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.verify_scientia_diffusion_family import (
    FAMILY_EXPECTATIONS,
    fetch_json,
    resolve_live_head,
)

SCIENTIA = "Footloose9/scientia-universalis"


def canonical_digest(value: Any) -> str:
    payload = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _parent_paths(family: dict[str, Any]) -> list[str] | None:
    declared = family.get("parent_ledgers")
    if declared is None and "parent_ledger" in family:
        declared = [family["parent_ledger"]]
    return declared if isinstance(declared, list) else None


def _accepted_rows(family: dict[str, Any]) -> list[dict[str, Any]]:
    plural = family.get("accepted_families")
    if plural is None:
        parameterization = family.get("parameterization")
        if isinstance(parameterization, dict):
            plural = parameterization.get("accepted_families")
    if plural is not None:
        return [row for row in plural if isinstance(row, dict)]
    singular = family.get("accepted_family")
    return [singular] if isinstance(singular, dict) else []


def _graph_parent_disposition_error(
    parent_path: str, parent: Any, expected_id: str
) -> str | None:
    if not isinstance(parent, dict):
        return f"{parent_path}: graph parent must be an object"
    if parent.get("ledger_id") != expected_id:
        return f"{parent_path}: graph ledger identity mismatch"
    cases = parent.get("cases")
    if not isinstance(cases, list) or len(cases) != 4:
        return f"{parent_path}: expected exactly four graph parent cases"
    if any(
        not isinstance(case, dict)
        or case.get("evidence_class") != "finite_computation"
        or case.get("review_status") != "reproduced_by_exact_test"
        for case in cases
    ):
        return f"{parent_path}: graph parent contains unreproduced evidence"
    return None


def _parent_disposition_error(
    parent_path: str,
    parent: Any,
    source_connection: str,
    mode: str | None = None,
) -> str | None:
    if mode == "graph_falsification_r001":
        return _graph_parent_disposition_error(
            parent_path, parent, source_connection
        )
    if not isinstance(parent, dict):
        return f"{parent_path}: parent must be an object"
    if parent.get("connection_id") != source_connection:
        return f"{parent_path}: source connection does not match parent binding"
    cases = parent.get("cases")
    if not isinstance(cases, list) or len(cases) != 5:
        return f"{parent_path}: expected exactly five parent cases"
    accepted = [
        case for case in cases
        if isinstance(case, dict)
        and case.get("classification") == "in_scope"
        and case.get("expected", {}).get("promotion") == "accepted"
    ]
    refused = [
        case for case in cases
        if isinstance(case, dict)
        and case.get("classification") == "outside_premises"
        and case.get("expected", {}).get("promotion") == "refused"
    ]
    if len(accepted) != 1 or len(refused) != 4:
        return f"{parent_path}: expected one accepted and four refused parent cases"
    if len(accepted) + len(refused) != len(cases):
        return f"{parent_path}: parent contains an unclassified disposition"
    return None


def audit(
    manifest: Any,
    resolver: Callable[[str, str], str] = resolve_live_head,
    fetcher: Callable[[str, str, str], Any] = fetch_json,
) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    result: dict[str, Any] = {
        "repository": SCIENTIA,
        "branch": "main",
        "family_count": len(FAMILY_EXPECTATIONS),
        "parent_ledger_count": 0,
        "family_ids": [],
        "source_connections": [],
        "control_ids": [],
        "family_digests": {},
    }
    if not isinstance(manifest, dict):
        return ["manifest must be an object"], result

    item = next(
        (
            row for row in manifest.get("repositories", [])
            if isinstance(row, dict)
            and row.get("repository") == SCIENTIA
            and row.get("branch") == "main"
        ),
        None,
    )
    if item is None:
        return ["Scientia main pin is missing"], result
    expected_sha = item.get("expected_head_sha")
    result["expected_head_sha"] = expected_sha
    if item.get("verification_mode") != "pinned_snapshot":
        errors.append("Scientia main must use pinned_snapshot")
    if not isinstance(expected_sha, str) or len(expected_sha) != 40:
        return errors + ["Scientia expected_head_sha is malformed"], result

    try:
        live_sha = resolver(SCIENTIA, "main")
        result["live_head_sha"] = live_sha
    except Exception as exc:
        return errors + [f"Scientia live lookup failed: {exc}"], result
    if live_sha != expected_sha:
        return [
            *errors,
            f"Scientia main expected {expected_sha}, live head is {live_sha}",
        ], result

    seen_family_ids: set[str] = set()
    seen_sources: set[str] = set()
    seen_parent_paths: set[str] = set()
    seen_control_ids: set[str] = set()

    for family_path, expectation in FAMILY_EXPECTATIONS.items():
        try:
            first = fetcher(SCIENTIA, expected_sha, family_path)
            second = fetcher(SCIENTIA, expected_sha, family_path)
        except Exception as exc:
            errors.append(f"{family_path}: fetch failed: {exc}")
            continue
        first_digest = canonical_digest(first)
        second_digest = canonical_digest(second)
        if first_digest != second_digest:
            errors.append(f"{family_path}: replay digest changed between reads")
            continue
        result["family_digests"][family_path] = first_digest
        family = first
        if not isinstance(family, dict):
            errors.append(f"{family_path}: family must be an object")
            continue

        family_id = family.get("family_id")
        source_connection = family.get("source_connection")
        expected_parent_ids = list(expectation["parent_ids"].values())
        if family_id != expectation["family_id"]:
            errors.append(f"{family_path}: family identity mismatch")
        if not isinstance(family_id, str) or family_id in seen_family_ids:
            errors.append(f"{family_path}: family identity is missing or duplicated")
        elif isinstance(family_id, str):
            seen_family_ids.add(family_id)
            result["family_ids"].append(family_id)
        if len(expected_parent_ids) == 1:
            expected_source_id = expectation.get(
                "source_connection", expected_parent_ids[0]
            )
            if source_connection != expected_source_id:
                errors.append(f"{family_path}: source connection is missing or mismatched")
            source_ids = [source_connection]
        else:
            if source_connection is not None:
                errors.append(f"{family_path}: composite family has an unexpected source connection")
            source_ids = expected_parent_ids
        for source_id in source_ids:
            if not isinstance(source_id, str) or not source_id:
                errors.append(f"{family_path}: source connection is missing")
            elif source_id in seen_sources:
                errors.append(f"{family_path}: source connection is duplicated")
            else:
                seen_sources.add(source_id)
                result["source_connections"].append(source_id)

        accepted = _accepted_rows(family)
        if len(accepted) != len(expectation["counts"]):
            errors.append(f"{family_path}: accepted-family shape is ambiguous")
        actual_counts = [row.get("fixture_count") for row in accepted]
        if actual_counts != expectation["counts"]:
            errors.append(
                f"{family_path}: accepted fixture counts mismatch: {actual_counts!r}"
            )
        accepted_ids = [row.get("id") for row in accepted]
        if (
            len(accepted_ids) != len(set(accepted_ids))
            or any(not isinstance(value, str) or not value for value in accepted_ids)
        ):
            errors.append(f"{family_path}: accepted-family IDs are not unique")

        controls = family.get("boundary_controls")
        if not isinstance(controls, list) or len(controls) != 4:
            errors.append(f"{family_path}: expected exactly four boundary controls")
            controls = []
        local_control_ids: set[str] = set()
        for control in controls:
            if not isinstance(control, dict):
                errors.append(f"{family_path}: boundary control is not an object")
                continue
            control_id = control.get("id")
            if (
                not isinstance(control_id, str)
                or not control_id
                or control_id in local_control_ids
                or control_id in seen_control_ids
            ):
                errors.append(f"{family_path}: boundary control ID is missing or duplicated")
            else:
                local_control_ids.add(control_id)
                seen_control_ids.add(control_id)
                result["control_ids"].append(control_id)
            if control.get("expected_classification") != "outside_premises":
                errors.append(f"{family_path}: boundary control escaped outside_premises")
            if control.get("expected_promotion") != "refused":
                errors.append(f"{family_path}: boundary control was not refused")
            if not isinstance(control.get("control_kind"), str) or not control["control_kind"]:
                errors.append(f"{family_path}: boundary control kind is missing")

        declared_parents = _parent_paths(family)
        expected_parents = expectation["parent_paths"]
        if declared_parents != expected_parents:
            errors.append(f"{family_path}: parent inventory mismatch")
        for parent_path, expected_id in expectation["parent_ids"].items():
            if parent_path in seen_parent_paths:
                errors.append(f"{parent_path}: parent ledger is consumed more than once")
            seen_parent_paths.add(parent_path)
            try:
                parent_first = fetcher(SCIENTIA, expected_sha, parent_path)
                parent_second = fetcher(SCIENTIA, expected_sha, parent_path)
            except Exception as exc:
                errors.append(f"{parent_path}: fetch failed: {exc}")
                continue
            if canonical_digest(parent_first) != canonical_digest(parent_second):
                errors.append(f"{parent_path}: parent replay digest changed between reads")
            parent_mode = expectation.get("parent_modes", {}).get(parent_path)
            if parent_mode == "graph_falsification_r001":
                if (
                    isinstance(parent_first, dict)
                    and parent_first.get("ledger_id") != expected_id
                ):
                    errors.append(f"{parent_path}: expected graph ledger binding mismatch")
            elif (
                isinstance(parent_first, dict)
                and parent_first.get("connection_id") != expected_id
            ):
                errors.append(f"{parent_path}: expected connection binding mismatch")
            disposition_error = _parent_disposition_error(
                parent_path, parent_first, expected_id, parent_mode
            )
            if disposition_error:
                errors.append(disposition_error)

    result["parent_ledger_count"] = len(seen_parent_paths)
    result["unique_family_ids"] = len(seen_family_ids) == len(FAMILY_EXPECTATIONS)
    result["unique_source_connections"] = len(seen_sources) == 15
    result["unique_control_ids"] = len(seen_control_ids) == 52
    result["replay_digests_stable"] = not any(
        "replay digest changed" in error for error in errors
    )
    return errors, result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--manifest",
        default="portfolio-ledger/portfolio-live-branch-heads-20261227.json",
    )
    args = parser.parse_args()
    try:
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        print(json.dumps({"valid": False, "errors": [str(exc)]}, indent=2, sort_keys=True))
        return 1
    errors, observation = audit(manifest)
    print(
        json.dumps(
            {
                "verifier_id": "scientia-r002-cross-family-audit",
                "verifier_revision": "1.0",
                "valid": not errors,
                "observation": observation,
                "errors": errors,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
