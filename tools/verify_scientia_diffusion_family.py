#!/usr/bin/env python3
"""Verify the pinned Scientia R002 family ledger and immutable R001 parents."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import urllib.request
from pathlib import Path
from typing import Any, Callable

SHA_RE = re.compile(r"^[0-9a-f]{40}$")
SCIENTIA = "Footloose9/scientia-universalis"
R002_PATH = "docs/data/diffusion_family_r002.json"
PARENT_EXPECTATIONS = {
    "docs/data/graph_diffusion_falsifiers.json": "graph-diffusion-consensus",
    "docs/data/spectral_diffusion_energy_falsifiers.json": "spectral-diffusion-energy",
    "docs/data/conserved_mass_entropy_falsifiers.json": "conserved-mass-entropy",
}


def resolve_live_head(repository: str, branch: str) -> str:
    result = subprocess.run(
        ["git", "ls-remote", f"https://github.com/{repository}.git", f"refs/heads/{branch}"],
        check=True, capture_output=True, text=True, timeout=30,
    )
    lines = result.stdout.strip().splitlines()
    if len(lines) != 1:
        raise RuntimeError(f"expected one live ref for {repository}:{branch}")
    sha, ref = lines[0].split("\t", 1)
    if ref != f"refs/heads/{branch}" or not SHA_RE.fullmatch(sha):
        raise RuntimeError(f"malformed live ref for {repository}:{branch}")
    return sha


def fetch_json(repository: str, ref: str, path: str) -> Any:
    url = f"https://raw.githubusercontent.com/{repository}/{ref}/{path}"
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.load(response)


def _parent_error(path: str, ledger: Any, expected_id: str) -> str | None:
    if not isinstance(ledger, dict) or ledger.get("connection_id") != expected_id:
        return f"{path}: connection binding mismatch"
    cases = ledger.get("cases")
    if not isinstance(cases, list) or len(cases) != 5:
        return f"{path}: expected exactly five R001 cases"
    accepted = [c for c in cases if c.get("classification") == "in_scope" and c.get("expected", {}).get("promotion") == "accepted"]
    refused = [c for c in cases if c.get("classification") == "outside_premises" and c.get("expected", {}).get("promotion") == "refused"]
    if len(accepted) != 1 or len(refused) != 4:
        return f"{path}: expected one accepted and four refused cases"
    return None


def validate(
    manifest: Any,
    resolver: Callable[[str, str], str] = resolve_live_head,
    fetcher: Callable[[str, str, str], Any] = fetch_json,
) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    result: dict[str, Any] = {
        "repository": SCIENTIA,
        "branch": "main",
        "expected_head_sha": None,
        "live_head_sha": None,
        "family_id": None,
        "parent_ledger_count": 0,
    }
    if not isinstance(manifest, dict):
        return ["manifest must be an object"], result
    item = next(
        (row for row in manifest.get("repositories", [])
         if isinstance(row, dict) and row.get("repository") == SCIENTIA and row.get("branch") == "main"),
        None,
    )
    if item is None:
        return ["Scientia main pin is missing"], result
    if item.get("verification_mode") != "pinned_snapshot":
        errors.append("Scientia main must use pinned_snapshot")
    expected = item.get("expected_head_sha")
    result["expected_head_sha"] = expected
    if not isinstance(expected, str) or not SHA_RE.fullmatch(expected):
        return errors + ["Scientia expected_head_sha is malformed"], result

    try:
        live = resolver(SCIENTIA, "main")
        result["live_head_sha"] = live
    except Exception as exc:
        return errors + [f"Scientia live lookup failed: {exc}"], result
    if live != expected:
        errors.append(f"Scientia main expected {expected}, live head is {live}")
        return errors, result

    try:
        family = fetcher(SCIENTIA, expected, R002_PATH)
    except Exception as exc:
        return errors + [f"R002 family fetch failed: {exc}"], result
    if not isinstance(family, dict) or family.get("family_id") != "scientia.diffusion-foundation.r002":
        errors.append("R002 family identity mismatch")
    if not isinstance(family, dict) or family.get("ledger_type") != "parameterized_family_falsification":
        errors.append("R002 ledger type mismatch")
    accepted = family.get("accepted_families", []) if isinstance(family, dict) else []
    controls = family.get("boundary_controls", []) if isinstance(family, dict) else []
    counts = [row.get("fixture_count") for row in accepted if isinstance(row, dict)]
    if counts != [156, 324]:
        errors.append(f"R002 fixture counts mismatch: {counts!r}")
    if len(controls) != 4 or any(
        not isinstance(row, dict)
        or row.get("expected_classification") != "outside_premises"
        or row.get("expected_promotion") != "refused"
        for row in controls
    ):
        errors.append("R002 boundary controls are not four refused outside-premise controls")
    result["family_id"] = family.get("family_id") if isinstance(family, dict) else None
    parent_paths = family.get("parent_ledgers", []) if isinstance(family, dict) else []
    if parent_paths != list(PARENT_EXPECTATIONS):
        errors.append("R002 parent ledger inventory mismatch")
        parent_paths = list(PARENT_EXPECTATIONS)
    for path, expected_id in PARENT_EXPECTATIONS.items():
        try:
            ledger = fetcher(SCIENTIA, expected, path)
        except Exception as exc:
            errors.append(f"{path}: fetch failed: {exc}")
            continue
        error = _parent_error(path, ledger, expected_id)
        if error:
            errors.append(error)
    result["parent_ledger_count"] = len(PARENT_EXPECTATIONS)
    return errors, result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default="portfolio-ledger/portfolio-live-branch-heads-20261227.json")
    args = parser.parse_args()
    try:
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        print(json.dumps({"valid": False, "errors": [str(exc)]}, indent=2, sort_keys=True))
        return 1
    errors, observation = validate(manifest)
    print(json.dumps({
        "verifier_id": "scientia-diffusion-family-r002-consumer",
        "verifier_revision": "1.1",
        "valid": not errors,
        "observation": observation,
        "errors": errors,
    }, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
