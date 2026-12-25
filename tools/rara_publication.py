"""Publish qualified RaRa candidates using an incumbent authorized Git transport."""
import base64
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from tools.integration_census import REPOS
from tools.reconciliation_store import load_retained, retain

def publish(root, digest):
    work = load_retained(root, digest)
    if work["schema"] != "portfolio-rara-publication-work.v1":
        raise ValueError("unexpected publication work")
    d = work["dispatch"]
    q = load_retained(root, work["qualification_digest"])
    review = load_retained(root, work["work_digest"])
    patch = load_retained(root, d["patch_digest"])
    if q["schema"] != "portfolio-rara-qualification.v1" or q["status"] != "candidate_materialized" or q["regression_dispatch"] != d or q["work_digest"] != work["work_digest"]:
        raise ValueError("qualification mismatch")
    if review["patch_digest"] != d["patch_digest"] or review["repository"] != d["repository"] or review["target_revision"] != d["base"]:
        raise ValueError("review scope mismatch")
    if patch["repository"] != d["repository"] or patch["target_revision"] != d["base"]:
        raise ValueError("patch scope mismatch")
    if d["repository"] not in {"footloose9/" + r for r in REPOS} or d["review_branch"] != "rara/review-" + work["work_digest"]:
        raise ValueError("publication scope mismatch")
    if not all(re.fullmatch("[0-9a-f]{40}", d[k]) for k in ("base", "tree")):
        raise ValueError("invalid Git identity")
    raw = base64.b64decode(patch["content"], validate=True)
    if hashlib.sha256(raw).hexdigest() != patch["sha256"]:
        raise ValueError("patch integrity mismatch")
    receipt = {"schema": "portfolio-rara-publication-receipt.v1", "publication_work": digest,
               "dispatch": d, "merge_authorized": False}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            url = "https://github.com/" + d["repository"] + ".git"
            subprocess.run(["git", "clone", "--no-tags", "--no-checkout", url, str(repo)], check=True)
            def git(*args, **kwargs):
                return subprocess.check_output(["git", "-C", str(repo), *args], **kwargs).decode().strip()
            def current():
                return git("ls-remote", "origin", "HEAD").split()[0]
            observed = current()
            if observed != d["base"]:
                receipt.update(status="rediscovery_required", observed_head=observed, reason="stale_baseline")
                return retain(root, receipt)
            git("checkout", "--detach", d["base"])
            git("apply", "--index", "-", input=raw)
            if git("write-tree") != d["tree"]:
                raise ValueError("candidate tree mismatch")
            ref = "refs/heads/" + d["review_branch"]
            existing = git("ls-remote", "origin", ref)
            if existing:
                revision = existing.split()[0]
                git("fetch", "origin", ref)
                if git("show", "-s", "--format=%T %P", revision) != d["tree"] + " " + d["base"]:
                    raise ValueError("existing review branch conflict")
            else:
                revision = git("-c", "user.name=RaRa", "-c", "user.email=rara@users.noreply.github.com",
                               "commit-tree", d["tree"], "-p", d["base"], "-m", "RaRa restoration review " + digest)
                observed = current()
                if observed != d["base"]:
                    receipt.update(status="rediscovery_required", observed_head=observed, reason="baseline_changed")
                    return retain(root, receipt)
                git("push", "--force-with-lease=" + ref + ":", "origin", revision + ":" + ref)
            if git("ls-remote", "origin", ref).split()[0] != revision:
                raise ValueError("publication readback mismatch")
            receipt.update(status="published", revision=revision)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        receipt.update(status="publication_failed", error_type=type(exc).__name__)
    return retain(root, receipt)

