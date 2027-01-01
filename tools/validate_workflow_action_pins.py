#!/usr/bin/env python3
"""Validate GitHub Action references and their native lockfile coverage."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Iterable

SHA = re.compile(r"^[0-9a-f]{40}$")
# Match YAML action keys, not strings embedded inside `run:` scripts.
USES = re.compile(r"^\s*(?:-\s+)?uses:\s*(?:(?P<anchor>&[A-Za-z0-9_.-]+)\s+)?(?P<reference>[^\s#]+)")


def parse_lockfile(text: str) -> tuple[dict[str, set[str]], dict[str, str]]:
    """Parse the stable, machine-generated subset of actions.lock we enforce."""
    workflows: dict[str, set[str]] = {}
    dependencies: dict[str, str] = {}
    section = None
    current = None
    for raw in text.splitlines():
        if raw == "workflows:":
            section = "workflows"
            current = None
            continue
        if raw == "dependencies:":
            section = "dependencies"
            current = None
            continue
        if section == "workflows":
            match = re.match(r"^    ['\"]([^'\"]+)['\"]:$", raw)
            if match:
                current = match.group(1)
                workflows[current] = set()
                continue
            match = re.match(r"^        - ['\"]([^'\"]+)['\"]$", raw)
            if match and current is not None:
                workflows[current].add(match.group(1))
                continue
        if section == "dependencies":
            match = re.match(r"^    ['\"]([^'\"]+)['\"]:$", raw)
            if match:
                current = match.group(1)
                continue
            match = re.match(r"^        commit:\s*['\"]?(?:sha1-)?([0-9a-f]{40})['\"]?$", raw)
            if match and current is not None:
                dependencies[current] = match.group(1)
    return workflows, dependencies


def _error(path: str, line: int, reference: str, reason: str) -> dict[str, object]:
    return {"path": path, "line": line, "reference": reference, "reason": reason}


def lock_reference(reference: str) -> str:
    """Normalize an action subpath to the repository key used by actions.lock."""
    action, separator, revision = reference.rpartition("@")
    if not separator or "/" not in action:
        return reference
    owner, repository, *_ = action.split("/")
    return f"{owner.lower()}/{repository.lower()}@{revision}"


def validate_workflow_text(
    path: str,
    text: str,
    lockfile: str | None = None,
) -> list[dict[str, object]]:
    errors: list[dict[str, object]] = []
    anchors: dict[str, str] = {}
    locked_workflows, locked_dependencies = parse_lockfile(lockfile) if lockfile else ({}, {})
    is_workflow = path.startswith(".github/workflows/")
    lock_entries = locked_workflows.get(path)
    lock_entries_normalized = {entry.lower() for entry in lock_entries} if lock_entries else set()
    dependencies_normalized = {
        key.lower(): value for key, value in locked_dependencies.items()
    }
    lines = text.splitlines()
    for line_number, line in enumerate(lines, 1):
        match = USES.match(line)
        if not match:
            continue
        anchor = match.group("anchor")
        reference = match.group("reference").strip("'\\\"").rstrip(",").replace(chr(92) + "n", "").strip("'\\\"")
        if anchor:
            anchors[anchor[1:]] = reference
        if reference.startswith("*"):
            target = anchors.get(reference[1:])
            if target is None:
                errors.append(_error(path, line_number, reference, "workflow action alias is undefined"))
                continue
            reference = target
        if reference.startswith(("./", "$/")):
            continue
        if reference.startswith("docker://"):
            if "@sha256:" not in reference:
                errors.append(_error(path, line_number, reference, "docker image is not digest-pinned"))
            continue
        if "@" not in reference:
            errors.append(_error(path, line_number, reference, "action has no immutable revision"))
            continue
        action, revision = reference.rsplit("@", 1)
        if not action:
            errors.append(_error(path, line_number, reference, "action name is empty"))
            continue
        normalized_reference = lock_reference(reference)
        if ".github/workflows/" in action and not SHA.fullmatch(revision):
            errors.append(_error(path, line_number, reference,
                                 "reusable workflow must use a 40-character commit SHA"))
            continue
        if SHA.fullmatch(revision):
            if (is_workflow and ".github/workflows/" not in action
                    and lock_entries is not None
                    and reference.lower() not in lock_entries_normalized
                    and normalized_reference.lower() not in lock_entries_normalized):
                errors.append(_error(path, line_number, reference,
                                     "action reference is absent from the workflow lockfile"))
            continue
        if lock_entries is not None:
            if ((reference.lower() in lock_entries_normalized
                 or normalized_reference.lower() in lock_entries_normalized)
                    and (dependencies_normalized.get(reference.lower())
                         or dependencies_normalized.get(normalized_reference.lower()))):
                continue
            errors.append(_error(path, line_number, reference,
                                 "action reference is not covered by a verified lockfile"))
            continue
        if lockfile and not is_workflow and (
            dependencies_normalized.get(reference.lower())
            or dependencies_normalized.get(normalized_reference.lower())
        ):
            # Composite actions have no per-file lockfile section. Their
            # transitive dependencies are recorded in the native lockfile's
            # global dependency map instead.
            continue
        if lockfile and is_workflow:
            errors.append(_error(path, line_number, reference,
                                 "workflow is not onboarded in the native lockfile"))
            continue
        errors.append(_error(path, line_number, reference,
                             "action revision is neither a 40-character commit SHA nor a verified lockfile reference"))
    return errors


def validate_workflow_texts(
    files: Iterable[tuple[str, str]],
    lockfile: str | None = None,
) -> list[dict[str, object]]:
    errors: list[dict[str, object]] = []
    for path, text in files:
        errors.extend(validate_workflow_text(path, text, lockfile))
    return sorted(errors, key=lambda item: (str(item["path"]), int(item["line"])))


def workflow_files(root: Path) -> list[Path]:
    directories = [root / ".github" / "workflows", root / ".github" / "actions"]
    files: list[Path] = []
    for directory in directories:
        if not directory.is_dir():
            continue
        for path in directory.rglob("*"):
            if not path.is_file() or path.suffix not in {".yml", ".yaml"}:
                continue
            if directory.name == "actions" and path.name not in {"action.yml", "action.yaml"}:
                continue
            files.append(path)
    return sorted(files)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--lockfile", type=Path, default=None)
    args = parser.parse_args()
    files = [(str(path.relative_to(args.root)), path.read_text(encoding="utf-8")) for path in workflow_files(args.root)]
    lock_path = args.lockfile or args.root / ".github" / "workflows" / "actions.lock"
    lockfile = lock_path.read_text(encoding="utf-8") if lock_path.is_file() else None
    errors = validate_workflow_texts(files, lockfile)
    print(json.dumps({"schema": "public-integrity.workflow-action-pins.v2", "action_file_count": len(files), "lockfile": str(lock_path) if lockfile else None, "errors": errors}, sort_keys=True))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
