#!/usr/bin/env python3
"""Audit immutable Action references in every public federation repository."""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import tempfile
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




GIT_TIMEOUT_SECONDS = 120


def git_command(args, cwd):
    environment = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=GIT_TIMEOUT_SECONDS,
        env=environment,
    )


def default_branch(repository):
    with tempfile.TemporaryDirectory() as tmp:
        result = git_command(
            ["ls-remote", "--symref", f"https://github.com/{repository}.git", "HEAD"],
            tmp,
        )
    for line in result.stdout.splitlines():
        fields = line.split()
        if len(fields) == 3 and fields[0] == "ref:" and fields[2] == "HEAD":
            prefix = "refs/heads/"
            if fields[1].startswith(prefix):
                return fields[1][len(prefix):]
    raise AuditError(f"{repository}: unresolved default branch")


def local_action_files(root: Path) -> list[tuple[str, str]]:
    files: list[tuple[str, str]] = []
    for directory, allowed in (
        (root / ".github" / "workflows", {".yml", ".yaml"}),
        (root / ".github" / "actions", None),
    ):
        if not directory.is_dir():
            continue
        for path in sorted(directory.rglob("*")):
            if not path.is_file():
                continue
            if allowed is not None and path.suffix not in allowed:
                continue
            if allowed is None and path.name not in {"action.yml", "action.yaml"}:
                continue
            files.append((
                path.relative_to(root).as_posix(),
                path.read_text(encoding="utf-8"),
            ))
    return files


def audit_snapshot(repository: str, root: Path, branch: str) -> dict[str, object]:
    files = local_action_files(root)
    lock_path = root / ".github" / "workflows" / "actions.lock"
    lockfile = lock_path.read_text(encoding="utf-8") if lock_path.is_file() else None
    errors = validate_workflow_texts(files, lockfile)
    if lockfile is None and any(
        path.startswith(".github/workflows/") and "uses:" in text
        for path, text in files
    ):
        errors.append({
            "path": ".github/workflows/actions.lock",
            "line": 0,
            "reference": "actions.lock",
            "reason": "workflow action lockfile is missing",
        })
    return {
        "repository": repository,
        "ref": branch,
        "action_file_count": len(files),
        "errors": errors,
    }

def audit_repository(
    repository: str,
    token: str,
    ref: str | None,
    local_root: Path | None = None,
) -> dict[str, object]:
    branch = ref if ref else default_branch(repository)
    if local_root is not None:
        return audit_snapshot(repository, local_root, branch)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        git_command(["init"], root)
        git_command(["remote", "add", "origin", f"https://github.com/{repository}.git"], root)
        git_command(["fetch", "--depth=1", "--no-tags", "origin", branch], root)
        git_command(["checkout", "--detach", "FETCH_HEAD"], root)
        return audit_snapshot(repository, root, branch)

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
    results = []
    for repository in scope:
        central = repository == args.central_repository
        results.append(
            audit_repository(
                repository,
                token,
                args.central_ref if central else None,
                Path.cwd() if central else None,
            )
        )
    errors = [error for result in results for error in result["errors"]]
    print(json.dumps({"schema": "public-integrity.public-action-pin-audit.v1", "repositories": results, "error_count": len(errors)}, sort_keys=True))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
