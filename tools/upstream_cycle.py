"""Discover fork upstreams and retain revision-bound assimilation evidence."""
import base64
import hashlib
import json
import tempfile
from pathlib import Path
from tools.integration_census import REPOS, get
from tools.reconciliation_store import retain, load_retained
from tools.upstream_assimilation import trial

def cycle(root):
    root = Path(root)
    seen = set()
    for p in root.glob("*.json"):
        v = load_retained(root, p.stem)
        if v.get("schema") == "portfolio-upstream-trial.v1" and v.get("status") in ("clean", "conflict", "already_integrated"):
            seen.add((v["repository"], v["base"], v["revision"]))
    for name in REPOS:
        repo = "footloose9/" + name
        try:
            meta = get(name)
            parent = meta.get("parent")
            if not parent or parent.get("private"):
                continue
            base = get(name + "/commits/" + meta["default_branch"])["sha"]
            comparison = get(name + "/compare/" + base + "..." + parent["owner"]["login"] + ":" + parent["default_branch"])
            revision = comparison["commits"][-1]["sha"] if comparison["commits"] else comparison["merge_base_commit"]["sha"]
            if comparison["ahead_by"] == 0:
                retain(root, {"schema":"portfolio-upstream-trial.v1","repository":repo,"base":base,"revision":revision,"status":"already_integrated"})
                continue
            if (repo, base, revision) in seen:
                continue
            with tempfile.TemporaryDirectory() as tmp:
                result = trial(repo, parent["full_name"], base, revision, tmp)
                result["artifacts"] = {p.name: base64.b64encode(p.read_bytes()).decode() for p in Path(tmp).iterdir() if p.name != "receipt.json"}
                key = retain(root, result)
                if result["status"] == "clean":
                    raw = (Path(tmp) / "merge.patch").read_bytes()
                    if not raw:
                        continue
                    patch = retain(root, {"schema":"portfolio-rara-patch.v1","repository":repo,"target_revision":base,"source_revision":revision,"sha256":hashlib.sha256(raw).hexdigest(),"encoding":"base64","content":base64.b64encode(raw).decode(),"authority":"review-only"})
                    retain(root, {"schema":"portfolio-upstream-review-work.v1","repository":repo,"target_revision":base,"source_revision":revision,"tree":result["tree"],"patch_digest":patch,"receipt_digest":key,"required_checks":["destination_native_ci","diff_review"],"engineering_complete":False})
        except Exception as exc:
            retain(root, {"schema":"portfolio-upstream-discovery-failure.v1","repository":repo,"error_type":type(exc).__name__})

if __name__ == "__main__":
    import sys
    cycle(sys.argv[1])
