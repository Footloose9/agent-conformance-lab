#!/usr/bin/env python3
"""Run explicitly enabled, non-networked cross-repository federation adapters.

This runner is intentionally adapter-only. A declared capability is not
executed unless a matching adapter is explicitly present in the central
manifest. Each invocation is bound to the exact resolved repository heads and
writes a receipt even when one or more adapter executions fail.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import time
import sys
from pathlib import Path
from typing import Any

from tools.validate_federation_manifest import (
    SHA40,
    fail,
    load_json,
    validate_capabilities,
    validate_execution_adapters,
    validate_manifest,
    validate_orchestrated_capabilities,
    validate_resolved_heads,
)
from tools.validate_output_contract import validate_output

EXECUTION_SCHEMA = "public-integrity.federated-capability-execution.v1"
RECEIPT_SCHEMA = "public-integrity.federated-capability-executions.v1"


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def git_environment() -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")}
    env.update(
        {
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_SYSTEM": os.devnull,
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_TERMINAL_PROMPT": "0",
        }
    )
    return env


def run_command(
    command: list[str],
    cwd: Path,
    env: dict[str, str],
    timeout: int,
) -> tuple[int, bytes, bytes, bool, float]:
    started = time.perf_counter()
    try:
        result = subprocess.run(
            command,
            cwd=str(cwd),
            env=env,
            capture_output=True,
            check=False,
            timeout=timeout,
        )
        returncode, stdout, stderr, timed_out = result.returncode, result.stdout, result.stderr, False
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout or b""
        stderr = exc.stderr or b""
        returncode, stderr, timed_out = 124, stderr + b"\nexecution timed out\n", True
    except OSError as exc:
        returncode, stdout, stderr, timed_out = 126, b"", f"{type(exc).__name__}: {exc}\n".encode(), False
    duration_ms = round((time.perf_counter() - started) * 1000, 3)
    return returncode, stdout, stderr, timed_out, duration_ms

def exact_checkout_head(root: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        env=git_environment(),
        capture_output=True,
        check=False,
        text=True,
    )
    if result.returncode != 0:
        fail(f"{root}: cannot resolve checkout HEAD")
    head = result.stdout.strip()
    if not SHA40.fullmatch(head):
        fail(f"{root}: checkout HEAD is not a full SHA")
    return head


def relative_path(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path.resolve())


def command_record(
    *,
    adapter: dict[str, Any],
    producer: str,
    producer_head: str,
    consumer: str,
    consumer_head: str,
    command: list[str],
    cwd: Path,
    returncode: int,
    stdout: bytes,
    stderr: bytes,
    timed_out: bool,
    duration_ms: float,
    checks: dict[str, bool],
    report: Path | None = None,
    report_root: Path | None = None,
) -> dict[str, Any]:
    passed = returncode == 0 and not timed_out and all(checks.values())
    record: dict[str, Any] = {
        "schema": EXECUTION_SCHEMA,
        "adapter_id": adapter["id"],
        "producer": producer,
        "producer_head": producer_head,
        "capability": adapter["capability"],
        "consumer": consumer,
        "consumer_head": consumer_head,
        "execution": "adapter",
        "authority": "Public Integrity",
        "status": "passed" if passed else "failed",
        "network": adapter["network"],
        "side_effects": adapter["side_effects"],
        "command": command,
        "cwd": str(cwd),
        "returncode": returncode,
        "timed_out": timed_out,
        "duration_ms": duration_ms,
        "stdout_sha256": sha256_bytes(stdout),
        "stderr_sha256": sha256_bytes(stderr),
        "checks": checks,
    }
    if report is not None and report_root is not None and report.is_file():
        record["report_relative_path"] = relative_path(report, report_root)
        record["report_sha256"] = sha256_file(report)
    return record


def directory_digest(root: Path) -> tuple[str, int]:
    entries = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            fail(f"projection output contains an unsupported symlink: {path}")
        if path.is_file():
            data = path.read_bytes()
            entries.append({
                "path": path.relative_to(root).as_posix(),
                "sha256": sha256_bytes(data),
                "size": len(data),
            })
    rendered = json.dumps(entries, sort_keys=True, separators=(",", ":")).encode()
    return sha256_bytes(rendered), len(entries)


def execute_profile_adapter(
    adapter: dict[str, Any],
    *,
    central_root: Path,
    checkouts: Path,
    heads: dict[str, str],
    repositories: list[str],
) -> list[dict[str, Any]]:
    producer = adapter["producer"]
    producer_head = heads[producer]
    schema = central_root / "schemas" / "conformance-profile-v1.schema.json"
    if not schema.is_file():
        fail(f"profile-validation adapter schema is missing: {schema}")

    executions: list[dict[str, Any]] = []
    for consumer in repositories:
        slug = consumer.split("/", 1)[1]
        consumer_root = (checkouts / slug).resolve()
        if not consumer_root.is_dir():
            fail(f"{consumer}: checkout is missing: {consumer_root}")
        consumer_head = exact_checkout_head(consumer_root)
        if consumer_head != heads[consumer]:
            fail(f"{consumer}: checkout head does not match resolved head")

        command = [
            sys.executable,
            str(central_root / "tools" / "validate_repository_profile.py"),
            "--root",
            str(consumer_root),
            "--schema",
            str(schema),
            "--repository",
            consumer,
        ]
        returncode, stdout, stderr, timed_out, duration_ms = run_command(
            command, central_root, git_environment(), timeout=120
        )
        checks = {
            "exact_consumer_head": consumer_head == heads[consumer],
            "profile_validator_completed": returncode == 0 and not timed_out,
        }
        executions.append(
            command_record(
                adapter=adapter,
                producer=producer,
                producer_head=producer_head,
                consumer=consumer,
                consumer_head=consumer_head,
                command=command,
                cwd=central_root,
                returncode=returncode,
                stdout=stdout,
                stderr=stderr,
                timed_out=timed_out,
                duration_ms=duration_ms,
                checks=checks,
            )
        )
    return executions


def execute_rara_adapter(
    adapter: dict[str, Any],
    *,
    checkouts: Path,
    heads: dict[str, str],
    repositories: list[str],
    rara_python: Path,
    work_dir: Path,
) -> list[dict[str, Any]]:
    producer = adapter["producer"]
    producer_head = heads[producer]
    producer_root = (checkouts / producer.split("/", 1)[1]).resolve()
    if not producer_root.is_dir():
        fail(f"{producer}: producer checkout is missing: {producer_root}")

    report_dir = work_dir / "rara-reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    executions: list[dict[str, Any]] = []
    for consumer in repositories:
        slug = consumer.split("/", 1)[1]
        consumer_root = (checkouts / slug).resolve()
        if not consumer_root.is_dir():
            fail(f"{consumer}: checkout is missing: {consumer_root}")
        consumer_head = exact_checkout_head(consumer_root)
        if consumer_head != heads[consumer]:
            fail(f"{consumer}: checkout head does not match resolved head")

        report = report_dir / f"{slug}.json"
        if report.exists():
            report.unlink()
        command = [
            str(rara_python),
            str(producer_root / "tools" / "archaeologist.py"),
            "--repo",
            str(consumer_root),
            "--baseline",
            "main",
            "--out",
            str(report),
        ]
        env = git_environment()
        env["PYTHONPATH"] = str(producer_root / "tools")
        returncode, stdout, stderr, timed_out, duration_ms = run_command(
            command, producer_root, env, timeout=300
        )
        report_valid = False
        report_digest = None
        if report.is_file():
            try:
                parsed = json.loads(report.read_text(encoding="utf-8"))
                report_valid = (
                    isinstance(parsed, dict)
                    and parsed.get("schema") == "clawmas.archaeologist.census.v1"
                )
                if report_valid:
                    report_digest = sha256_file(report)
            except (OSError, json.JSONDecodeError):
                report_valid = False

        checks = {
            "exact_consumer_head": consumer_head == heads[consumer],
            "rara_completed": returncode == 0 and not timed_out,
            "report_schema_valid": report_valid,
        }
        record = command_record(
            adapter=adapter,
            producer=producer,
            producer_head=producer_head,
            consumer=consumer,
            consumer_head=consumer_head,
            command=command,
            cwd=producer_root,
            returncode=returncode,
            stdout=stdout,
            stderr=stderr,
            timed_out=timed_out,
            duration_ms=duration_ms,
            checks=checks,
            report=report,
            report_root=work_dir,
        )
        if report_digest is not None:
            record["report_sha256"] = report_digest
        executions.append(record)
    return executions


def execute_projection_adapter(
    adapter: dict[str, Any],
    *,
    central_root: Path,
    evidence_checkout: Path,
    evidence_head: str,
    checkouts: Path,
    heads: dict[str, str],
    repositories: list[str],
    work_dir: Path,
) -> list[dict[str, Any]]:
    source = (evidence_checkout / "portfolio-ledger" / "census").resolve()
    if not source.is_dir():
        fail(f"projection evidence source is missing: {source}")
    producer = adapter["producer"]
    producer_head = heads[producer]
    projection_root = work_dir / "projections"
    projection_root.mkdir(parents=True, exist_ok=True)
    executions: list[dict[str, Any]] = []

    for consumer in repositories:
        slug = consumer.split("/", 1)[1]
        consumer_root = (checkouts / slug).resolve()
        if not consumer_root.is_dir():
            fail(f"{consumer}: checkout is missing: {consumer_root}")
        consumer_head = exact_checkout_head(consumer_root)
        if consumer_head != heads[consumer]:
            fail(f"{consumer}: checkout head does not match resolved head")

        output = projection_root / slug
        output.mkdir(parents=True, exist_ok=True)
        command = [
            sys.executable,
            str(central_root / "tools" / "destination_evidence_projection.py"),
            str(source),
            str(output),
            consumer,
        ]
        projection_env = git_environment()
        projection_env["PYTHONPATH"] = str(central_root)
        returncode, stdout, stderr, timed_out, duration_ms = run_command(
            command, central_root, projection_env, timeout=300
        )
        summary = None
        summary_valid = False
        try:
            lines = [line for line in stdout.decode("utf-8", "replace").splitlines() if line.strip()]
            summary = json.loads(lines[-1]) if lines else None
            summary_valid = (
                isinstance(summary, dict)
                and summary.get("schema") == "public-integrity.evidence-projection.v1"
                and summary.get("repository") == consumer.casefold()
                and isinstance(summary.get("roots"), list)
                and isinstance(summary.get("records"), list)
            )
        except (json.JSONDecodeError, UnicodeDecodeError, IndexError):
            summary_valid = False

        tree_digest = None
        file_count = 0
        if output.is_dir():
            tree_digest, file_count = directory_digest(output)
        checks = {
            "exact_consumer_head": consumer_head == heads[consumer],
            "exact_evidence_head": evidence_head == exact_checkout_head(evidence_checkout),
            "projection_completed": returncode == 0 and not timed_out,
            "projection_summary_valid": summary_valid,
            "projection_output_present": file_count == (len(summary["records"]) if summary_valid else -1),
        }
        record = command_record(
            adapter=adapter,
            producer=producer,
            producer_head=producer_head,
            consumer=consumer,
            consumer_head=consumer_head,
            command=command,
            cwd=central_root,
            returncode=returncode,
            stdout=stdout,
            stderr=stderr,
            timed_out=timed_out,
            duration_ms=duration_ms,
            checks=checks,
        )
        record["source_head"] = evidence_head
        record["projection_tree_sha256"] = tree_digest
        record["projection_file_count"] = file_count
        if summary_valid:
            record["projection_root_count"] = len(summary["roots"])
            record["projection_record_count"] = len(summary["records"])
        executions.append(record)
    return executions



def execute_native_adapter(
    adapter: dict[str, Any],
    *,
    capability: dict[str, Any],
    checkouts: Path,
    heads: dict[str, str],
) -> list[dict[str, Any]]:
    """Run one declared native check at its producer's exact resolved head."""
    producer = adapter["producer"]
    producer_head = heads[producer]
    producer_root = (checkouts / producer.split("/", 1)[1]).resolve()
    if not producer_root.is_dir():
        fail(f"{producer}: producer checkout is missing: {producer_root}")

    producer_checkout_head = exact_checkout_head(producer_root)
    if producer_checkout_head != producer_head:
        fail(f"{producer}: checkout head does not match resolved head")

    command_text = capability.get("command")
    if not isinstance(command_text, str) or not command_text.strip():
        fail(f"{producer}/{adapter['capability']}: native adapter requires a concrete command")

    command = [
        "bash",
        "-o",
        "errexit",
        "-o",
        "nounset",
        "-o",
        "pipefail",
        "-c",
        command_text,
    ]
    env = git_environment()
    env["CI"] = "true"
    returncode, stdout, stderr, timed_out, duration_ms = run_command(
        command, producer_root, env, timeout=600
    )
    checks = {
        "exact_producer_head": producer_checkout_head == producer_head,
        "native_command_completed": returncode == 0 and not timed_out,
    }
    record = command_record(
        adapter=adapter,
        producer=producer,
        producer_head=producer_head,
        consumer=producer,
        consumer_head=producer_checkout_head,
        command=command,
        cwd=producer_root,
        returncode=returncode,
        stdout=stdout,
        stderr=stderr,
        timed_out=timed_out,
        duration_ms=duration_ms,
        checks=checks,
    )
    record["declared_runtime"] = adapter["runtime"]
    record["declared_capability_side_effects"] = capability["side_effects"]
    return [record]



