#!/usr/bin/env python3
"""Reject mutable GitHub Action references in workflow files."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Iterable

SHA = re.compile(r"^[0-9a-f]{40}$")
USES = re.compile(r"\buses:\s*(?:(?P<anchor>&[A-Za-z0-9_.-]+)\s+)?(?P<reference>[^\s#]+)")


def validate_workflow_text(path: str, text: str) -> list[dict[str, object]]:
    errors: list[dict[str, object]] = []
    anchors: dict[str, str] = {}
    lines = text.splitlines()
    for line_number, line in enumerate(lines, 1):
        match = USES.search(line)
        if not match:
            continue
        anchor = match.group("anchor")
        reference = match.group("reference").strip("'\\\"").rstrip(",").replace(chr(92) + "n", "").strip("'\\\"")
        if anchor:
            anchors[anchor[1:]] = reference
        if reference.startswith("*"):
            target = anchors.get(reference[1:])
            if target is None:
                errors.append({"path": path, "line": line_number, "reference": reference, "reason": "workflow action alias is undefined"})
                continue
            reference = target
        if reference.startswith("./"):
            continue
        if reference.startswith("docker://"):
            if "@sha256:" not in reference:
                errors.append({"path": path, "line": line_number, "reference": reference, "reason": "docker image is not digest-pinned"})
            continue
        if "@" not in reference:
            errors.append({"path": path, "line": line_number, "reference": reference, "reason": "action has no immutable revision"})
            continue
        action, revision = reference.rsplit("@", 1)
        if not action or not SHA.fullmatch(revision):
            errors.append({"path": path, "line": line_number, "reference": reference, "reason": "action revision is not a 40-character commit SHA"})
    return errors


def validate_workflow_texts(files: Iterable[tuple[str, str]]) -> list[dict[str, object]]:
    errors: list[dict[str, object]] = []
    for path, text in files:
        errors.extend(validate_workflow_text(path, text))
    return sorted(errors, key=lambda item: (str(item["path"]), int(item["line"])))


def workflow_files(root: Path) -> list[Path]:
    directory = root / ".github" / "workflows"
    if not directory.is_dir():
        return []
    return sorted(path for path in directory.iterdir() if path.suffix in {".yml", ".yaml"})


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    args = parser.parse_args()
    files = [(str(path.relative_to(args.root)), path.read_text(encoding="utf-8")) for path in workflow_files(args.root)]
    errors = validate_workflow_texts(files)
    print(json.dumps({"schema": "public-integrity.workflow-action-pins.v1", "workflow_count": len(files), "errors": errors}, sort_keys=True))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
