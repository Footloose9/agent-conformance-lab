#!/usr/bin/env python3
"""Verify the pinned Scientia R002 family ledgers and immutable R001 parents."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import urllib.request
from pathlib import Path
from typing import Any, Callable

SHA_RE = re.compile(r"^[0-9a-f]{40}$")
SCIENTIA = "Footloose9/scientia-universalis"
FAMILY_EXPECTATIONS = {
    "docs/data/diffusion_family_r002.json": {
        "family_id": "scientia.diffusion-foundation.r002",
        "counts": [156, 324],
        "parent_paths": [
            "docs/data/graph_diffusion_falsifiers.json",
            "docs/data/spectral_diffusion_energy_falsifiers.json",
            "docs/data/conserved_mass_entropy_falsifiers.json",
        ],
        "parent_ids": {
            "docs/data/graph_diffusion_falsifiers.json": "graph-diffusion-consensus",
            "docs/data/spectral_diffusion_energy_falsifiers.json": "spectral-diffusion-energy",
            "docs/data/conserved_mass_entropy_falsifiers.json": "conserved-mass-entropy",
        },
    },
    "docs/data/coordinate_hamiltonian_family_r002.json": {
        "family_id": "scientia.coordinate-hamiltonian.r002",
        "counts": [1728],
        "parent_paths": ["docs/data/coordinate_hamiltonian_falsifiers.json"],
        "parent_ids": {
            "docs/data/coordinate_hamiltonian_falsifiers.json": "coordinate-hamiltonian",
        },
    },
    "docs/data/transport_optimization_certificates_family_r002.json": {
        "family_id": "scientia.transport-optimization-certificates.r002",
        "counts": [243],
        "parent_paths": ["docs/data/transport_optimization_certificates_falsifiers.json"],
        "parent_ids": {
            "docs/data/transport_optimization_certificates_falsifiers.json":
                "transport-optimization-certificates",
        },
    },
    "docs/data/bilinear_coordinate_invariance_family_r002.json": {
        "family_id": "scientia.bilinear-coordinate-invariance.r002",
        "counts": [11664],
        "parent_paths": ["docs/data/bilinear_coordinate_invariance_falsifiers.json"],
        "parent_ids": {
            "docs/data/bilinear_coordinate_invariance_falsifiers.json":
                "bilinear-coordinate-invariance",
        },
    },
    "docs/data/graph_relabeling_family_r002.json": {
        "family_id": "scientia.graph-relabeling.r002",
        "counts": [8424],
        "parent_paths": ["docs/data/graph_relabeling_falsifiers.json"],
        "parent_ids": {
            "docs/data/graph_relabeling_falsifiers.json": "graph-relabeling",
        },
    },
    "docs/data/hamiltonian_midpoint_family_r002.json": {
        "family_id": "scientia.hamiltonian-midpoint.r002",
        "counts": [100],
        "parent_paths": ["docs/data/hamiltonian_midpoint_falsifiers.json"],
        "parent_ids": {
            "docs/data/hamiltonian_midpoint_falsifiers.json": "hamiltonian-midpoint",
        },
    },
    "docs/data/dirichlet_minimum_family_r002.json": {
        "family_id": "scientia.dirichlet-minimum.r002",
        "counts": [400],
        "parent_paths": ["docs/data/dirichlet_minimum_falsifiers.json"],
        "parent_ids": {
            "docs/data/dirichlet_minimum_falsifiers.json": "dirichlet-minimum",
        },
    },
    "docs/data/entropy_mixing_family_r002.json": {
        "family_id": "scientia.entropy-mixing.r002",
        "counts": [209, 552],
        "parent_paths": ["docs/data/entropy_mixing_falsifiers.json"],
        "parent_ids": {
            "docs/data/entropy_mixing_falsifiers.json": "entropy-mixing",
        },
    },
    "docs/data/fourier_periodic_family_r002.json": {
        "family_id": "scientia.fourier-periodic.r002",
        "counts": [625, 256],
        "parent_paths": ["docs/data/fourier_periodic_falsifiers.json"],
        "parent_ids": {
            "docs/data/fourier_periodic_falsifiers.json": "fourier-periodic-systems",
        },
    },
    "docs/data/graph_profile_inference_family_r002.json": {
        "family_id": "scientia.graph-profile-inference.r002",
        "counts": [64, 27],
        "source_connection": "graph-profile-inference",
        "parent_paths": ["docs/data/graph_falsifiers.json"],
        "parent_ids": {
            "docs/data/graph_falsifiers.json": "scientia-graph-falsifiers-r001",
        },
        "parent_modes": {
            "docs/data/graph_falsifiers.json": "graph_falsification_r001",
        },
    },
    "docs/data/joint_information_family_r002.json": {
        "family_id": "scientia.joint-information.r002",
        "counts": [12],
        "parent_paths": ["docs/data/joint_information_falsifiers.json"],
        "parent_ids": {
            "docs/data/joint_information_falsifiers.json": "joint-information",
        },
    },
    "docs/data/linear_resistive_family_r002.json": {
        "family_id": "scientia.linear-resistive-network.r002",
        "counts": [1225, 4900],
        "parent_paths": ["docs/data/linear_resistive_falsifiers.json"],
        "parent_ids": {
            "docs/data/linear_resistive_falsifiers.json": "linear-resistive-network",
        },
    },
    "docs/data/lp_duality_family_r002.json": {
        "family_id": "scientia.lp-duality.r002",
        "counts": [81, 18],
        "parent_paths": ["docs/data/lp_duality_falsifiers.json"],
        "parent_ids": {
            "docs/data/lp_duality_falsifiers.json": "lp-duality",
        },
    },
}


def resolve_live_head(repository: str, branch: str) -> str:
    result = subprocess.run(
        ["git", "ls-remote", f"https://github.com/{repository}.git", f"refs/heads/{branch}"],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    lines = result.stdout.strip().splitlines()
    if len(lines) != 1:
        raise RuntimeError(f"expected one live ref for {repository}:{branch}")
    sha, ref = lines[0].split("\t", 1)
    if ref != f"refs/heads/{branch}" or not SHA_RE.fullmatch(sha):
        raise RuntimeError(f"malformed live ref for {repository}:{branch}")
    return sha


def fetch_json(repository: str, ref: str, path: str) -> Any:
    url = f"https://raw.githubusercontent.com/{repository}/{ref}/{path}"
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.load(response)


def _graph_parent_error(path: str, ledger: Any, expected_id: str) -> str | None:
    if not isinstance(ledger, dict) or ledger.get("ledger_id") != expected_id:
        return f"{path}: graph ledger identity mismatch"
    cases = ledger.get("cases")
    if not isinstance(cases, list) or len(cases) != 4:
        return f"{path}: expected exactly four graph R001 cases"
    if any(
        not isinstance(case, dict)
        or case.get("evidence_class") != "finite_computation"
        or case.get("review_status") != "reproduced_by_exact_test"
        for case in cases
    ):
        return f"{path}: graph R001 cases are not exact reproduced fixtures"
    return None


def _parent_error(
    path: str,
    ledger: Any,
    expected_id: str,
    mode: str | None = None,
) -> str | None:
    if mode == "graph_falsification_r001":
        return _graph_parent_error(path, ledger, expected_id)
    if not isinstance(ledger, dict) or ledger.get("connection_id") != expected_id:
        return f"{path}: connection binding mismatch"
    cases = ledger.get("cases")
    if not isinstance(cases, list) or len(cases) != 5:
        return f"{path}: expected exactly five R001 cases"
    accepted = [
        case for case in cases
        if case.get("classification") == "in_scope"
        and case.get("expected", {}).get("promotion") == "accepted"
    ]
    refused = [
        case for case in cases
        if case.get("classification") == "outside_premises"
        and case.get("expected", {}).get("promotion") == "refused"
    ]
    if len(accepted) != 1 or len(refused) != 4:
        return f"{path}: expected one accepted and four refused cases"
    return None


def _validate_family(
    family_path: str,
    family: Any,
    expected: dict[str, Any],
    fetcher: Callable[[str, str, str], Any],
    ref: str,
) -> list[str]:
    errors: list[str] = []
    if not isinstance(family, dict):
        return [f"{family_path}: family must be an object"]
    if family.get("family_id") != expected["family_id"]:
        errors.append(f"{family_path}: family identity mismatch")
    if family.get("ledger_type") != "parameterized_family_falsification":
        errors.append(f"{family_path}: ledger type mismatch")

    accepted = family.get("accepted_families")
    if accepted is None:
        parameterization = family.get("parameterization")
        if isinstance(parameterization, dict):
            accepted = parameterization.get("accepted_families")
    if accepted is None:
        accepted = [family.get("accepted_family")]
    counts = [
        row.get("fixture_count")
        for row in accepted
        if isinstance(row, dict)
    ]
    if counts != expected["counts"]:
        errors.append(f"{family_path}: fixture counts mismatch: {counts!r}")

    controls = family.get("boundary_controls", [])
    if (
        len(controls) != 4
        or any(
            not isinstance(row, dict)
            or row.get("expected_classification") != "outside_premises"
            or row.get("expected_promotion") != "refused"
            for row in controls
        )
    ):
        errors.append(
            f"{family_path}: boundary controls are not four refused "
            "outside-premise controls"
        )

    declared = family.get("parent_ledgers")
    if declared is None and "parent_ledger" in family:
        declared = [family["parent_ledger"]]
    if declared != expected["parent_paths"]:
        errors.append(f"{family_path}: parent ledger inventory mismatch")

    for path, expected_id in expected["parent_ids"].items():
        try:
            ledger = fetcher(SCIENTIA, ref, path)
        except Exception as exc:
            errors.append(f"{path}: fetch failed: {exc}")
            continue
        mode = expected.get("parent_modes", {}).get(path)
        error = _parent_error(path, ledger, expected_id, mode)
        if error:
            errors.append(error)
    return errors


def validate(
    manifest: Any,
    resolver: Callable[[str, str], str] = resolve_live_head,
    fetcher: Callable[[str, str, str], Any] = fetch_json,
) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    result = {
        "repository": SCIENTIA,
        "branch": "main",
        "expected_head_sha": None,
        "live_head_sha": None,
        "family_id": "scientia.diffusion-foundation.r002",
        "family_ids": [],
        "family_count": len(FAMILY_EXPECTATIONS),
        "parent_ledger_count": 0,
    }
    if not isinstance(manifest, dict):
        return ["manifest must be an object"], result
    item = next(
        (
            row for row in manifest.get("repositories", [])
            if isinstance(row, dict)
            and row.get("repository") == SCIENTIA
            and row.get("branch") == "main"
        ),
        None,
    )
    # Historical scientific qualification is not a mutable branch-head pin.
    # Keep the existing reviewed revision and separately observe current main.
    historical = manifest.get("observation_mode") == "manifest_scoped_live_observation"
    if historical:
        retained = manifest.get("retained_reviewed_heads", {})
        if not isinstance(retained, dict):
            return ["retained_reviewed_heads must be an object"], result
        expected_sha = retained.get(SCIENTIA)
    elif item is not None and item.get("verification_mode") == "pinned_snapshot":
        expected_sha = item.get("expected_head_sha")
    else:
        return ["Scientia reviewed pin is missing"], result
    result["expected_head_sha"] = expected_sha
    if not isinstance(expected_sha, str) or not SHA_RE.fullmatch(expected_sha):
        return errors + ["Scientia expected_head_sha is malformed"], result
    try:
        live = resolver(SCIENTIA, "main")
        result["live_head_sha"] = live
        if not isinstance(live, str) or not SHA_RE.fullmatch(live):
            return errors + ["Scientia live head is malformed"], result
    except Exception as exc:
        return errors + [f"Scientia live lookup failed: {exc}"], result
    if not historical and live != expected_sha:
        return [
            *errors,
            f"Scientia main expected {expected_sha}, live head is {live}",
        ], result

    # If main advanced, qualify continued equivalence of every reviewed
    # scientific artifact. Never silently promote a changed ledger.
    cache = {}
    def verified_fetch(repository, ref, path):
        key = (repository, ref, path)
        if key not in cache:
            value = fetcher(repository, ref, path)
            if historical and live != expected_sha:
                current = fetcher(repository, live, path)
                canonical = lambda obj: json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)
                if canonical(value) != canonical(current):
                    raise ValueError("current scientific artifact differs from reviewed pin")
            cache[key] = value
        return cache[key]

    for family_path, family_expectation in FAMILY_EXPECTATIONS.items():
        try:
            family = verified_fetch(SCIENTIA, expected_sha, family_path)
        except Exception as exc:
            errors.append(f"{family_path}: fetch failed: {exc}")
            continue
        errors.extend(
            _validate_family(
                family_path, family, family_expectation, verified_fetch, expected_sha
            )
        )
        result["family_ids"].append(
            family.get("family_id") if isinstance(family, dict) else None
        )

    result["parent_ledger_count"] = sum(
        len(expectation["parent_paths"])
        for expectation in FAMILY_EXPECTATIONS.values()
    )
    return errors, result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--manifest",
        default="portfolio-ledger/portfolio-live-branch-heads-20261227.json",
    )
    args = parser.parse_args()
    try:
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        print(json.dumps({"valid": False, "errors": [str(exc)]}, indent=2, sort_keys=True))
        return 1
    errors, observation = validate(manifest)
    print(
        json.dumps(
            {
                "verifier_id": "scientia-r002-family-consumer",
                "verifier_revision": "2.1",
                "valid": not errors,
                "observation": observation,
                "errors": errors,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
