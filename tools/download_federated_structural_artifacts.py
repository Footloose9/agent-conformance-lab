#!/usr/bin/env python3
"""Download and digest-check the artifacts named by a federated evidence index."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import (
    HTTPRedirectHandler,
    Request,
    build_opener,
)


class CrossHostRedirectWithoutAuthorization(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is not None and urlparse(req.full_url).netloc != urlparse(newurl).netloc:
            redirected.headers.pop("Authorization", None)
        return redirected


def download(repo: str, token: str, artifact_id: int, destination: Path) -> None:
    url = f"https://api.github.com/repos/{repo}/actions/artifacts/{artifact_id}/zip"
    request = Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "agent-conformance-lab-artifact-reconciler",
        },
    )
    opener = build_opener(CrossHostRedirectWithoutAuthorization)
    with opener.open(request, timeout=60) as response:
        destination.write_bytes(response.read())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    token = os.environ.get("GH_TOKEN")
    if not token:
        raise SystemExit("GH_TOKEN is required")
    index = json.loads(args.index.read_text(encoding="utf-8"))
    args.output.mkdir(parents=True, exist_ok=True)
    for entry in sorted(index["entries"], key=lambda row: row["entry_id"]):
        artifact = entry["artifact"]
        path = args.output / f"{entry['entry_id'].replace('/', '__')}.zip"
        download(args.repository, token, artifact["artifact_id"], path)
        observed = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
        if observed != artifact["archive_digest"]:
            raise ValueError(f"{entry['entry_id']}: downloaded archive digest mismatch")
        print(f"{entry['entry_id']}={path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
