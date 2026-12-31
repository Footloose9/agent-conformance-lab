#!/usr/bin/env python3
"""Audit immutable Action references in every public federation repository."""
from __future__ import annotations

import argparse
import base64
import json
import os
import urllib.parse
import urllib.request
from urllib.error import HTTPError
from pathlib import Path

try:
    from tools.validate_workflow_action_pins import validate_workflow_texts
except ModuleNotFoundError:  # direct script execution from the tools directory
    from validate_workflow_action_pins import validate_workflow_texts
OWNER = "Footloose9"
SCHEMA = "public-integrity.federation-manifest.v1"
API = "https://api.github.com"


class AuditError(RuntimeError):
    pass


def api_json(path: str, token: str) -> object:
    request = urllib.request.Request(
        API + path,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def raw_text(url: str) -> str:
    request = urllib.request.Request(url, headers={"Accept": "text/plain"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def load_scope(path: Path) -> list[str]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != SCHEMA:
        raise AuditError("unexpected federation manifest schema")
    if manifest.get("owner") != OWNER or manifest.get("repository_visibility") != "public":
        raise AuditError("federation scope is not explicitly public-only")
    rows = manifest.get("active_repositories", []) + manifest.get("public_auxiliary_repositories", [])
    repositories = [row.get("repository") for row in rows if isinstance(row, dict)]
    if not repositories or any(not isinstance(value, str) or not value.startswith(f"{OWNER}/") for value in repositories):
        raise AuditError("manifest contains an invalid public repository")
    return sorted(set(repositories))


def audit_repository(repository: str, token: str, ref: str | None) -> dict[str, object]:
    metadata = api_json(f"/repos/{repository}", token)
    if metadata.get("private") is not False or metadata.get("visibility") != "public":
        raise AuditError(f"{repository}: repository is not public")
    branch = ref if ref else metadata.get("default_branch", "main")
    encoded = urllib.parse.quote(".github/workflows", safe="")
    try:
        listing = api_json(f"/repos/{repository}/contents/{encoded}?ref={urllib.parse.quote(branch, safe='')}", token)
    except HTTPError as error:
        if error.code == 404:
            return {"repository": repository, "ref": branch, "workflow_count": 0, "errors": []}
        raise
    if not isinstance(listing, list):
        raise AuditError(f"{repository}: workflow directory response is not a list")
    files: list[tuple[str, str]] = []
    for item in listing:
        if item.get("type") != "file" or item.get("name", "").rsplit(".", 1)[-1] not in {"yml", "yaml"}:
            continue
        files.append((item["path"], raw_text(item["download_url"])))
    errors = validate_workflow_texts(files)
    return {"repository": repository, "ref": branch, "workflow_count": len(files), "errors": errors}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=Path("registry/federation-manifest-v1.json"))
    parser.add_argument("--central-repository", default=f"{OWNER}/agent-conformance-lab")
    parser.add_argument("--central-ref", default="main")
    args = parser.parse_args()
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN or GH_TOKEN is required")
    scope = load_scope(args.manifest)
    results = [
        audit_repository(repository, token, args.central_ref if repository == args.central_repository else None)
        for repository in scope
    ]
    errors = [error for result in results for error in result["errors"]]
    print(json.dumps({"schema": "public-integrity.public-action-pin-audit.v1", "repositories": results, "error_count": len(errors)}, sort_keys=True))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
