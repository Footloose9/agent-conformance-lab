"""Plan a permission-bounded contribution from a controlled fork to an upstream.

This module is deliberately write-free.  It turns a revision-bound candidate into
an auditable draft-PR plan only when the source/upstream pair is explicitly
allowlisted and all provenance, dependency, review, security, and dogfood gates
are present.  A separate publisher may consume the resulting plan.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any


SCHEMA = "public-integrity.upstream-contribution-candidate.v1"
PLAN_SCHEMA = "public-integrity.upstream-contribution-plan.v1"
REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
SHA = re.compile(r"^[0-9a-f]{40}$")
DIGEST = re.compile(r"^[0-9a-f]{64}$")
BRANCH = re.compile(r"^federation/upstream/[a-z0-9][a-z0-9._/-]*$")


class CandidateError(ValueError):
    """Raised when a candidate cannot be admitted to the outbound lane."""


def repository(value: Any) -> str:
    if not isinstance(value, str) or not REPOSITORY.fullmatch(value):
        raise CandidateError("invalid repository identity")
    return value.lower()


def full_sha(value: Any, field: str) -> str:
    if not isinstance(value, str) or not SHA.fullmatch(value.lower()):
        raise CandidateError(f"{field} must be a full lowercase commit SHA")
    return value.lower()


def require(value: dict[str, Any], field: str) -> Any:
    if field not in value:
        raise CandidateError(f"missing {field}")
    return value[field]


def canonical_dependencies(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise CandidateError("dependencies must be a list, including when empty")
    result = []
    for dependency in value:
        if not isinstance(dependency, dict):
            raise CandidateError("each dependency must be an object")
        kind = dependency.get("kind")
        name = dependency.get("name")
        source = dependency.get("source")
        revision = dependency.get("revision")
        if not all(isinstance(item, str) and item.strip() for item in (kind, name, source, revision)):
            raise CandidateError("each dependency requires kind, name, source, and revision")
        normalized = dict(dependency)
        normalized.update({"kind": kind.strip(), "name": name.strip(), "source": source.strip(), "revision": revision.strip()})
        if kind in {"repository", "workflow", "git-submodule"}:
            normalized["source"] = repository(source)
            normalized["revision"] = full_sha(revision, "dependency revision")
        result.append(normalized)
    return sorted(result, key=lambda item: (item["kind"], item["name"], item["source"], item["revision"]))


def candidate_identity(candidate: dict[str, Any], dependencies: list[dict[str, Any]] | None = None) -> str:
    deps = dependencies if dependencies is not None else canonical_dependencies(candidate.get("dependencies"))
    material = {
        "source_repository": repository(candidate["source_repository"]),
        "upstream_repository": repository(candidate["upstream_repository"]),
        "source_branch": candidate["source_branch"],
        "upstream_base_branch": candidate["upstream_base_branch"],
        "source_revision": full_sha(candidate["source_revision"], "source_revision"),
        "upstream_base_revision": full_sha(candidate["upstream_base_revision"], "upstream_base_revision"),
        "patch_sha256": candidate["patch"]["sha256"].lower(),
        "dependencies": deps,
    }
    encoded = json.dumps(material, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def _allowlisted_target(allowlist: dict[str, Any], source: str, upstream: str) -> dict[str, Any]:
    if allowlist.get("schema_version") != "public-integrity.upstream-contribution-allowlist.v1":
        raise CandidateError("unsupported allowlist schema")
    policy = allowlist.get("policy")
    if not isinstance(policy, dict) or policy.get("mode") != "draft-only" or policy.get("auto_merge") is not False:
        raise CandidateError("outbound policy must be draft-only with auto-merge disabled")
    for target in allowlist.get("targets", []):
        if not isinstance(target, dict):
            continue
        if repository(target.get("source_repository")) == source and repository(target.get("upstream_repository")) == upstream:
            return target
    raise CandidateError("source/upstream pair is not allowlisted")


def plan_candidate(candidate: dict[str, Any], allowlist: dict[str, Any]) -> dict[str, Any]:
    if candidate.get("schema") != SCHEMA:
        raise CandidateError("unsupported candidate schema")
    source = repository(require(candidate, "source_repository"))
    upstream = repository(require(candidate, "upstream_repository"))
    target = _allowlisted_target(allowlist, source, upstream)

    source_branch = require(candidate, "source_branch")
    base_branch = require(candidate, "upstream_base_branch")
    if not isinstance(source_branch, str) or not BRANCH.fullmatch(source_branch):
        raise CandidateError("source_branch must be a federation/upstream/* branch")
    if source_branch != target.get("source_branch"):
        raise CandidateError("source branch is not allowlisted")
    if base_branch != target.get("upstream_base_branch"):
        raise CandidateError("upstream base branch is not allowlisted")

    source_revision = full_sha(require(candidate, "source_revision"), "source_revision")
    base_revision = full_sha(require(candidate, "upstream_base_revision"), "upstream_base_revision")
    patch = require(candidate, "patch")
    if not isinstance(patch, dict) or not DIGEST.fullmatch(str(patch.get("sha256", "")).lower()):
        raise CandidateError("patch.sha256 must be a full SHA-256 digest")
    if not isinstance(patch.get("files"), list) or not patch["files"]:
        raise CandidateError("patch.files must identify at least one changed file")

    dependencies = canonical_dependencies(require(candidate, "dependencies"))
    rights = require(candidate, "rights")
    security = require(candidate, "security")
    review = require(candidate, "review")
    if not isinstance(rights, dict) or rights.get("status") != "verified":
        raise CandidateError("rights verification is required")
    if not isinstance(security, dict) or security.get("status") != "reviewed":
        raise CandidateError("security review is required")
    if not isinstance(review, dict) or review.get("status") != "passed" or review.get("independent") is not True:
        raise CandidateError("independent review is required")

    receipts = require(candidate, "dogfood_receipts")
    if not isinstance(receipts, list) or not receipts:
        raise CandidateError("at least one dogfood receipt is required")
    required_checks = {"source_native_ci", "upstream_compatible_tests"}
    matching_receipts = []
    for receipt in receipts:
        if not isinstance(receipt, dict):
            raise CandidateError("dogfood receipts must be objects")
        if repository(receipt.get("repository")) != source or full_sha(receipt.get("revision"), "dogfood revision") != source_revision:
            continue
        if receipt.get("status") == "success" and required_checks.issubset(set(receipt.get("checks", []))):
            matching_receipts.append(receipt)
    if not matching_receipts:
        raise CandidateError("no successful source-revision receipt covers native CI and upstream-compatible tests")

    if candidate.get("draft") is not True or candidate.get("auto_merge") is True:
        raise CandidateError("outbound candidates must be draft-only and must not enable auto-merge")

    identity = candidate_identity(candidate, dependencies)
    return {
        "schema": PLAN_SCHEMA,
        "candidate_id": identity,
        "state": "qualified_for_draft_pr",
        "policy": {"mode": "draft-only", "auto_merge": False, "requires_maintainer_review": True},
        "source": {"repository": source, "branch": source_branch, "revision": source_revision},
        "target": {"repository": upstream, "branch": base_branch, "revision": base_revision},
        "patch": {"sha256": patch["sha256"].lower(), "files": sorted(patch["files"])},
        "dependencies": dependencies,
        "title": require(candidate, "title"),
        "summary": require(candidate, "summary"),
        "gates": {
            "allowlisted_pair": True,
            "exact_revisions": True,
            "rights_verified": True,
            "security_reviewed": True,
            "independent_review": True,
            "dogfood_verified": True,
            "dependencies_declared": True,
        },
        "publish": {
            "draft": True,
            "head_repository": source,
            "head_branch": source_branch,
            "base_repository": upstream,
            "base_branch": base_branch,
            "auto_merge": False,
        },
    }


def load_candidates(path: str | Path) -> list[tuple[str, dict[str, Any]]]:
    root = Path(path)
    if not root.exists():
        return []
    paths = [root] if root.is_file() else sorted(root.glob("*.json"))
    result = []
    for item in paths:
        with item.open(encoding="utf-8") as handle:
            value = json.load(handle)
        if not isinstance(value, dict):
            raise CandidateError(f"{item}: candidate must be an object")
        result.append((str(item), value))
    return result


def build_report(candidate_path: str | Path, allowlist_path: str | Path) -> dict[str, Any]:
    with Path(allowlist_path).open(encoding="utf-8") as handle:
        allowlist = json.load(handle)
    plans = []
    for path, candidate in load_candidates(candidate_path):
        plan = plan_candidate(candidate, allowlist)
        plan["candidate_path"] = path
        plans.append(plan)
    plans.sort(key=lambda item: item["candidate_id"])
    return {"schema": "public-integrity.upstream-contribution-report.v1", "plans": plans, "candidate_count": len(plans)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--allowlist", required=True)
    parser.add_argument("--candidate-path", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    try:
        report = build_report(args.candidate_path, args.allowlist)
    except (CandidateError, OSError, json.JSONDecodeError) as exc:
        print(f"upstream contribution rejected: {exc}", file=sys.stderr)
        return 1
    Path(args.output).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
