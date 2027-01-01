#!/usr/bin/env python3
"""Validate federation declarations and build an exact-head dogfood plan.

This module is contract-only. It inventories exact producer/consumer identities
and refuses malformed capability declarations. It does not execute declared
commands or promote changes.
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
DISPATCH_ROUTES = {"control_plane", "native", "advisory"}
OUTPUT_POLICY_SCHEMA = "public-integrity.output-policy.v1"
OUTPUT_POLICY_TYPES = {"string", "integer", "number", "boolean", "object", "array", "null"}


def fail(message: str) -> None:
    raise ValueError(message)


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        fail(f"missing JSON file: {path}")
    except json.JSONDecodeError as exc:
        fail(f"invalid JSON in {path}: {exc}")


def validate_manifest(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    if manifest.get("schema_version") != SCHEMA:
        fail("unexpected federation manifest schema")
    if manifest.get("repository_visibility") != "public":
        fail("federation repository visibility must be public")
    owner = manifest.get("owner")
    if owner != "Footloose9":
        fail("manifest owner is required")
    rows = manifest.get("active_repositories")
    if not isinstance(rows, list) or not rows:
        fail("active_repositories must be a non-empty list")

    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            fail("repository records must be objects")
        repo = row.get("repository")
        if not isinstance(repo, str) or not re.fullmatch(re.escape(owner) + r"/[A-Za-z0-9_.-]+", repo):
            fail(f"repository is outside the declared owner: {repo!r}")
        if repo.casefold() in {value.casefold() for value in seen}:
            fail(f"duplicate repository: {repo}")
        seen.add(repo)
        if row.get("capability_manifest") != "federation-capabilities.json":
            fail(f"{repo}: unexpected capability manifest path")
        if row.get("profile") != "conformance-profile.json":
            fail(f"{repo}: unexpected profile path")
        if not SHA40.fullmatch(str(row.get("reviewed_head", ""))):
            fail(f"{repo}: reviewed_head must be a 40-hex SHA")
        route = row.get("dispatch_route")
        if route not in DISPATCH_ROUTES:
            fail(f"{repo}: dispatch_route is unsupported")
        checks = row.get("shared_engine_checks")
        if not isinstance(checks, list) or any(
            not isinstance(check, str) or not check for check in checks
        ):
            fail(f"{repo}: shared_engine_checks must be a list of non-empty strings")
        if len(checks) != len(set(checks)):
            fail(f"{repo}: shared_engine_checks must not contain duplicates")
        for field in ("collect_destination_receipts", "collect_state_events"):
            if not isinstance(row.get(field), bool):
                fail(f"{repo}: {field} must be boolean")

    control_plane = manifest.get("control_plane")
    if not isinstance(control_plane, dict):
        fail("control_plane must be an object")
    control_repository = control_plane.get("repository")
    if not isinstance(control_repository, str) or control_repository not in seen:
        fail("control_plane.repository must be an active repository")
    if not control_repository.startswith(owner + "/"):
        fail("control_plane.repository must remain inside the declared owner")
    control_rows = [row for row in rows if row["dispatch_route"] == "control_plane"]
    if control_rows != [row for row in rows if row["repository"] == control_repository]:
        fail("exactly the control-plane repository must use dispatch_route control_plane")
    if any(
        row["dispatch_route"] == "control_plane"
        and (
            row["shared_engine_checks"]
            or row["collect_destination_receipts"]
            or row["collect_state_events"]
        )
        for row in rows
    ):
        fail("control-plane routing must not declare destination work")
    if sum(row["dispatch_route"] == "advisory" for row in rows) != 1:
        fail("exactly one advisory repository must be declared")
    if any(
        row["shared_engine_checks"] and row["dispatch_route"] != "native"
        for row in rows
    ):
        fail("shared-engine checks must be declared only for native promotion routes")
    if any(
        row["collect_state_events"] and not row["collect_destination_receipts"]
        for row in rows
    ):
        fail("state-event collection requires destination-receipt collection")
    validate_output_policy(manifest)

    policy = manifest.get("dogfood_policy")
    if not isinstance(policy, dict) or policy.get("matrix") != "directed":
        fail("dogfood_policy must declare a directed matrix")
    if policy.get("initial_mode") != "contract-only":
        fail("initial dogfood mode must remain contract-only")
    if policy.get("promotion") != "never implicit; requires exact-head validation and explicit promotion authority":
        fail("dogfood promotion policy is too permissive")
    validate_evidence_publication_contract(manifest)
    validate_execution_adapters(manifest, {row["repository"] for row in rows})
    validate_orchestrated_capabilities(manifest, {row["repository"] for row in rows})
    return rows


def validate_output_policy(manifest: dict[str, Any]) -> dict[str, Any]:
    policy = manifest.get("output_policy")
    if not isinstance(policy, dict) or policy.get("schema_version") != OUTPUT_POLICY_SCHEMA:
        fail("output_policy must declare the deterministic output-policy schema")
    if policy.get("decision") != "reject-and-quarantine":
        fail("output_policy must reject and quarantine violations")
    if policy.get("normalization") != "UTF-8-NFC-LF":
        fail("output_policy normalization must be UTF-8-NFC-LF")
    if policy.get("reject_control_characters") is not True:
        fail("output_policy must reject control characters")
    limits = policy.get("limits")
    if not isinstance(limits, dict):
        fail("output_policy limits must be an object")
    for field in ("max_depth", "max_string_bytes", "max_array_items", "max_object_keys"):
        value = limits.get(field)
        if type(value) is not int or value <= 0:
            fail(f"output_policy {field} must be a positive integer")
    profiles = policy.get("profiles")
    if not isinstance(profiles, dict) or not profiles:
        fail("output_policy profiles must be a non-empty object")
    for name, profile in profiles.items():
        if not isinstance(name, str) or not name or not isinstance(profile, dict):
            fail("output_policy profiles must map names to objects")
        if not isinstance(profile.get("schema"), str) or not profile["schema"]:
            fail(f"output policy profile {name}: schema is required")
        for field in ("max_bytes", "max_lines"):
            value = profile.get(field)
            if type(value) is not int or value <= 0:
                fail(f"output policy profile {name}: {field} must be a positive integer")
        required = profile.get("required_fields")
        allowed = profile.get("allowed_fields")
        if not isinstance(required, list) or not isinstance(allowed, list):
            fail(f"output policy profile {name}: field declarations are required")
        if any(not isinstance(field, str) or not field for field in required + allowed):
            fail(f"output policy profile {name}: fields must be non-empty strings")
        if len(allowed) != len(set(allowed)) or len(required) != len(set(required)):
            fail(f"output policy profile {name}: fields must be unique")
        if not set(required).issubset(allowed):
            fail(f"output policy profile {name}: required fields must be allowed")
        field_types = profile.get("field_types")
        if not isinstance(field_types, dict):
            fail(f"output policy profile {name}: field_types are required")
        for field, expected in field_types.items():
            expected_names = expected if isinstance(expected, list) else [expected]
            if field not in allowed or not expected_names or any(
                not isinstance(item, str) or item not in OUTPUT_POLICY_TYPES
                for item in expected_names
            ):
                fail(f"output policy profile {name}: invalid type declaration for {field}")
        untrusted = profile.get("untrusted_fields")
        if not isinstance(untrusted, list) or any(
            not isinstance(field, str) or not field for field in untrusted
        ):
            fail(f"output policy profile {name}: untrusted_fields must be non-empty strings")
        if len(untrusted) != len(set(untrusted)):
            fail(f"output policy profile {name}: untrusted_fields must be unique")
    return policy


def validate_evidence_publication_contract(manifest: dict[str, Any]) -> dict[str, Any]:
    control_plane = manifest.get("control_plane")
    if not isinstance(control_plane, dict):
        fail("control_plane must be an object")
    contract = control_plane.get("evidence_publication")
    if not isinstance(contract, dict):
        fail("control_plane.evidence_publication must be an object")
    expected = {
        "source_branch": "evidence/federated-census",
        "publication_root": "portfolio-ledger/federated-structural-evidence-reconciliation",
        "report_schema": "public-integrity.federated-structural-artifact-reconciliation.v1",
        "publication_schema": "public-integrity.federated-structural-evidence-publication.v1",
        "retention": "content-addressed-exact-bytes",
        "identical_replay": "reused",
        "promotion": "not-promoted",
    }
    for key, value in expected.items():
        if contract.get(key) != value:
            fail(f"evidence publication contract field {key!r} is not exact")
    return contract


def validate_execution_adapters(manifest: dict[str, Any], repositories: set[str]) -> list[dict[str, Any]]:
    adapters = manifest.get("execution_adapters")
    if not isinstance(adapters, list) or not adapters:
        fail("execution_adapters must be a non-empty list")
    seen: set[str] = set()
    allowed_kinds = {
        "cross-repository-profile-validator",
        "cross-repository-read-only-archaeology",
        "cross-repository-evidence-projection",
        "cross-repository-native-check",
        "cross-repository-package-check",
        "cross-repository-isolated-install-check",
    }
    allowed_scopes = {"all_active_repositories", "producer_only"}
    allowed_effects = {"local-output-only", "read-only", "none", "isolated-install-only"}
    for adapter in adapters:
        if not isinstance(adapter, dict):
            fail("execution adapter records must be objects")
        identifier = adapter.get("id")
        if not isinstance(identifier, str) or not identifier or identifier in seen:
            fail("execution adapters must have unique non-empty ids")
        seen.add(identifier)
        producer = adapter.get("producer")
        if producer not in repositories:
            fail(f"{identifier}: producer is outside the active repository set")
        if not isinstance(adapter.get("capability"), str) or not adapter["capability"]:
            fail(f"{identifier}: capability is required")
        if adapter.get("kind") not in allowed_kinds:
            fail(f"{identifier}: unsupported adapter kind")
        if adapter.get("consumer_scope") not in allowed_scopes:
            fail(f"{identifier}: unsupported consumer scope")
        if adapter.get("side_effects") not in allowed_effects:
            fail(f"{identifier}: unsupported side-effect class")
        network = adapter.get("network")
        if network not in {"disabled", "package-registry-only"}:
            fail(f"{identifier}: unsupported network scope")
        if network == "package-registry-only" and adapter.get("kind") not in {
            "cross-repository-package-check",
            "cross-repository-isolated-install-check",
        }:
            fail(f"{identifier}: package-registry-only is restricted to package checks and isolated installs")
        if adapter.get("status") != "enabled":
            fail(f"{identifier}: adapter is not enabled")
        if adapter.get("kind") in {
            "cross-repository-native-check",
            "cross-repository-package-check",
            "cross-repository-isolated-install-check",
        }:
            if adapter.get("consumer_scope") != "producer_only":
                fail(f"{identifier}: producer-local checks must be producer_only")
            if not isinstance(adapter.get("runtime"), str) or not adapter["runtime"]:
                fail(f"{identifier}: producer-local checks require a runtime declaration")
        elif adapter.get("kind") == "cross-repository-evidence-projection":
            contract = manifest["control_plane"]["evidence_publication"]
            for field in (
                "source_branch",
                "publication_root",
                "report_schema",
                "publication_schema",
                "retention",
                "identical_replay",
            ):
                if adapter.get(field) != contract.get(field):
                    fail(f"{identifier}: {field} does not match evidence publication contract")
        elif adapter.get("source_branch") is not None:
            fail(f"{identifier}: source_branch is only valid for evidence projection")
        if adapter.get("kind") not in {
            "cross-repository-native-check",
            "cross-repository-package-check",
            "cross-repository-isolated-install-check",
        } and adapter.get("consumer_scope") != "all_active_repositories":
            fail(f"{identifier}: cross-repository adapters must target all_active_repositories")
    return adapters



def validate_orchestrated_capabilities(manifest: dict[str, Any], repositories: set[str]) -> list[dict[str, Any]]:
    policy = manifest.get("execution_policy")
    if not isinstance(policy, dict):
        fail("execution_policy must be an object")
    rows = policy.get("orchestrated_capabilities")
    if not isinstance(rows, list) or not rows:
        fail("orchestrated_capabilities must be a non-empty list")
    seen: set[tuple[str, str]] = set()
    for row in rows:
        if not isinstance(row, dict):
            fail("orchestrated capability records must be objects")
        repository = row.get("repository")
        capability = row.get("capability")
        identity = (repository, capability)
        if not isinstance(repository, str) or repository not in repositories:
            fail(f"orchestrated capability repository is outside the active set: {repository!r}")
        if not isinstance(capability, str) or not capability:
            fail("orchestrated capability name is required")
        if identity in seen:
            fail(f"duplicate orchestrated capability: {repository}/{capability}")
        seen.add(identity)
        if not isinstance(row.get("workflow"), str) or not row["workflow"]:
            fail(f"{repository}/{capability}: workflow is required")
        if row.get("receipt_schema") != "public-integrity.orchestration-receipt.v1":
            fail(f"{repository}/{capability}: unexpected orchestration receipt schema")
        if row.get("status") != "enabled":
            fail(f"{repository}/{capability}: orchestration capability is not enabled")
    return rows

def validate_resolved_heads(data: Any, rows: list[dict[str, Any]]) -> dict[str, str]:
    if isinstance(data, list):
        values = data
    elif isinstance(data, dict) and isinstance(data.get("heads"), list):
        values = data["heads"]
    else:
        values = data if isinstance(data, list) else []
    heads: dict[str, str] = {}
    for row in values:
        if not isinstance(row, dict) or not isinstance(row.get("repository"), str):
            fail("resolved heads must contain repository records")
        repo, head = row["repository"], row.get("head")
        if repo in heads or not SHA40.fullmatch(str(head)):
            fail(f"{repo}: resolved head must be a unique 40-hex SHA")
        heads[repo] = head
    expected = {row["repository"] for row in rows}
    if set(heads) != expected:
        fail("resolved heads do not exactly cover the active repository set")
    return heads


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


def build_plan(
    manifest: dict[str, Any],
    capability_rows: dict[str, list[dict[str, Any]]],
    resolved_heads: dict[str, str] | None = None,
    capability_digests: dict[str, str] | None = None,
) -> dict[str, Any]:
    repos = [row["repository"] for row in manifest["active_repositories"]]
    resolved_heads = resolved_heads or {}
    capability_digests = capability_digests or {}
    pairs = []
    for producer in repos:
        for consumer in repos:
            producer_caps = sorted(capability_rows.get(producer, []), key=lambda row: row["id"])
            producer_head = resolved_heads.get(producer, "unresolved")
            consumer_head = resolved_heads.get(consumer, "unresolved")
            producer_digest = capability_digests.get(producer, "unresolved")
            consumer_digest = capability_digests.get(consumer, "unresolved")
            identity = hashlib.sha256(
                ("public-integrity.dogfood-pair.v2\n" + producer + "\n" + producer_head + "\n" +
                 consumer + "\n" + consumer_head + "\n" + producer_digest + "\n" +
                 consumer_digest + "\n" + ",".join(row["id"] for row in producer_caps) + "\n").encode()
            ).hexdigest()
            pairs.append({
                "identity": identity,
                "producer": producer,
                "producer_head": producer_head,
                "consumer": consumer,
                "consumer_head": consumer_head,
                "producer_capability_manifest_sha256": producer_digest,
                "consumer_capability_manifest_sha256": consumer_digest,
                "producer_capabilities": [row["id"] for row in producer_caps],
                "mode": "contract-only",
                "status": "ready" if producer in capability_rows and consumer in resolved_heads else "missing-contract-input",
                "execution_authority": "Public Integrity dispatch after contract qualification"
            })
    return {
        "schema": "public-integrity.federation-dogfood-plan.v2",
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
    parser.add_argument("--resolved-heads", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    manifest = load_json(args.manifest)
    rows = validate_manifest(manifest)
    heads = validate_resolved_heads(load_json(args.resolved_heads), rows) if args.resolved_heads else {}
    capability_rows: dict[str, list[dict[str, Any]]] = {}
    capability_digests: dict[str, str] = {}
    if args.capability_dir:
        for row in rows:
            repo = row["repository"]
            slug = repo.split("/", 1)[1]
            path = args.capability_dir / slug / row["capability_manifest"]
            capability_rows[repo] = validate_capabilities(load_json(path), repo)
            capability_digests[repo] = hashlib.sha256(path.read_bytes()).hexdigest()

    plan = build_plan(manifest, capability_rows, heads, capability_digests)
    rendered = json.dumps(plan, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