def open_review(root, receipt_digest):
    receipt = load_retained(root, receipt_digest)
    if receipt.get("schema") != "portfolio-rara-publication-receipt.v1" or receipt.get("status") != "published":
        raise ValueError("publication not established")
    d = receipt["dispatch"]
    repo, branch, revision = d["repository"], d["review_branch"], receipt["revision"]
    if repo not in {"footloose9/" + r for r in REPOS} or branch != "rara/review-" + d["work_digest"]:
        raise ValueError("review scope mismatch")
    if os.environ.get("RARA_PUBLICATION_REPOSITORY", "").lower() != repo:
        raise ValueError("destination authority not selected")
    import json
    def gh(*args):
        return subprocess.check_output(["gh", *args], text=True).strip()
    meta = json.loads(gh("api", "repos/" + repo))
    base = meta["default_branch"]
    def head(ref):
        return json.loads(gh("api", "repos/" + repo + "/git/ref/heads/" + ref))["object"]["sha"]
    history = json.loads(gh("pr", "list", "--repo", repo, "--head", branch, "--base", base,
                            "--state", "merged", "--json", "number,headRefOid,mergeCommit,url,isCrossRepository"))
    for row in history:
        if not row["isCrossRepository"] and row["headRefOid"] == revision and row.get("mergeCommit"):
            return retain(root, {"schema": "portfolio-rara-review-receipt.v1",
                                 "publication_receipt": receipt_digest, "repository": repo,
                                 "revision": revision, "review": row, "status": "merged_observed",
                                 "merge_authorized": False, "engineering_complete": False})
    if head(base) != d["base"] or head(branch) != revision:
        raise ValueError("review revision changed")
    existing = json.loads(gh("pr", "list", "--repo", repo, "--head", branch, "--base", base,
                             "--state", "open", "--json", "number,headRefOid,baseRefOid,url"))
    if not existing:
        gh("pr", "create", "--repo", repo, "--head", branch, "--base", base, "--draft",
           "--title", "RaRa restoration review " + d["work_digest"][:12],
           "--body", "Publication receipt: " + receipt_digest + "\\nExact candidate: " + revision +
           "\\nRegression and adversarial review required. No merge authorization.")
        existing = json.loads(gh("pr", "list", "--repo", repo, "--head", branch, "--base", base,
                                 "--state", "open", "--json", "number,headRefOid,baseRefOid,url"))
    if len(existing) != 1 or existing[0]["headRefOid"] != revision or existing[0]["baseRefOid"] != d["base"]:
        raise ValueError("review readback mismatch")
    return retain(root, {"schema": "portfolio-rara-review-receipt.v1", "publication_receipt": receipt_digest,
                         "repository": repo, "revision": revision, "review": existing[0], "merge_authorized": False})

def consume(root):
    root = Path(root)
    records = [(p.stem, load_retained(root, p.stem)) for p in sorted(root.glob("*.json"))]
    published = {v["publication_work"] for _, v in records
                 if v.get("schema") == "portfolio-rara-publication-receipt.v1" and v.get("status") in ("published", "rediscovery_required")}
    for digest, value in records:
        if value.get("schema") == "portfolio-rara-publication-work.v1" and digest not in published:
            if os.environ.get("RARA_PUBLICATION_REPOSITORY") and value["dispatch"]["repository"] != os.environ["RARA_PUBLICATION_REPOSITORY"].lower():
                continue
            try:
                print(publish(root, digest))
            except Exception as exc:
                retain(root, {"schema": "portfolio-rara-publication-receipt.v1",
                    "publication_work": digest, "status": "publication_failed",
                    "error_type": type(exc).__name__, "merge_authorized": False})

def consume_reviews(root):
    root = Path(root)
    for p in sorted(root.glob("*.json")):
        record = load_retained(root, p.stem)
        if record.get("schema") != "portfolio-rara-publication-receipt.v1" or record.get("status") != "published":
            continue
        if record["dispatch"]["repository"] != os.environ.get("RARA_PUBLICATION_REPOSITORY", "").lower():
            continue
        try:
            print(open_review(root, p.stem))
        except Exception as exc:
            retain(root, {"schema": "portfolio-rara-review-failure.v1", "publication_receipt": p.stem,
                          "error_type": type(exc).__name__, "merge_authorized": False})

if __name__ == "__main__":
    if len(sys.argv) == 2:
        consume(sys.argv[1])
        consume_reviews(sys.argv[1])
    else:
        print(publish(*sys.argv[1:]))
