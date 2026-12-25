"""Destination-scoped publication of retained upstream merge candidates."""
import base64
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from tools.integration_census import REPOS
from tools.reconciliation_store import load_retained, retain

def publish(root, key):
    work = load_retained(root, key)
    repo = work["repository"]
    base, source, tree = (work[k] for k in ("target_revision", "source_revision", "tree"))
    if repo not in {"footloose9/" + r for r in REPOS} or repo != os.environ.get("RARA_PUBLICATION_REPOSITORY", "").lower():
        raise ValueError("destination scope")
    if not all(re.fullmatch("[0-9a-f]{40}", x) for x in (base, source, tree)):
        raise ValueError("invalid revision")
    trial = load_retained(root, work["receipt_digest"])
    patch = load_retained(root, work["patch_digest"])
    if trial["status"] != "clean" or (trial["repository"], trial["base"], trial["revision"], trial["tree"]) != (repo, base, source, tree):
        raise ValueError("trial mismatch")
    upstream = trial["upstream"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", upstream):
        raise ValueError("upstream scope")
    raw = base64.b64decode(patch["content"], validate=True)
    if hashlib.sha256(raw).hexdigest() != patch["sha256"] or (patch["repository"], patch["target_revision"], patch["source_revision"]) != (repo, base, source):
        raise ValueError("patch mismatch")
    ref = "refs/heads/rara/upstream-" + key
    receipt = {"schema":"portfolio-upstream-publication.v1","work":key,"repository":repo,"ref":ref}
    with tempfile.TemporaryDirectory() as tmp:
        def git(*args, **kw):
            return subprocess.check_output(["git","-C",tmp,*args], **kw).decode().strip()
        git("init")
        git("remote","add","origin","https://github.com/"+repo+".git")
        def current():
            return git("ls-remote","origin","HEAD").split()[0]
        observed = current()
        if observed != base:
            return retain(root, dict(receipt,status="rediscovery_required",observed_head=observed))
        git("fetch","--no-tags","origin",base)
        git("fetch","--no-tags","https://github.com/"+upstream+".git",source)
        git("read-tree",base)
        if raw:
            git("apply","--cached","-",input=raw)
        if git("write-tree") != tree:
            raise ValueError("tree mismatch")
        existing = git("ls-remote","origin",ref)
        if existing:
            revision = existing.split()[0]
            git("fetch","origin",ref)
            if git("show","-s","--format=%T %P",revision) != tree+" "+base+" "+source:
                raise ValueError("existing branch mismatch")
        else:
            revision = git("-c","user.name=RaRa","-c","user.email=rara@example.invalid","commit-tree",tree,"-p",base,"-p",source,"-m","Assimilate upstream "+source)
            observed = current()
            if observed != base:
                return retain(root, dict(receipt,status="rediscovery_required",observed_head=observed))
            git("push","--force-with-lease="+ref+":","origin",revision+":"+ref)
        if git("ls-remote","origin",ref).split()[0] != revision:
            raise ValueError("readback mismatch")
        observed = current()
        return retain(root,dict(receipt,status="published" if observed == base else "rediscovery_required",revision=revision,base=base,source=source,tree=tree,observed_head=observed))

def open_review(root, key):
    receipt = load_retained(root, key)
    repo = receipt["repository"]
    if repo != os.environ.get("RARA_PUBLICATION_REPOSITORY", "").lower():
        raise ValueError("destination scope")
    def gh(*args):
        return subprocess.check_output(["gh", *args], text=True)
    meta = json.loads(gh("api", "repos/"+repo))
    base_ref = meta["default_branch"]
    head_ref = receipt["ref"].removeprefix("refs/heads/")
    base = json.loads(gh("api", "repos/"+repo+"/commits/"+base_ref))["sha"]
    # A merged candidate must never be reopened merely because main advanced.
    history = json.loads(gh("pr","list","--repo",repo,"--head",head_ref,"--base",base_ref,"--state","merged","--json","number,headRefOid,mergeCommit,url,isCrossRepository"))
    for row in history:
        if not row["isCrossRepository"] and row["headRefOid"] == receipt["revision"] and row.get("mergeCommit"):
            return retain(root, {"schema":"portfolio-upstream-review-receipt.v1","publication":key,"status":"merged_observed","repository":repo,"review":row,"engineering_complete":False})
    head = json.loads(gh("api", "repos/"+repo+"/git/ref/heads/"+head_ref))["object"]["sha"]
    if base != receipt["base"] or head != receipt["revision"]:
        return retain(root, {"schema":"portfolio-upstream-review-receipt.v1","publication":key,"status":"rediscovery_required","observed_base":base,"observed_head":head})
    def matching():
        return json.loads(gh("pr","list","--repo",repo,"--head",head_ref,"--base",base_ref,"--state","open","--json","number,headRefOid,baseRefOid,url,isCrossRepository"))
    rows = matching()
    if not rows:
        gh("pr","create","--repo",repo,"--head",head_ref,"--base",base_ref,"--draft","--title","Assimilate upstream "+receipt["source"][:12],"--body","Revision-bound RaRa upstream candidate. Native regression and diff review required.")
        rows = matching()
    if len(rows)!=1 or rows[0]["isCrossRepository"] or rows[0]["headRefOid"]!=head or rows[0]["baseRefOid"]!=base:
        raise ValueError("review identity mismatch")
    return retain(root, {"schema":"portfolio-upstream-review-receipt.v1","publication":key,"status":"review_open","repository":repo,"review":rows[0]})

def consume(root):
    records = [(p.stem,load_retained(root,p.stem)) for p in Path(root).glob("*.json")]
    done = {v["work"] for _,v in records if v.get("schema")=="portfolio-upstream-publication.v1" and v.get("status") in ("published","rediscovery_required")}
    for key,v in records:
        if v.get("schema")!="portfolio-upstream-review-work.v1" or key in done or v["repository"]!=os.environ.get("RARA_PUBLICATION_REPOSITORY","").lower():
            continue
        try:
            print(publish(root,key))
        except Exception as exc:
            retain(root,{"schema":"portfolio-upstream-publication.v1","work":key,"status":"failed","error_type":type(exc).__name__})

    # A retained review receipt is not proof that the PR is still open.
    # Reconcile each published candidate against its current native state.
    for p in list(Path(root).glob("*.json")):
        v = load_retained(root,p.stem)
        if v.get("schema") == "portfolio-upstream-publication.v1" and v.get("status") == "published" and v["repository"] == os.environ.get("RARA_PUBLICATION_REPOSITORY","").lower():
            try:
                open_review(root,p.stem)
            except Exception as exc:
                retain(root,{"schema":"portfolio-upstream-review-receipt.v1","publication":p.stem,"status":"failed","error_type":type(exc).__name__})

if __name__ == "__main__":
    import sys
    consume(sys.argv[1])
