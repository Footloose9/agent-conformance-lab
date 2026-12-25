"""Discover fork upstreams and retain revision-bound assimilation evidence."""
import base64
import hashlib
import subprocess
import tempfile
from pathlib import Path
from tools.integration_census import REPOS, get, pages
from tools.reconciliation_store import retain, load_retained
from tools.upstream_assimilation import trial

def cycle(root):
    root = Path(root)
    seen = set()
    compared = set()
    def review(result, key):
        if result["status"] != "clean":
            return
        raw = base64.b64decode(result["artifacts"]["merge.patch"], validate=True)
        repo, base, revision = (result[k] for k in ("repository", "base", "revision"))
        patch = retain(root, {"schema":"portfolio-rara-patch.v1","repository":repo,"target_revision":base,"source_revision":revision,"sha256":hashlib.sha256(raw).hexdigest(),"encoding":"base64","content":base64.b64encode(raw).decode(),"authority":"review-only"})
        retain(root, {"schema":"portfolio-upstream-review-work.v1","repository":repo,"target_revision":base,"source_revision":revision,"tree":result["tree"],"patch_digest":patch,"receipt_digest":key,"required_checks":["destination_native_ci","diff_review"],"engineering_complete":False})
    def fork_work(record, digest):
        if not record.get("commits_complete") or record.get("ahead_by", 0) <= 0:
            return
        retain(root, {"schema":"portfolio-ecosystem-review-work.v1",
                      "repository":record["discovery"]["repository"],
                      "external_repository":record["discovery"]["external_repository"],
                      "external_repository_id":record["discovery"]["external_repository_id"],
                      "target_revision":record["base"],"source_revision":record["revision"],
                      "comparison_digest":digest,"authority":"review-only",
                      "required_checks":["source_provenance","semantic_novelty","license_compatibility","destination_native_ci"],
                      "engineering_complete":False})
    for p in root.glob("*.json"):
        v = load_retained(root, p.stem)
        if v.get("schema") == "portfolio-ecosystem-comparison.v1" and v.get("commits_complete"):
            fork_work(v, p.stem)
            compared.add((v["discovery"]["repository"], v["discovery"]["external_repository_id"], v["base"], v["revision"]))
        if v.get("schema") == "portfolio-upstream-trial.v1" and v.get("status") in ("clean", "conflict", "already_integrated"):
            review(v, p.stem)
            seen.add((v["repository"], v["base"], v["revision"]))
    for name in REPOS:
        repo = "footloose9/" + name
        try:
            meta = get(name)
            # Retain public fork identities as discovery observations, not merge authority.
            for fork in pages(name + "/forks"):
                if fork.get("private") or not fork.get("full_name") or not fork.get("id"):
                    continue
                observation = {"schema":"portfolio-ecosystem-discovery.v1","repository":repo,"relationship":"fork","external_repository":fork["full_name"],"external_repository_id":fork["id"],"default_branch":fork.get("default_branch"),"authority":"observation-only"}
                retain(root, observation)
                try:
                    branch = fork.get("default_branch")
                    if not branch:
                        continue
                    from urllib.parse import quote
                    base = get(name + "/commits/" + quote(meta["default_branch"], safe=""))["sha"]
                    revision = subprocess.check_output(["git", "ls-remote", "https://github.com/" + fork["full_name"] + ".git", "refs/heads/" + branch], text=True).split()[0]
                    identity = (repo, fork["id"], base, revision)
                    if identity in compared:
                        continue
                    path = name + "/compare/" + base + "..." + revision
                    comparison = get(path)
                    commits = [c["sha"] for c in pages(path, "commits")]
                    complete = len(set(commits)) == len(commits) == comparison["ahead_by"]
                    record = {"schema":"portfolio-ecosystem-comparison.v1","discovery":observation,"base":base,"revision":revision,"merge_base":comparison["merge_base_commit"]["sha"],"status":comparison["status"],"ahead_by":comparison["ahead_by"],"behind_by":comparison["behind_by"],"observed_commits":commits,"commits_complete":complete,"authority":"observation-only"}
                    key = retain(root, record)
                    fork_work(record, key)
                except Exception as exc:
                    retain(root, {"schema":"portfolio-ecosystem-comparison-failure.v1","discovery":observation,"error_type":type(exc).__name__})
            parent = meta.get("parent")
            if not parent or parent.get("private"):
                continue
            base = get(name + "/commits/" + meta["default_branch"])["sha"]
            revision = subprocess.check_output(["git", "ls-remote", "https://github.com/" + parent["full_name"] + ".git", "refs/heads/" + parent["default_branch"]], text=True).split()[0]
            if base == revision:
                retain(root, {"schema":"portfolio-upstream-trial.v1","repository":repo,"base":base,"revision":revision,"status":"already_integrated"})
                continue
            if (repo, base, revision) in seen:
                continue
            with tempfile.TemporaryDirectory() as tmp:
                result = trial(repo, parent["full_name"], base, revision, tmp)
                result["artifacts"] = {p.name: base64.b64encode(p.read_bytes()).decode() for p in Path(tmp).iterdir() if p.name != "receipt.json"}
                key = retain(root, result)
                review(result, key)
        except Exception as exc:
            retain(root, {"schema":"portfolio-upstream-discovery-failure.v1","repository":repo,"error_type":type(exc).__name__})

if __name__ == "__main__":
    import sys
    cycle(sys.argv[1])
