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
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except HTTPError as error:
        # All audited repositories are public.  The token is useful for rate
        # limits but must not turn a public-read audit into an authorization
        # prerequisite.
        if error.code not in (401, 403):
            raise
        anonymous = urllib.request.Request(
            API + path,
            headers={
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        with urllib.request.urlopen(anonymous, timeout=30) as response:
            return json.load(response)


def raw_text(url: str) -> str:
    request = urllib.request.Request(url, headers={"Accept": "text/plain"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def content_text(repository: str, path: str, ref: str, token: str) -> str:
    encoded = urllib.parse.quote(path, safe="")
    payload = api_json(f"/repos/{repository}/contents/{encoded}?ref={urllib.parse.quote(ref, safe='')}", token)
    if not isinstance(payload, dict) or payload.get("encoding") != "base64":
        raise AuditError(f"{repository}: content response for {path} is not base64")
    return base64.b64decode("".join(str(payload.get("content", "")).split())).decode("utf-8")


def action_files(repository: str, directory: str, ref: str, token: str) -> list[tuple[str, str]]:
    encoded = urllib.parse.quote(directory, safe="")
    try:
        listing = api_json(f"/repos/{repository}/contents/{encoded}?ref={urllib.parse.quote(ref, safe='')}", token)
    except HTTPError as error:
        if error.code == 404:
            return []
        raise
    if not isinstance(listing, list):
        raise AuditError(f"{repository}: {directory} response is not a directory list")
    files: list[tuple[str, str]] = []
    for item in listing:
        path = item.get("path", "")
        if item.get("type") == "dir":
            files.extend(action_files(repository, path, ref, token))
        elif item.get("type") == "file":
            name = str(item.get("name", ""))
            if directory.startswith(".github/workflows") and name.rsplit(".", 1)[-1] not in {"yml", "yaml"}:
                continue
            if directory.startswith(".github/actions") and name not in {"action.yml", "action.yaml"}:
                continue
            files.append((path, content_text(repository, path, ref, token)))
    return files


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
    files = action_files(repository, ".github/workflows", branch, token)
    files.extend(action_files(repository, ".github/actions", branch, token))
    try:
        lockfile = content_text(repository, ".github/workflows/actions.lock", branch, token)
    except HTTPError as error:
        if error.code == 404:
            lockfile = None
        else:
            raise
    errors = validate_workflow_texts(files, lockfile)
    if lockfile is None and any(path.startswith(".github/workflows/") and "uses:" in text for path, text in files):
        errors.append({"path": ".github/workflows/actions.lock", "line": 0,
                       "reference": "actions.lock", "reason": "workflow action lockfile is missing"})
    return {"repository": repository, "ref": branch, "action_file_count": len(files), "errors": errors}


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
