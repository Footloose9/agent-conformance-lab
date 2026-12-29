"""Run incumbent RaRa archaeology and restoration in disposable hosted clones."""
import argparse
import base64
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from tools.integration_census import REPOS
from tools.reconciliation_store import retain
from tools.rara_federated_cycle import REVISION

def execute(source, packet, ledger, artifacts, repository=None):
    source, ledger, artifacts = map(lambda p: Path(p).resolve(), (source, ledger, artifacts))
    if subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip() != REVISION:
        raise ValueError("unexpected RaRa revision")
    data = json.loads(Path(packet).read_text())
    repositories = [repository] if repository is not None else list(REPOS)
    if repository is not None and repository not in REPOS:
        raise ValueError("unexpected repository")
    artifacts.mkdir(parents=True, exist_ok=True)
    failures = []
    for repo in repositories:
        name = "footloose9/" + repo
        head = data["current_heads"].get(name)
        if not head:
            continue
        out = artifacts / repo
        out.mkdir(parents=True, exist_ok=True)
        receipt = {"schema": "portfolio-rara-native-restoration.v1", "repository": name,
                   "source_revision": REVISION, "target_revision": head,
                   "engineering_complete": False, "steps": []}
        if not head:
            receipt["status"] = "failed"
            receipt["error"] = "missing_current_head"
            (out / "receipt.json").write_text(json.dumps(receipt, sort_keys=True, indent=2))
            retain(ledger, receipt)
            failures.append(repo)
            continue
        try:
            with tempfile.TemporaryDirectory() as temp:
                clone = Path(temp) / "repo"
                commands = [
                    ["git", "clone", "--no-tags", "--single-branch", "https://github.com/Footloose9/" + repo + ".git", str(clone)],
                    ["git", "-C", str(clone), "checkout", "--detach", head],
                ]
                for command in commands:
                    subprocess.run(command, check=True)
                # Materialize the observed branches as local refs for the incumbent census.
                subprocess.run(["git", "-C", str(clone), "branch", "-f", "federated-baseline", head], check=True)
                for row in data["candidates"]:
                    if row["repository"] == name and not row["branch"].startswith(("preservation/", "evidence/")) and (row.get("recovery_required") is True or not row["branch"].startswith(("engineering/source-", "rara/review-", "rara/upstream-"))):
                        subprocess.run(["git", "-C", str(clone), "fetch", "--no-tags", "origin", row["candidate"]], check=True)
                        subprocess.run(["git", "-C", str(clone), "branch", "-f", "candidate-" + row["candidate"], row["candidate"]], check=True)
                bundle = out / "bundle"
                for script, args in [
                    ("recoverable_run.py", ["--repo", str(clone), "--bundle", str(bundle), "--baseline", "federated-baseline"]),
                    ("restoration_architect.py", ["--repo", str(clone), "--bundle", str(bundle), "--output", str(out / "restoration")]),
                ]:
                    p = subprocess.run([sys.executable, str(source / "tools" / script), *args], capture_output=True)
                    (out / (script + ".log")).write_bytes(p.stdout + p.stderr)
                    receipt["steps"].append({"script": script, "exit_code": p.returncode})
                    if p.returncode:
                        break
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            receipt["error"] = type(exc).__name__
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
        successful = not receipt.get("error") and len(receipt["steps"]) == 2 and all(step["exit_code"] == 0 for step in receipt["steps"])
        receipt["status"] = "success" if successful else "failed"
        (out / "receipt.json").write_text(json.dumps(receipt, sort_keys=True, indent=2))
        receipt_digest = retain(ledger, receipt)
        if not successful:
            failures.append(repo)
            continue
        for relative, patch_digest in sorted(receipt["retained_patches"].items()):
            retain(ledger, {"schema": "portfolio-rara-review-work.v1",
                "repository": name, "target_revision": head,
                "receipt_digest": receipt_digest, "patch_digest": patch_digest,
                "artifact": relative, "required_checks": ["current_head", "patch_integrity", "regression", "diff_review"],
                "authority": "proposal", "engineering_complete": False})
    return 1 if failures else 0

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", choices=REPOS)
    parser.add_argument("source")
    parser.add_argument("packet")
    parser.add_argument("ledger")
    parser.add_argument("artifacts")
    args = parser.parse_args()
    raise SystemExit(execute(args.source, args.packet, args.ledger, args.artifacts, args.repository))
