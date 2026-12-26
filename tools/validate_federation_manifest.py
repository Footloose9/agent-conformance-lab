#!/usr/bin/env python3
"""Validate the Public Integrity federation manifest and build its dogfood plan.

This validator is deliberately contract-only. It inventories exact producer and
consumer identities and refuses malformed or ambiguous capability declarations.
It does not execute repository-declared commands and does not promote changes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

SHA40 = re.compile(r"^[0-9a-f]{40}$")
ALLOWED_SIDE_EFFECTS = {"none", "local-output-only", "isolated-install-only", "manual-opt-in"}
SCHEMA = "public-integrity.federation-manifest.v1"
CAP_SCHEMA = "public-integrity.federation-capabilities.v1"


def fail(message: str) -> None:
    raise ValueError(message)


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        fail(f"missing JSON file: {path}")
    except json.JSONDecodeError as exc:
        fail(f"invalid JSON in {path}: {exc}")


def validate_manifest(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    if manifest.get("schema_version") != SCHEMA:
        fail("unexpected federation manifest schema")
    owner = manifest.get("owner")
    if not isinstance(owner, str) or not owner:
        fail("manifest owner is required")
    rows = manifest.get("active_repositories")
    if not isinstance(rows, list) or not rows:
        fail("active_repositories must be a non-empty list")

    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            fail("repository records must be objects")
        repo = row.get("repository")
        if not isinstance(repo, str) or not repo.startswith(owner + "/"):
            fail(f"repository is outside the declared owner: {repo!r}")
        if repo in seen:
            fail(f"duplicate repository: {repo}")
        seen.add(repo)
        if row.get("capability_manifest") != "federation-capabilities.json":
            fail(f"{repo}: unexpected capability manifest path")
        if row.get("profile") != "conformance-profile.json":
            fail(f"{repo}: unexpected profile path")
        if not SHA40.fullmatch(str(row.get("reviewed_head", ""))):
            fail(f"{repo}: reviewed_head must be a 40-hex SHA")

    policy = manifest.get("dogfood_policy")
    if not isinstance(policy, dict) or policy.get("matrix") != "directed":
        fail("dogfood_policy must declare a directed matrix")
    if policy.get("initial_mode") != "contract-only":
        fail("initial dogfood mode must remain contract-only")
    if policy.get("promotion") != "never implicit; requires exact-head validation and explicit promotion authority":
        fail("dogfood promotion policy is too permissive")
    return rows


def validate_capabilities(capabilities: dict[str, Any], expected_repo: str) -> list[dict[str, Any]]:
    if capabilities.get("schema_version") != CAP_SCHEMA:
        fail(f"{expected_repo}: unexpected capability schema")
    if capabilities.get("repository") != expected_repo:
        fail(f"{expected_repo}: capability repository identity mismatch")
    if capabilities.get("default_branch") != "main":
        fail(f"{expected_repo}: default branch must be main")
    surfaces = capabilities.get("surfaces")
    if not isinstance(surfaces, list) or not surfaces:
        fail(f"{expected_repo}: surfaces must be non-empty")
    for surface in surfaces:
        if not isinstance(surface, dict) or not surface.get("kind") or not surface.get("path"):
            fail(f"{expected_repo}: malformed capability surface")
    rows = capabilities.get("capabilities")
    if not isinstance(rows, list) or not rows:
        fail(f"{expected_repo}: capabilities must be non-empty")
    ids: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            fail(f"{expected_repo}: capability record must be an object")
        identifier = row.get("id")
        if not isinstance(identifier, str) or not identifier or identifier in ids:
            fail(f"{expected_repo}: duplicate or missing capability id")
        ids.add(identifier)
        if not row.get("kind") or not row.get("path") or not row.get("runtime"):
            fail(f"{expected_repo}/{identifier}: kind, path, and runtime are required")
        if not row.get("command") and not row.get("command_template"):
            fail(f"{expected_repo}/{identifier}: command or command_template is required")
        if row.get("side_effects") not in ALLOWED_SIDE_EFFECTS:
            fail(f"{expected_repo}/{identifier}: undeclared side-effect class")
    dogfood = capabilities.get("dogfood")
    if not isinstance(dogfood, dict) or dogfood.get("mode") != "contract-first":
        fail(f"{expected_repo}: dogfood mode must be contract-first")
    return rows


def build_plan(manifest: dict[str, Any], capability_rows: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    repos = [row["repository"] for row in manifest["active_repositories"]]
    pairs = []
    for producer in repos:
        for consumer in repos:
            producer_caps = sorted(capability_rows.get(producer, []), key=lambda row: row["id"])
            identity = hashlib.sha256(
                ("public-integrity.dogfood-pair.v1\n" + producer + "\n" + consumer + "\n" +
                 ",".join(row["id"] for row in producer_caps) + "\n").encode()
            ).hexdigest()
            pairs.append({
                "identity": identity,
                "producer": producer,
                "consumer": consumer,
                "producer_capabilities": [row["id"] for row in producer_caps],
                "mode": "contract-only",
                "status": "ready" if producer in capability_rows else "missing-capability-manifest",
                "execution_authority": "Public Integrity dispatch after contract qualification"
            })
    return {
        "schema": "public-integrity.federation-dogfood-plan.v1",
        "manifest_schema": manifest["schema_version"],
        "repository_count": len(repos),
        "pair_count": len(pairs),
        "include_self_tests": bool(manifest["dogfood_policy"].get("include_self_tests")),
        "execution_mode": "contract-only",
        "promotion": "never implicit",
        "pairs": pairs,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--capability-dir", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    manifest = load_json(args.manifest)
    rows = validate_manifest(manifest)
    capability_rows: dict[str, list[dict[str, Any]]] = {}
    if args.capability_dir:
        for row in rows:
            repo = row["repository"]
            slug = repo.split("/", 1)[1]
            path = args.capability_dir / slug / row["capability_manifest"]
            capability_rows[repo] = validate_capabilities(load_json(path), repo)

    plan = build_plan(manifest, capability_rows)
    rendered = json.dumps(plan, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