def execute_package_check_adapter(
    adapter: dict[str, Any],
    *,
    capability: dict[str, Any],
    checkouts: Path,
    heads: dict[str, str],
    work_dir: Path,
) -> list[dict[str, Any]]:
    """Run a producer-local package check with an explicit registry-only bootstrap."""
    producer = adapter["producer"]
    producer_head = heads[producer]
    producer_root = (checkouts / producer.split("/", 1)[1]).resolve()
    if not producer_root.is_dir():
        fail(f"{producer}: producer checkout is missing: {producer_root}")

    producer_checkout_head = exact_checkout_head(producer_root)
    if producer_checkout_head != producer_head:
        fail(f"{producer}: checkout head does not match resolved head")

    command_text = capability.get("command")
    if not isinstance(command_text, str) or not command_text.strip():
        fail(f"{producer}/{adapter['capability']}: package adapter requires a concrete command")

    command_script = f"""set -euo pipefail
install_start_ns="$(date +%s%N)"
corepack enable
corepack pnpm --version
corepack pnpm install --frozen-lockfile --prefer-offline --ignore-scripts
install_end_ns="$(date +%s%N)"
printf '__PUBLIC_INTEGRITY_PHASE__ pnpm_install_ms=%s\\n' "$(( (install_end_ns - install_start_ns) / 1000000 ))"
check_start_ns="$(date +%s%N)"
check_status=0
if {command_text}; then
    check_status=0
else
    check_status=$?
fi
check_end_ns="$(date +%s%N)"
printf '__PUBLIC_INTEGRITY_PHASE__ declared_check_ms=%s\\n' "$(( (check_end_ns - check_start_ns) / 1000000 ))"
exit "$check_status"
"""
    command = [
        "bash",
        "-o",
        "errexit",
        "-o",
        "nounset",
        "-o",
        "pipefail",
        "-c",
        command_script,
    ]
    env = git_environment()
    env.update(
        {
            "CI": "true",
            "COREPACK_ENABLE_DOWNLOAD_PROMPT": "0",
            "COREPACK_DEFAULT_TO_LATEST": "0",
            "NPM_CONFIG_REGISTRY": "https://registry.npmjs.org/",
            "npm_config_registry": "https://registry.npmjs.org/",
        }
    )
    returncode, stdout, stderr, timed_out, duration_ms = run_command(
        command, producer_root, env, timeout=1200
    )
    checks = {
        "exact_producer_head": producer_checkout_head == producer_head,
        "package_check_completed": returncode == 0 and not timed_out,
    }
    record = command_record(
        adapter=adapter,
        producer=producer,
        producer_head=producer_head,
        consumer=producer,
        consumer_head=producer_checkout_head,
        command=command,
        cwd=producer_root,
        returncode=returncode,
        stdout=stdout,
        stderr=stderr,
        timed_out=timed_out,
        duration_ms=duration_ms,
        checks=checks,
    )
    record["declared_runtime"] = adapter["runtime"]
    record["declared_capability_side_effects"] = capability["side_effects"]
    record["declared_command"] = command_text
    phase_durations: dict[str, float] = {}
    for line in stdout.decode("utf-8", "replace").splitlines():
        prefix = "__PUBLIC_INTEGRITY_PHASE__ "
        if line.startswith(prefix) and "=" in line:
            key, value = line[len(prefix):].split("=", 1)
            try:
                phase_durations[key] = float(value)
            except ValueError:
                pass
    record["phase_durations_ms"] = phase_durations
    cache_hit = os.environ.get("FEDERATED_ACPX_CACHE_HIT")
    if cache_hit in {"true", "false"}:
        record["package_store_cache_hit"] = cache_hit == "true"
    record["registry_scope"] = "https://registry.npmjs.org/"
    if returncode != 0 or timed_out:
        record["untrusted_diagnostic_excerpt"] = (
            (stdout + b"\n" + stderr).decode("utf-8", "replace")[-4000:]
        )
    return [record]


