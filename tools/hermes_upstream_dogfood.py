"""Run a deterministic dogfood pass for a revision-pinned Hermes contribution.

This tool is read-only with respect to both repositories. It fetches one exact
public upstream revision, runs an allowlisted source suite, runs the local
repository contract tests, and emits a receipt that binds every result to the
same upstream revision and local GitHub SHA.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SCHEMA = "public-integrity.hermes-upstream-dogfood.v1"
RECEIPT_SCHEMA = "public-integrity.hermes-upstream-dogfood-receipt.v1"
SHA = re.compile(r"^[0-9a-f]{40}$")
ALLOWED_REPOSITORIES = {
    "NousResearch/hermes-agent": {
        "local-runtime": (
            (
                "source_compile",
                ("python3", "-m", "compileall", "-q", "agent", "gateway", "hermes_cli"),
            ),
            (
                "source_native_tests",
                (
                    "bash",
                    "scripts/run_tests.sh",
                    "tests/hermes_cli/test_context_policy.py",
                    "tests/hermes_cli/test_local_growth.py",
                    "tests/hermes_cli/test_catalog_json.py",
                    "tests/hermes_cli/test_local_gpu_query_multirow.py",
                    "tests/hermes_cli/test_local_external_draft.py",
                ),
            ),
        ),
    },
    "NousResearch/hermes-agent-self-evolution": {
        "verification-evidence": (
            (
                "source_dependencies",
                (
                    "python3",
                    "-m",
                    "pip",
                    "install",
                    "--disable-pip-version-check",
                    "--no-input",
                    "--quiet",
                    "-e",
                    ".[dev]",
                ),
            ),
            (
                "source_compile",
                ("python3", "-m", "compileall", "-q", "evolution", "tests"),
            ),
            (
                "source_native_tests",
                (
                    "python3",
                    "-m",
                    "pytest",
                    "tests/verification/test_evidence_exposure.py",
                    "-q",
                ),
            ),
        ),
        "targets-search": (
            (
                "source_dependencies",
                (
                    "python3",
                    "-m",
                    "pip",
                    "install",
                    "--disable-pip-version-check",
                    "--no-input",
                    "--quiet",
                    "-e",
                    ".[dev]",
                ),
            ),
            (
                "source_compile",
                ("python3", "-m", "compileall", "-q", "evolution", "tests"),
            ),
            (
                "source_native_tests",
                ("python3", "-m", "pytest", "tests/targets/test_targets.py", "-q"),
            ),
        ),
    },
}

# The canonical repository identifies the project under review. A fork is
# separately pinned because an open pull request's head may not be reachable
# from the canonical repository by SHA alone.
ALLOWED_SOURCE_REPOSITORIES = {
    "NousResearch/hermes-agent": {
        "NousResearch/hermes-agent",
    },
    "NousResearch/hermes-agent-self-evolution": {
        "Codebank-Pranav-Tej-Ch-Network/hermes-agent-self-evolution",
        "Wrestle7/hermes-agent-self-evolution",
    },
}


class DogfoodError(ValueError):
    """Raised when a dogfood manifest is not admissible."""


def _full_sha(value: Any, field: str) -> str:
    if not isinstance(value, str) or not SHA.fullmatch(value.lower()):
        raise DogfoodError(f"{field} must be a full lowercase commit SHA")
    return value.lower()


def validate_manifest(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or value.get("schema") != SCHEMA:
        raise DogfoodError("unsupported dogfood manifest schema")

    repository = value.get("upstream_repository")
    if not isinstance(repository, str) or repository not in ALLOWED_REPOSITORIES:
        raise DogfoodError("upstream repository is not allowlisted")

    source_repository = value.get("source_repository", repository)
    if (
        not isinstance(source_repository, str)
        or source_repository not in ALLOWED_SOURCE_REPOSITORIES[repository]
    ):
        raise DogfoodError("source repository is not allowlisted for the upstream repository")

    revision = _full_sha(value.get("upstream_revision"), "upstream_revision")
    contribution_id = value.get("contribution_id")
    if not isinstance(contribution_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]+", contribution_id):
        raise DogfoodError("invalid contribution_id")

    pull_request = value.get("upstream_pull_request")
    if type(pull_request) is not int or pull_request <= 0:
        raise DogfoodError("upstream_pull_request must be a positive integer")

    suite = value.get("suite")
    if not isinstance(suite, str) or suite not in ALLOWED_REPOSITORIES[repository]:
        raise DogfoodError("suite is not allowlisted for the repository")

    claim = value.get("claim")
    if not isinstance(claim, str) or not claim.strip():
        raise DogfoodError("claim is required")

    required_checks = value.get("required_checks")
    if not isinstance(required_checks, list) or not required_checks:
        raise DogfoodError("required_checks must be a nonempty list")
    if not all(isinstance(item, str) and item.strip() for item in required_checks):
        raise DogfoodError("required_checks must contain nonempty strings")

    return {
        **value,
        "upstream_repository": repository,
        "source_repository": source_repository,
        "upstream_revision": revision,
        "contribution_id": contribution_id,
        "upstream_pull_request": pull_request,
        "suite": suite,
        "required_checks": sorted(set(required_checks)),
    }


def _run(command: tuple[str, ...], cwd: Path, log_path: Path, timeout: int) -> dict[str, Any]:
    allowed_names = (
        "PATH",
        "HOME",
        "TMPDIR",
        "TMP",
        "TEMP",
        "USER",
        "CI",
        "GITHUB_ACTIONS",
    )
    environment = {
        name: os.environ[name]
        for name in allowed_names
        if os.environ.get(name)
    }
    environment.update({
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_NOSYSTEM": "1",
        "PYTHONHASHSEED": "0",
        "TZ": "UTC",
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "CI": "true",
    })
    result = subprocess.run(
        list(command),
        cwd=cwd,
        env=environment,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
        check=False,
    )
    output = result.stdout or ""
    log_path.write_text(output, encoding="utf-8")
    return {
        "command": list(command),
        "status": "success" if result.returncode == 0 else "failed",
        "returncode": result.returncode,
        "log": log_path.name,
        "log_sha256": hashlib.sha256(output.encode("utf-8")).hexdigest(),
    }


def dogfood(manifest_path: str | Path, destination_root: str | Path, local_revision: str, output_dir: str | Path) -> dict[str, Any]:
    manifest = validate_manifest(json.loads(Path(manifest_path).read_text(encoding="utf-8")))
    local_revision = _full_sha(local_revision, "local_revision")
    destination = Path(destination_root).resolve()
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    receipt: dict[str, Any] = {
        "schema": RECEIPT_SCHEMA,
        "contribution_id": manifest["contribution_id"],
        "upstream_repository": manifest["upstream_repository"],
        "source_repository": manifest["source_repository"],
        "upstream_revision": manifest["upstream_revision"],
        "upstream_pull_request": manifest["upstream_pull_request"],
        "suite": manifest["suite"],
        "local_repository": "Footloose9/agent-conformance-lab",
        "local_revision": local_revision,
        "claim": manifest["claim"],
        "checks": [],
        "status": "failed",
    }

    try:
        with tempfile.TemporaryDirectory(prefix="hermes-upstream-dogfood-") as temporary:
            checkout = Path(temporary) / "upstream"
            subprocess.run(["git", "init", "-q", str(checkout)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(checkout),
                    "fetch",
                    "--quiet",
                    "--no-tags",
                    "--depth=1",
                    f"https://github.com/{manifest['source_repository']}.git",
                    manifest["upstream_revision"],
                ],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env={
                    name: os.environ[name]
                    for name in ("PATH", "HOME", "TMPDIR", "TMP", "TEMP")
                    if os.environ.get(name)
                }
                | {"GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1"},
            )
            subprocess.run(
                ["git", "-C", str(checkout), "checkout", "--quiet", "--detach", "FETCH_HEAD"],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            actual = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip()
            if actual != manifest["upstream_revision"]:
                raise DogfoodError("fetched revision does not match the manifest")

            for name, command in ALLOWED_REPOSITORIES[manifest["upstream_repository"]][manifest["suite"]]:
                receipt["checks"].append(
                    {"name": name, **_run(command, checkout, output / f"{name}.log", timeout=1200)}
                )

            destination_check = (
                "destination_contract",
                (
                    "python3",
                    "-m",
                    "unittest",
                    "discover",
                    "-s",
                    "tests",
                    "-p",
                    "test_upstream_contribution.py",
                ),
            )
            receipt["checks"].append(
                {"name": destination_check[0], **_run(destination_check[1], destination, output / "destination_contract.log", timeout=300)}
            )

        required = set(manifest["required_checks"])
        observed = {check["name"] for check in receipt["checks"] if check["status"] == "success"}
        receipt["status"] = "success" if required <= observed else "failed"
        receipt["missing_checks"] = sorted(required - observed)
    except (DogfoodError, OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        receipt["error_type"] = type(exc).__name__
        receipt["error"] = str(exc)

    receipt["manifest_sha256"] = hashlib.sha256(
        json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--destination-root", required=True)
    parser.add_argument("--local-revision", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(argv)
    try:
        receipt = dogfood(args.manifest, args.destination_root, args.local_revision, args.output_dir)
    except (DogfoodError, OSError, json.JSONDecodeError) as exc:
        print(f"dogfood rejected: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(receipt, sort_keys=True))
    return 0 if receipt["status"] == "success" else 1


if __name__ == "__main__":
    raise SystemExit(main())
