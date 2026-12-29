"""Run incumbent RaRa archaeology and restoration in disposable hosted clones."""
import base64
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from tools.integration_census import REPOS
from tools.reconciliation_store import retain
from tools.rara_federated_cycle import REVISION

# Bound each repository independently so one large or unreachable repository
# cannot consume the entire federation job. Timeout receipts remain durable
# observations and do not authorize restoration.
NATIVE_REPOSITORY_TIMEOUT = 180


def run_bounded(command, deadline, **kwargs):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise subprocess.TimeoutExpired(command, NATIVE_REPOSITORY_TIMEOUT)
    return subprocess.run(command, timeout=remaining, **kwargs)


def execute(source, packet, ledger, artifacts):
    source, ledger, artifacts = map(lambda p: Path(p).resolve(), (source, ledger, artifacts))
    if subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip() != REVISION:
        raise ValueError("unexpected RaRa revision")
    data = json.loads(Path(packet).read_text())
    artifacts.mkdir(parents=True, exist_ok=True)
    for repo in REPOS:
        name = "footloose9/" + repo
        head = data["current_heads"].get(name)
        if not head:
            continue
        out = artifacts / repo
        out.mkdir()
        receipt = {"schema": "portfolio-rara-native-restoration.v1", "repository": name,
                   "source_revision": REVISION, "target_revision": head,
                   "engineering_complete": False, "steps": []}
        phase = "prepare"
        try:
            deadline = time.monotonic() + NATIVE_REPOSITORY_TIMEOUT
            with tempfile.TemporaryDirectory() as temp:
                clone = Path(temp) / "repo"
                phase = "clone"
                run_bounded(
                    ["git", "clone", "--no-tags", "--single-branch",
                     "https://github.com/Footloose9/" + repo + ".git", str(clone)],
                    deadline, check=True)
                phase = "checkout"
                run_bounded(["git", "-C", str(clone), "checkout", "--detach", head],
                            deadline, check=True)
                # Materialize the observed branches as local refs for the incumbent census.
                phase = "baseline_ref"
                run_bounded(["git", "-C", str(clone), "branch", "-f",
                             "federated-baseline", head], deadline, check=True)
                for row in data["candidates"]:
                    if (row["repository"] == name
                            and not row["branch"].startswith(("preservation/", "evidence/"))
                            and (row.get("recovery_required") is True
                                 or not row["branch"].startswith(
                                     ("engineering/source-", "rara/review-", "rara/upstream-")))):
                        phase = "candidate_fetch:" + row["candidate"]
                        run_bounded(["git", "-C", str(clone), "fetch", "--no-tags",
                                     "origin", row["candidate"]], deadline, check=True)
                        phase = "candidate_ref:" + row["candidate"]
                        run_bounded(["git", "-C", str(clone), "branch", "-f",
                                     "candidate-" + row["candidate"], row["candidate"]],
                                    deadline, check=True)
                bundle = out / "bundle"
                for script, args in [
                    ("recoverable_run.py", ["--repo", str(clone), "--bundle",
                                            str(bundle), "--baseline",
                                            "federated-baseline"]),
                    ("restoration_architect.py", ["--repo", str(clone), "--bundle",
                                                  str(bundle), "--output",
                                                  str(out / "restoration")]),
                ]:
                    phase = script
                    p = run_bounded([sys.executable, str(source / "tools" / script), *args],
                                    deadline, capture_output=True)
                    (out / (script + ".log")).write_bytes(p.stdout + p.stderr)
                    receipt["steps"].append({"script": script, "exit_code": p.returncode})
                    if p.returncode:
                        break
        except subprocess.TimeoutExpired as exc:
            receipt["error"] = "TimeoutExpired"
            receipt["error_phase"] = phase
            receipt["error_command"] = exc.cmd
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            receipt["error"] = type(exc).__name__
            receipt["error_phase"] = phase
        receipt["artifacts"] = {str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in sorted(out.rglob("*")) if p.is_file() and not p.is_symlink()}
        receipt["retained_patches"] = {}
        for patch in sorted((out / "restoration").rglob("*.patch")):
            if not patch.is_file() or patch.is_symlink():
                continue
            raw = patch.read_bytes()
            if not raw.strip():
                continue
            digest = hashlib.sha256(raw).hexdigest()
            relative = str(patch.relative_to(out))
            if receipt["artifacts"].get(relative) != digest:
                raise ValueError("patch changed during retention")
            receipt["retained_patches"][relative] = retain(ledger, {
                "schema": "portfolio-rara-patch.v1", "repository": name,
                "target_revision": head, "source_revision": REVISION,
                "sha256": digest, "encoding": "base64",
                "content": base64.b64encode(raw).decode("ascii"),
                "authority": "review-only"})
        receipt_digest = retain(ledger, receipt)
        if receipt.get("error") or len(receipt["steps"]) != 2 or any(step["exit_code"] != 0 for step in receipt["steps"]):
            continue
        for relative, patch_digest in sorted(receipt["retained_patches"].items()):
            retain(ledger, {"schema": "portfolio-rara-review-work.v1",
                "repository": name, "target_revision": head,
                "receipt_digest": receipt_digest, "patch_digest": patch_digest,
                "artifact": relative, "required_checks": ["current_head", "patch_integrity", "regression", "diff_review"],
                "authority": "proposal", "engineering_complete": False})


if __name__ == "__main__":
    execute(*sys.argv[1:])