def execute_isolated_install_adapter(
    adapter: dict[str, Any],
    *,
    capability: dict[str, Any],
    checkouts: Path,
    heads: dict[str, str],
    work_dir: Path,
) -> list[dict[str, Any]]:
    """Run a declared package-install contract in a disposable offline venv."""
    producer = adapter["producer"]
    producer_head = heads[producer]
    producer_root = (checkouts / producer.split("/", 1)[1]).resolve()
    if not producer_root.is_dir():
        fail(f"{producer}: producer checkout is missing: {producer_root}")

    producer_checkout_head = exact_checkout_head(producer_root)
    if producer_checkout_head != producer_head:
        fail(f"{producer}: checkout head does not match resolved head")

    command_text = capability.get("command")
    if not isinstance(command_text, str) or not command_text.strip():
        fail(f"{producer}/{adapter['capability']}: isolated adapter requires a concrete command")

    install_root = (work_dir / "isolated-installs" / producer.split("/", 1)[1]).resolve()
    if install_root.exists():
        fail(f"{producer}: isolated install path already exists: {install_root}")
    install_root.parent.mkdir(parents=True, exist_ok=True)

    command_script = f"""set -euo pipefail
python3 -m venv --system-site-packages "{install_root}"
"{install_root}/bin/python" -m pip install --no-deps --no-input --index-url https://pypi.org/simple .
"{install_root}/bin/ra" --version
"{install_root}/bin/ra" skill-path
"""
    command = [
        "bash",
        "-o",
        "errexit",
        "-o",
        "nounset",
        "-o",
        "pipefail",
        "-c",
        command_script,
    ]
    env = git_environment()
    env.update(
        {
            "CI": "true",
            "PIP_NO_INPUT": "1",
            "PIP_DISABLE_PIP_VERSION_CHECK": "1",
        }
    )
    returncode, stdout, stderr, timed_out, duration_ms = run_command(
        command, producer_root, env, timeout=600
    )
    checks = {
        "exact_producer_head": producer_checkout_head == producer_head,
        "isolated_install_completed": returncode == 0 and not timed_out,
    }
    record = command_record(
        adapter=adapter,
        producer=producer,
        producer_head=producer_head,
        consumer=producer,
        consumer_head=producer_checkout_head,
        command=command,
        cwd=producer_root,
        returncode=returncode,
        stdout=stdout,
        stderr=stderr,
        timed_out=timed_out,
        duration_ms=duration_ms,
        checks=checks,
    )
    record["declared_runtime"] = adapter["runtime"]
    record["declared_capability_side_effects"] = capability["side_effects"]
    record["declared_command"] = command_text
    record["isolated_install_root"] = str(install_root)
    if returncode != 0 or timed_out:
        record["untrusted_diagnostic_excerpt"] = (
            (stdout + b"\n" + stderr).decode("utf-8", "replace")[-4000:]
        )
    return [record]

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--capability-dir", required=True, type=Path)
    parser.add_argument("--checkouts", required=True, type=Path)
    parser.add_argument("--resolved-heads", required=True, type=Path)
    parser.add_argument("--rara-python", required=True, type=Path)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--evidence-checkout", type=Path)
    parser.add_argument("--evidence-head", type=Path)
    args = parser.parse_args(argv)

    manifest = load_json(args.manifest)
    rows = validate_manifest(manifest)
    repositories = [row["repository"] for row in rows]
    heads = validate_resolved_heads(load_json(args.resolved_heads), rows)
    adapters = validate_execution_adapters(manifest, set(repositories))
    orchestrated = validate_orchestrated_capabilities(manifest, set(repositories))
    evidence_head = None
    evidence_checkout = None
    if any(adapter["id"] == "destination-evidence-projection.v1" for adapter in adapters):
        if args.evidence_checkout is None or args.evidence_head is None:
            fail("evidence projection requires --evidence-checkout and --evidence-head")
        evidence_info = load_json(args.evidence_head)
        if (
            not isinstance(evidence_info, dict)
            or evidence_info.get("repository") != "Footloose9/agent-conformance-lab"
            or evidence_info.get("branch") != "evidence/federated-census"
            or not SHA40.fullmatch(str(evidence_info.get("head", "")))
        ):
            fail("invalid evidence source identity")
        evidence_head = evidence_info["head"]
        evidence_checkout = args.evidence_checkout.resolve()
        if not evidence_checkout.is_dir():
            fail(f"evidence checkout is missing: {evidence_checkout}")
        if exact_checkout_head(evidence_checkout) != evidence_head:
            fail("evidence checkout head does not match resolved evidence head")

    capability_ids: dict[str, set[str]] = {}
    capability_records: dict[str, dict[str, dict[str, Any]]] = {}
    for row in rows:
        repository = row["repository"]
        slug = repository.split("/", 1)[1]
        path = args.capability_dir / slug / row["capability_manifest"]
        capabilities = validate_capabilities(load_json(path), repository)
        capability_ids[repository] = {capability["id"] for capability in capabilities}
        capability_records[repository] = {
            capability["id"]: capability for capability in capabilities
        }

    for adapter in adapters:
        if adapter["capability"] not in capability_records[adapter["producer"]]:
            fail(
                f'{adapter["id"]}: producer {adapter["producer"]} does not declare '
                f'{adapter["capability"]}'
            )

    checkouts = args.checkouts.resolve()
    central_root = (checkouts / "agent-conformance-lab").resolve()
    if not central_root.is_dir():
        fail(f"central checkout is missing: {central_root}")
    work_dir = args.work_dir.resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)

    executions: list[dict[str, Any]] = []
    for adapter in adapters:
        if adapter["id"] == "profile-validation.v1":
            executions.extend(
                execute_profile_adapter(
                    adapter,
                    central_root=central_root,
                    checkouts=checkouts,
                    heads=heads,
                    repositories=repositories,
                )
            )
        elif adapter["id"] == "rara-readonly-census.v1":
            executions.extend(
                execute_rara_adapter(
                    adapter,
                    checkouts=checkouts,
                    heads=heads,
                    repositories=repositories,
                    rara_python=args.rara_python.resolve(),
                    work_dir=work_dir,
                )
            )
        elif adapter["id"] == "destination-evidence-projection.v1":
            if evidence_checkout is None or evidence_head is None:
                fail("evidence projection inputs were not initialized")
            executions.extend(
                execute_projection_adapter(
                    adapter,
                    central_root=central_root,
                    evidence_checkout=evidence_checkout,
                    evidence_head=evidence_head,
                    checkouts=checkouts,
                    heads=heads,
                    repositories=repositories,
                    work_dir=work_dir,
                )
            )
        elif adapter["kind"] == "cross-repository-native-check":
            executions.extend(
                execute_native_adapter(
                    adapter,
                    capability=capability_records[adapter["producer"]][adapter["capability"]],
                    checkouts=checkouts,
                    heads=heads,
                )
            )
        elif adapter["kind"] == "cross-repository-package-check":
            executions.extend(
                execute_package_check_adapter(
                    adapter,
                    capability=capability_records[adapter["producer"]][adapter["capability"]],
                    checkouts=checkouts,
                    heads=heads,
                    work_dir=work_dir,
                )
            )
        elif adapter["kind"] == "cross-repository-isolated-install-check":
            executions.extend(
                execute_isolated_install_adapter(
                    adapter,
                    capability=capability_records[adapter["producer"]][adapter["capability"]],
                    checkouts=checkouts,
                    heads=heads,
                    work_dir=work_dir,
                )
            )
        else:
            fail(f'{adapter["id"]}: no implementation is registered in the runner')

    orchestrated_keys = set()
    for orchestration in orchestrated:
        key = (orchestration["repository"], orchestration["capability"])
        if key[1] not in capability_records[key[0]]:
            fail(
                f'{key[0]}/{key[1]}: orchestrated capability is not declared by its repository'
            )
        orchestrated_keys.add(key)

    unadapted: dict[str, list[str]] = {}
    enabled = {(adapter["producer"], adapter["capability"]) for adapter in adapters}
    for repository, capabilities in capability_ids.items():
        unadapted[repository] = sorted(
            capability
            for capability in capabilities
            if (repository, capability) not in enabled
            and (repository, capability) not in orchestrated_keys
        )

    passed = sum(execution["status"] == "passed" for execution in executions)
    failed = len(executions) - passed
    durations = [execution["duration_ms"] for execution in executions]
    slowest = max(executions, key=lambda execution: execution["duration_ms"]) if executions else None
    timing = {
        "execution_duration_ms_sum": round(sum(durations), 3),
        "execution_duration_ms_max": round(max(durations), 3) if durations else 0.0,
        "slowest_execution": {
            "adapter_id": slowest["adapter_id"],
            "consumer": slowest["consumer"],
            "duration_ms": slowest["duration_ms"],
        } if slowest is not None else None,
    }
    receipt = {
        "schema": RECEIPT_SCHEMA,
        "mode": "adapter-execution",
        "execution_authority": "Public Integrity",
        "network": "disabled",
        "adapter_count": len(adapters),
        "repository_count": len(repositories),
        "execution_count": len(executions),
        "passed": passed,
        "failed": failed,
        "timing": timing,
        "unadapted_capabilities": unadapted,
        "orchestrated_capabilities": orchestrated,
        "repository_heads": heads,
        "source_heads": (
            {"evidence/federated-census": evidence_head}
            if evidence_head is not None else {}
        ),
        "executions": executions,
    }
    validate_output(manifest, "federated-capability-executions", receipt)
    args.output.write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "execution_count": len(executions),
                "passed": passed,
                "failed": failed,
                "output": str(args.output),
            },
            sort_keys=True,
        )
    )
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
