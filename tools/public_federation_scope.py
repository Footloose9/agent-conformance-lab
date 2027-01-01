"""Resolve the public-only federation scope from its revision-bound manifest."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import re
import urllib.error
import urllib.request
from pathlib import Path

try:
    from tools.public_integrity_observer import NoRedirect
except ModuleNotFoundError:  # dynamic repository-local module loading
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

MANIFEST = Path(__file__).resolve().parents[1] / "registry" / "federation-manifest-v1.json"
OWNER = "Footloose9"
SCHEMA = "public-integrity.federation-manifest.v1"
NAME = re.compile(r"Footloose9/[A-Za-z0-9_.-]+")


def repository_names(manifest):
    """Validate the scope without using credentials or contacting repositories."""
    if not isinstance(manifest, dict) or manifest.get("schema_version") != SCHEMA:
        raise ValueError("invalid federation schema")
    if manifest.get("owner") != OWNER or manifest.get("repository_visibility") != "public":
        raise ValueError("federation must be explicitly public-only and owner-scoped")
    rows = manifest.get("active_repositories")
    if not isinstance(rows, list) or not rows:
        raise ValueError("empty federation scope")
    names = []
    for row in rows:
        name = row.get("repository") if isinstance(row, dict) else None
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise ValueError("invalid repository identity")
        names.append(name)
    if len({name.casefold() for name in names}) != len(names):
        raise ValueError("duplicate repository identity")
    control_plane = manifest.get("control_plane")
    central = control_plane.get("repository") if isinstance(control_plane, dict) else None
    if central not in names:
        raise ValueError("missing control-plane repository")
    return tuple(sorted(names, key=str.casefold))


def public_metadata(name):
    """Use an anonymous, non-redirecting request; private repositories are inaccessible."""
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise ValueError("invalid repository identity")
    request = urllib.request.Request(
        "https://api.github.com/repos/" + name,
        headers={"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"},
    )
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as response:
        return json.load(response)


def verify_public(names, fetch=None):
    """Fail closed before admitting any scope if any row is not publicly visible."""
    if fetch is None:
        observed = read_public_inventory()
        if any(name.casefold() not in observed for name in names):
            raise ValueError("repository scope contains a name not verified public")
        return names
    for name in names:
        metadata = fetch(name)
        if (not isinstance(metadata, dict)
                or metadata.get("full_name", "").casefold() != name.casefold()
                or metadata.get("private") is not False
                or metadata.get("visibility") != "public"):
            raise ValueError("repository is not verified public: " + name)
    return names


def public_inventory(page):
    """Public owner inventory only; never query the authenticated user repository list."""
    url = f"https://api.github.com/users/{OWNER}/repos?type=owner&per_page=100&page={page}"
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    # The /users/{owner}/repos endpoint lists only public repositories even with auth.
    # Use the existing read-only workflow token to avoid shared anonymous rate limits.
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    opener = urllib.request.build_opener(NoRedirect())
    request = urllib.request.Request(url, headers=headers)
    try:
        with opener.open(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        # Public inventory is authorization-independent.  A workflow token is
        # an optimization for rate limits, not an admission requirement.
        if not token or error.code not in (401, 403):
            raise
        anonymous = urllib.request.Request(
            url,
            headers={"Accept": "application/vnd.github+json",
                     "X-GitHub-Api-Version": "2022-11-28"},
        )
        with opener.open(anonymous, timeout=30) as response:
            return json.load(response)


def read_public_inventory(fetch=public_inventory):
    observed = set()
    page = 1
    while True:
        rows = fetch(page)
        if not isinstance(rows, list):
            raise ValueError("invalid public repository inventory")
        for row in rows:
            name = row.get("full_name") if isinstance(row, dict) else None
            if (not isinstance(name, str) or not NAME.fullmatch(name)
                    or row.get("private") is not False or row.get("visibility") != "public"):
                raise ValueError("unexpected non-public repository inventory entry")
            normalized = name.casefold()
            if normalized in observed:
                raise ValueError("duplicate public repository observation")
            observed.add(normalized)
        if len(rows) < 100:
            break
        page += 1
    return observed


def verify_inventory(manifest, fetch=public_inventory):
    active = repository_names(manifest)
    auxiliary = manifest.get("public_auxiliary_repositories")
    if not isinstance(auxiliary, list):
        raise ValueError("public auxiliary inventory must be explicitly classified")
    declared = list(active)
    for row in auxiliary:
        name = row.get("repository") if isinstance(row, dict) else None
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise ValueError("invalid auxiliary repository identity")
        declared.append(name)
    expected = {name.casefold() for name in declared}
    if len(expected) != len(declared):
        raise ValueError("duplicate or overlapping public repository classification")
    observed = read_public_inventory(fetch)
    if observed != expected:
        raise ValueError("public inventory drift: unclassified="
                         + ",".join(sorted(observed - expected))
                         + "; missing=" + ",".join(sorted(expected - observed)))
    return active


def verify_public_git(manifest):
    """Verify manifest-listed repositories without depending on the REST quota."""
    names = list(repository_names(manifest))
    auxiliary = manifest.get("public_auxiliary_repositories")
    if not isinstance(auxiliary, list):
        raise ValueError("public auxiliary inventory must be explicitly classified")
    for row in auxiliary:
        name = row.get("repository") if isinstance(row, dict) else None
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise ValueError("invalid auxiliary repository identity")
        names.append(name)
    if len({name.casefold() for name in names}) != len(names):
        raise ValueError("duplicate or overlapping public repository classification")
    for name in names:
        try:
            subprocess.run(
                ["git", "ls-remote", "--exit-code", "https://github.com/" + name + ".git", "HEAD"],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                timeout=30,
                env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
            )
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            raise ValueError("public repository unavailable: " + name) from error


def load_names(path=MANIFEST):
    return repository_names(json.loads(Path(path).read_text(encoding="utf-8")))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    try:
        names = verify_inventory(manifest)
    except urllib.error.HTTPError as error:
        if error.code != 403 or "rate limit" not in str(error).lower():
            raise
        verify_public_git(manifest)
        names = repository_names(manifest)
        print(
            "::warning::public inventory enumeration deferred because the GitHub REST quota is exhausted; "
            "manifest-listed public repositories were verified over Git",
            file=sys.stderr,
        )
    print(json.dumps([name.split("/", 1)[1] for name in names], separators=(",", ":")))


if __name__ == "__main__":
    main()
