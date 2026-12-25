"""Run incumbent RaRa archaeology and restoration in disposable hosted clones."""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from tools.integration_census import REPOS
from tools.reconciliation_store import retain
from tools.rara_federated_cycle import REVISION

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
        try:
            with tempfile.TemporaryDirectory() as temp:
                clone = Path(temp) / "repo"
                commands = [
                    ["git", "clone", "--no-tags", "https://github.com/Footloose9/" + repo + ".git", str(clone)],
                    ["git", "-C", str(clone), "checkout", "--detach", head],
                ]
                for command in commands:
                    subprocess.run(command, check=True)
                # Materialize the observed branches as local refs for the incumbent census.
                subprocess.run(["git", "-C", str(clone), "branch", "-f", "federated-baseline", head], check=True)
                for row in data["candidates"]:
                    if row["repository"] == name and not row["branch"].startswith("preservation/"):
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
        retain(ledger, receipt)

if __name__ == "__main__":
    execute(*sys.argv[1:])
