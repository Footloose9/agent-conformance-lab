"""Discover fork upstreams and retain revision-bound assimilation evidence."""
import base64
import hashlib
import subprocess
import tempfile
import re
import os
from pathlib import Path
from tools.integration_census import REPOS, get, pages
from tools.reconciliation_store import retain, load_retained
from tools.upstream_assimilation import trial

COMMAND_TIMEOUT_SECONDS = 30

def remote_head(repository, branch):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("invalid repository identity")
    ref = "refs/heads/" + branch
    result = subprocess.run(
        ["git", "ls-remote", "--exit-code", "https://github.com/" + repository + ".git", ref],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=COMMAND_TIMEOUT_SECONDS,
    )
    rows = result.stdout.splitlines()
    matches = [row.split()[0] for row in rows if row.split()[1:] == [ref]]
    if len(matches) != 1 or not re.fullmatch(r"[0-9a-f]{40}", matches[0]):
        raise ValueError("unresolved remote revision")
    return matches[0]

def compare_git(repository, external, base, revision, object_store=None):
    from contextlib import nullcontext
    with (tempfile.TemporaryDirectory() if object_store is None else nullcontext(str(object_store))) as tmp:
        env = {**os.environ, "GIT_NO_REPLACE_OBJECTS":"1", "GIT_TERMINAL_PROMPT":"0"}
        def git(*args):
            result = subprocess.run(
                ["git", "-C", tmp, "-c", "core.hooksPath=/dev/null", *args],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                text=True,
                timeout=COMMAND_TIMEOUT_SECONDS,
            )
            return result.stdout.strip()
        if not (Path(tmp) / "HEAD").is_file():
            git("init", "--bare")
        for repo, sha in ((repository, base), (external, revision)):
            if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or not re.fullmatch(r"[0-9a-f]{40}", sha):
                raise ValueError("invalid source binding")
            # Fetch each exact revision from its declared source once per store.
            ref = "refs/observed/" + hashlib.sha256(repo.lower().encode()).hexdigest() + "/" + sha
            if subprocess.run(
                ["git", "-C", tmp, "show-ref", "--verify", "--quiet", ref],
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=COMMAND_TIMEOUT_SECONDS,
            ).returncode != 0:
                git("fetch", "--no-tags", "https://github.com/" + repo + ".git", sha + ":" + ref)
            if git("rev-parse", ref) != sha:
                raise ValueError("source revision mismatch")
        behind, ahead = map(int, git("rev-list", "--left-right", "--count", base + "..." + revision).split())
        commits = git("rev-list", base + ".." + revision).splitlines()
        ancestors = git("merge-base", "--all", base, revision).splitlines()
        return {"merge_base":ancestors[0] if len(ancestors)==1 else None,
                "merge_bases":ancestors,"status":"diverged" if ahead and behind else "ahead" if ahead else "behind" if behind else "identical",
                "ahead_by":ahead,"behind_by":behind,"observed_commits":commits,
                "commits_complete":len(set(commits)) == len(commits) == ahead,"transport":"git"}

def cycle(root):
    with tempfile.TemporaryDirectory() as store:
        return _cycle(root, store)

def _cycle(root, store):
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
    # Independent external projects are research observations, not fork merge candidates.
    import json
    seed_path = Path(__file__).resolve().parents[1] / "research/ecosystem-seeds-20261225.json"
    if seed_path.is_file():
        seeds = json.loads(seed_path.read_text(encoding="utf-8"))
        for seed in seeds["records"]:
            external = seed["repository"]
            try:
                if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", external):
                    raise ValueError("invalid external identity")
                result = subprocess.run(
                    ["git", "ls-remote", "--symref", "https://github.com/" + external + ".git", "HEAD"],
                    check=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=COMMAND_TIMEOUT_SECONDS,
                )
                rows = result.stdout.splitlines()
                heads = [row.split()[0] for row in rows if len(row.split()) == 2 and row.split()[1] == "HEAD"]
                if len(heads) != 1 or not re.fullmatch(r"[0-9a-f]{40}", heads[0]):
                    raise ValueError("unresolved external HEAD")
                retain(root, {"schema":"portfolio-independent-research-observation.v1","external_repository":external,"destination":seed["destination"],"source_revision":heads[0],"authority":"research-only","rights_verified":False,"engineering_complete":False})
            except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired, TimeoutError, ValueError) as exc:
                retain(root, {"schema":"portfolio-independent-research-failure.v1","external_repository":external,"destination":seed["destination"],"error_type":type(exc).__name__})
    # Reconcile independent observations into content-addressed destination work.
    destinations = {"RaRa":"clawmas-repository-archaeologist","Agent Conformance Lab":"agent-conformance-lab","ACPX":"acpx","Scientia Universalis":"scientia-universalis","Pro Se Legal Assistant":"pro-se-legal-assistant","Hyperfabric Evolution":"hyperfabric-evolution"}
    for path in sorted(root.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        if raw.get("schema") != "portfolio-independent-research-observation.v1":
            continue
        observation = load_retained(root, path.stem)
        targets = list(destinations.values()) if observation["destination"] == "Federation" else [destinations[observation["destination"]]]
        for target in targets:
            retain(root, {"schema":"portfolio-independent-research-work.v1","repository":"Footloose9/"+target,"external_repository":observation["external_repository"],"source_revision":observation["source_revision"],"observation_digest":path.stem,"required_checks":["source_inspection","novelty","rights","destination_verification"],"authority":"research-only","engineering_complete":False})
    for name in REPOS:
        repo = "footloose9/" + name
        try:
            meta = get(name)
            base = remote_head(repo, meta["default_branch"])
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
                    revision = remote_head(fork["full_name"], branch)
                    identity = (repo, fork["id"], base, revision)
                    if identity in compared:
                        continue
                    comparison = compare_git(repo, fork["full_name"], base, revision, store)
                    record = {"schema":"portfolio-ecosystem-comparison.v1","discovery":observation,"base":base,"revision":revision,**comparison,"authority":"observation-only"}
                    key = retain(root, record)
                    fork_work(record, key)
                except Exception as exc:
                    retain(root, {"schema":"portfolio-ecosystem-comparison-failure.v1","discovery":observation,"error_type":type(exc).__name__})
            parent = meta.get("parent")
            if not parent or parent.get("private"):
                continue
            revision = remote_head(parent["full_name"], parent["default_branch"])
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
