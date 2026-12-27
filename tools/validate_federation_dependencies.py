#!/usr/bin/env python3
"""Validate public dependency declarations against exact repository checkouts."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any

SHA40 = re.compile(r"^[0-9a-f]{40}$")
SCHEMA = "public-integrity.federation-dependencies.v1"
ALLOWED_KINDS = {"stdlib", "runtime", "npm", "pnpm", "python-build"}
ALLOWED_NETWORK = {"disabled", "package-registry-only"}


def fail(message: str) -> None:
    raise ValueError(message)


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        fail(f"missing JSON file: {path}")
    except json.JSONDecodeError as exc:
        fail(f"invalid JSON in {path}: {exc}")


def validate_manifest(manifest: dict[str, Any], federation_repositories: set[str]) -> list[dict[str, Any]]:
    if manifest.get("schema_version") != SCHEMA:
        fail("unexpected federation dependency schema")
    if manifest.get("owner") != "Footloose9":
        fail("dependency manifest owner must be Footloose9")
    policy = manifest.get("policy")
    if not isinstance(policy, dict):
        fail("dependency policy is required")
    if policy.get("network_default") != "disabled":
        fail("dependency network default must be disabled")
    if policy.get("package_install_scope") != "package-registry-only":
        fail("package install scope must be package-registry-only")

    rows = manifest.get("repositories")
    if not isinstance(rows, list) or not rows:
        fail("repositories must be a non-empty list")
    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            fail("dependency repository records must be objects")
        repository = row.get("repository")
        if not isinstance(repository, str) or repository not in federation_repositories:
            fail(f"dependency repository is outside the federation: {repository!r}")
        if repository in seen:
            fail(f"duplicate dependency repository: {repository}")
        seen.add(repository)
        head = row.get("last_reviewed_head")
        if not SHA40.fullmatch(str(head or "")):
            fail(f"{repository}: last_reviewed_head must be a 40-hex SHA")
        validate_surfaces(row, repository)
        validate_cross_repository_dependencies(row, repository, federation_repositories)
    if seen != federation_repositories:
        fail("dependency manifest must cover exactly the active federation repositories")
    return rows


def validate_surfaces(row: dict[str, Any], repository: str) -> None:
    surfaces = row.get("dependency_surfaces")
    if not isinstance(surfaces, list) or not surfaces:
        fail(f"{repository}: dependency_surfaces must be non-empty")
    seen: set[str] = set()
    for surface in surfaces:
        if not isinstance(surface, dict):
            fail(f"{repository}: dependency surface must be an object")
        identifier = surface.get("id")
        if not isinstance(identifier, str) or not identifier or identifier in seen:
            fail(f"{repository}: dependency surface ids must be unique")
        seen.add(identifier)
        if surface.get("kind") not in ALLOWED_KINDS:
            fail(f"{repository}/{identifier}: unsupported dependency surface kind")
        if not isinstance(surface.get("runtime"), str) or not surface["runtime"]:
            fail(f"{repository}/{identifier}: runtime is required")
        if surface.get("network") not in ALLOWED_NETWORK:
            fail(f"{repository}/{identifier}: unsupported network scope")
        if surface.get("kind") in {"stdlib", "runtime"}:
            if surface.get("dependencies") != "none" or "manifest" in surface or "lockfile" in surface:
                fail(f"{repository}/{identifier}: runtime-only surface must declare no package files")
            if surface.get("network") != "disabled":
                fail(f"{repository}/{identifier}: runtime-only surface cannot use the network")
        elif surface.get("kind") == "npm":
            if not isinstance(surface.get("manifest"), str) or not isinstance(surface.get("lockfile"), str):
                fail(f"{repository}/{identifier}: npm surface requires manifest and lockfile")
            if surface.get("package_manager") != "npm":
                fail(f"{repository}/{identifier}: npm surface requires npm package manager")
            if surface.get("dependencies") != "manifest-and-lockfile":
                fail(f"{repository}/{identifier}: npm dependency source is incomplete")
        elif surface.get("kind") == "pnpm":
            if not isinstance(surface.get("manifest"), str) or not isinstance(surface.get("lockfile"), str):
                fail(f"{repository}/{identifier}: pnpm surface requires manifest and lockfile")
            if not str(surface.get("package_manager", "")).startswith("pnpm@"):
                fail(f"{repository}/{identifier}: pnpm version must be pinned")
            if surface.get("dependencies") != "manifest-and-lockfile":
                fail(f"{repository}/{identifier}: pnpm dependency source is incomplete")
        elif surface.get("kind") == "python-build":
            if surface.get("manifest") != "pyproject.toml":
                fail(f"{repository}/{identifier}: Python build surface requires pyproject.toml")
            if not isinstance(surface.get("build_dependencies"), list) or not surface["build_dependencies"]:
                fail(f"{repository}/{identifier}: Python build dependencies are required")
            if surface.get("dependencies") != "pyproject-build-system":
                fail(f"{repository}/{identifier}: Python build source is incomplete")


def validate_cross_repository_dependencies(
    row: dict[str, Any], repository: str, federation_repositories: set[str]
) -> None:
    dependencies = row.get("cross_repository_dependencies")
    if not isinstance(dependencies, list):
        fail(f"{repository}: cross_repository_dependencies must be a list")
    for dependency in dependencies:
        if not isinstance(dependency, dict):
            fail(f"{repository}: cross-repository dependency must be an object")
        if dependency.get("kind") != "reusable-workflow":
            fail(f"{repository}: unsupported cross-repository dependency kind")
        provider = dependency.get("repository")
        if provider not in federation_repositories:
            fail(f"{repository}: cross-repository provider is outside the federation")
        for key in ("path", "consumer_path"):
            if not isinstance(dependency.get(key), str) or not dependency[key]:
                fail(f"{repository}: cross-repository dependency requires {key}")
        if dependency.get("ref_type") != "commit" or not SHA40.fullmatch(str(dependency.get("ref", ""))):
            fail(f"{repository}: cross-repository workflow ref must be an exact commit SHA")
        if dependency.get("required") is not True:
            fail(f"{repository}: cross-repository workflow dependencies must be explicit and required")


def _git_head(root: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode:
        fail(f"unable to resolve checkout head: {root}")
    return result.stdout.strip()


def validate_checkouts(
    rows: list[dict[str, Any]],
    checkouts: Path,
    resolved_heads: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    roots: dict[str, Path] = {}
    for row in rows:
        repository = row["repository"]
        root = checkouts / repository.split("/", 1)[1]
        if not root.is_dir():
            fail(f"missing exact checkout for {repository}: {root}")
        roots[repository] = root
        if resolved_heads is not None:
            expected = resolved_heads.get(repository)
            actual = _git_head(root)
            if actual != expected:
                fail(f"{repository}: checkout head {actual} does not match resolved head {expected}")

        for surface in row["dependency_surfaces"]:
            for field in ("manifest", "lockfile"):
                value = surface.get(field)
                if value is not None and not (root / value).is_file():
                    fail(f"{repository}/{surface['id']}: missing declared {field}: {value}")

    audit: list[dict[str, Any]] = []
    for row in rows:
        repository = row["repository"]
        for dependency in row["cross_repository_dependencies"]:
            provider = dependency["repository"]
            provider_path = roots[provider] / dependency["path"]
            consumer_path = roots[repository] / dependency["consumer_path"]
            if not provider_path.is_file():
                fail(f"{repository}: missing provider dependency path: {provider}/{dependency['path']}")
            if not consumer_path.is_file():
                fail(f"{repository}: missing consumer dependency path: {dependency['consumer_path']}")
            content = consumer_path.read_text(encoding="utf-8")
            expected_use = f"{provider}/{dependency['path']}@{dependency['ref']}"
            if expected_use not in content:
                fail(f"{repository}: consumer does not pin {expected_use}")
            audit.append({
                "consumer": repository,
                "provider": provider,
                "path": dependency["path"],
                "consumer_path": dependency["consumer_path"],
                "ref": dependency["ref"],
                "status": "verified",
            })
    return audit


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("dependencies", type=Path)
    parser.add_argument("--federation-manifest", type=Path, required=True)
    parser.add_argument("--checkouts", type=Path, required=True)
    parser.add_argument("--resolved-heads", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    federation = load_json(args.federation_manifest)
    federation_rows = federation.get("active_repositories")
    if not isinstance(federation_rows, list):
        fail("federation manifest has no active repository list")
    repositories = {row["repository"] for row in federation_rows}
    manifest = load_json(args.dependencies)
    rows = validate_manifest(manifest, repositories)
    resolved_rows = load_json(args.resolved_heads)
    if not isinstance(resolved_rows, list):
        fail("resolved heads must be a list")
    resolved = {row["repository"]: row["head"] for row in resolved_rows}
    if set(resolved) != repositories or any(not SHA40.fullmatch(str(head)) for head in resolved.values()):
        fail("resolved heads do not exactly cover the federation")
    cross_repository_audit = validate_checkouts(rows, args.checkouts, resolved)
    result = {
        "schema": "public-integrity.federation-dependency-audit.v1",
        "dependency_schema": SCHEMA,
        "repository_count": len(rows),
        "surface_count": sum(len(row["dependency_surfaces"]) for row in rows),
        "cross_repository_dependency_count": len(cross_repository_audit),
        "network_scopes": sorted({surface["network"] for row in rows for surface in row["dependency_surfaces"]}),
        "cross_repository_dependencies": cross_repository_audit,
        "status": "verified",
    }
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
