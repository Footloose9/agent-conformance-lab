#!/usr/bin/env python3
"""Verify pinned snapshots and deterministic live branch observations."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Callable

SHA_RE = re.compile(r"^[0-9a-f]{40}$")
VERIFICATION_MODES = {"pinned_snapshot", "live_only"}


def resolve_live_head(repository: str, branch: str) -> str:
    result = subprocess.run(
        [
            "git",
            "ls-remote",
            f"https://github.com/{repository}.git",
            f"refs/heads/{branch}",
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    line = result.stdout.strip().splitlines()
    if len(line) != 1:
        raise RuntimeError(
            f"expected one live ref for {repository}:{branch}, got {len(line)}"
        )
    sha, ref = line[0].split("\t", 1)
    if ref != f"refs/heads/{branch}" or not SHA_RE.fullmatch(sha):
        raise RuntimeError(f"malformed live ref for {repository}:{branch}")
    return sha


def expand_scope(manifest: Any, source_path: Path) -> dict[str, Any]:
    """Expand an empty observation ledger from the central federation manifest."""
    repositories = manifest.get("repositories")
    if isinstance(repositories, list) and repositories:
        return manifest
    scope_ref = manifest.get("scope_manifest")
    if not isinstance(scope_ref, str) or not scope_ref:
        return manifest
    scope_path = Path(scope_ref)
    if not scope_path.is_absolute():
        scope_path = source_path.parent / scope_path
    scope = json.loads(scope_path.read_text(encoding="utf-8"))
    if scope.get("schema_version") != "public-integrity.federation-manifest.v1":
        raise ValueError("scope manifest has an unexpected schema")
    active = scope.get("active_repositories")
    if not isinstance(active, list) or not active:
        raise ValueError("scope manifest has no active repositories")
    branch = manifest.get("branch", "main")
    retained = manifest.get("retained_reviewed_heads", {})
    if not isinstance(retained, dict):
        raise ValueError("retained_reviewed_heads must be an object")
    generated = []
    for row in active:
        repository = row.get("repository")
        if not isinstance(repository, str) or not repository:
            raise ValueError("scope manifest contains an invalid repository")
        item = {
            "repository": repository,
            "branch": branch,
            "verification_mode": "live_only",
            "expected_head_sha": None,
        }
        if repository in retained:
            item["retained_reviewed_head_sha"] = retained[repository]
        generated.append(item)
    expanded = dict(manifest)
    expanded["repositories"] = generated
    return expanded


def validate(
    manifest: Any,
    resolver: Callable[[str, str], str] = resolve_live_head,
) -> tuple[list[str], list[dict[str, Any]]]:
    errors: list[str] = []
    observations: list[dict[str, Any]] = []

    if not isinstance(manifest, dict):
        return ["manifest must be an object"], observations
    if manifest.get("schema_version") != "1.0":
        errors.append("schema_version must equal 1.0")
    if manifest.get("manifest_type") != "portfolio_live_branch_head_manifest":
        errors.append("manifest_type must equal portfolio_live_branch_head_manifest")

    repositories = manifest.get("repositories")
    if not isinstance(repositories, list) or not repositories:
        return errors + ["repositories must be a non-empty array"], observations

    seen: set[tuple[str, str]] = set()
    for index, item in enumerate(repositories):
        prefix = f"repositories[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix} must be an object")
            continue

        repository = item.get("repository")
        branch = item.get("branch")
        mode = item.get("verification_mode", "pinned_snapshot")
        expected = item.get("expected_head_sha")
        retained = item.get("retained_reviewed_head_sha")
        if not isinstance(repository, str) or not repository:
            errors.append(f"{prefix}.repository must be non-empty")
            continue
        if not isinstance(branch, str) or not branch:
            errors.append(f"{prefix}.branch must be non-empty")
            continue
        if mode not in VERIFICATION_MODES:
            errors.append(
                f"{prefix}.verification_mode must be one of "
                f"{sorted(VERIFICATION_MODES)}"
            )
            continue

        key = (repository, branch)
        if key in seen:
            errors.append(f"duplicate branch observation: {repository}:{branch}")
        seen.add(key)

        if mode == "pinned_snapshot":
            if not isinstance(expected, str) or not SHA_RE.fullmatch(expected):
                errors.append(f"{prefix}.expected_head_sha is malformed")
                continue
        elif expected is not None:
            errors.append(
                f"{prefix}.expected_head_sha must be null or absent for live_only"
            )
            continue
        if retained is not None and (
            not isinstance(retained, str) or not SHA_RE.fullmatch(retained)
        ):
            errors.append(f"{prefix}.retained_reviewed_head_sha is malformed")
            continue

        try:
            live = resolver(repository, branch)
        except Exception as exc:
            errors.append(f"{repository}:{branch}: live lookup failed: {exc}")
            continue

        observation: dict[str, Any] = {
            "repository": repository,
            "branch": branch,
            "verification_mode": mode,
            "expected_head_sha": expected,
            "retained_reviewed_head_sha": retained,
            "live_head_sha": live,
            "matches": "true" if mode == "live_only" else str(live == expected).lower(),
        }
        observations.append(observation)

        if mode == "pinned_snapshot" and live != expected:
            errors.append(
                f"{repository}:{branch}: expected {expected}, live head is {live}"
            )

    return errors, observations


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--manifest",
        default="portfolio-ledger/portfolio-live-branch-heads-20261227.json",
    )
    args = parser.parse_args()

    try:
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    except FileNotFoundError:
        result = {"valid": False, "errors": ["manifest not found"], "observations": []}
        print(json.dumps(result, indent=2, sort_keys=True))
        return 1
    except json.JSONDecodeError as exc:
        result = {"valid": False, "errors": [f"invalid JSON: {exc}"], "observations": []}
        print(json.dumps(result, indent=2, sort_keys=True))
        return 1

    try:
        manifest = expand_scope(manifest, Path(args.manifest))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        result = {"valid": False, "errors": [f"scope expansion failed: {exc}"], "observations": []}
        print(json.dumps(result, indent=2, sort_keys=True))
        return 1

    errors, observations = validate(manifest)
    result = {
        "verifier_id": "portfolio-live-branch-head-verifier",
        "verifier_revision": "1.3",
        "valid": not errors,
        "observation_count": len(observations),
        "observations": observations,
        "errors": errors,
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
