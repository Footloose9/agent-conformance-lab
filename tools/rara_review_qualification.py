"""Qualify retained restoration proposals against current public source."""
import base64
import hashlib
import json
import subprocess
import tempfile
import sys
from pathlib import Path

# Each candidate is an independent qualification unit. A bounded subprocess
# prevents one unreachable repository or stalled Git transport from holding
# the federation fan-in indefinitely; the resulting timeout is retained as an
# unresolved observation and is eligible for incremental recovery later.
QUALIFICATION_SUBPROCESS_TIMEOUT = 120
from tools.integration_census import REPOS, get, pages, workflow_receipt
from tools.reconciliation_store import load_retained, retain

def qualification_key(work):
    coordinates = {
        "repository": work["repository"],
        "target_revision": work["target_revision"],
        "patch_digest": work["patch_digest"],
        "receipt_digest": work["receipt_digest"],
    }
    return hashlib.sha256(json.dumps(coordinates, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def cacheable(record):
    status = record.get("status")
    if status == "candidate_published":
        return record.get("native_ci_state") in {"completed_observed", "failure_observed"}
    if status == "qualification_error":
        # Preserve unchanged failures as unresolved observations. Do not
        # mistake a cached error for fulfillment, but do not repeatedly
        # re-exercise the same unchanged failure either.
        return bool(record.get("error_type"))
    return status in {"rediscover", "patch_conflict"}


def qualify(root, repository=None):
    root = Path(root)
    prior = {}
    prior_by_work_digest = {}
    for candidate in sorted(root.glob("*.json")):
        try:
            record = load_retained(root, candidate.stem)
        except Exception:
            continue
        if record.get("schema") == "portfolio-rara-qualification.v1" and cacheable(record):
            if record.get("qualification_key"):
                prior[record["qualification_key"]] = record
            # Older retained qualifications predate qualification_key. Their
            # work_digest is still an immutable content-addressed identity, so
            # terminal records can be reused without re-cloning the destination.
            if record.get("work_digest"):
                prior_by_work_digest[record["work_digest"]] = record
    root = Path(root)
    for path in sorted(root.glob("*.json")):
        work = load_retained(root, path.stem)
        if work.get("schema") != "portfolio-rara-review-work.v1":
            continue
        if repository is not None and work.get("repository") != repository:
            continue
        key = qualification_key(work)
        if key in prior or path.stem in prior_by_work_digest:
            continue
        result = {"schema": "portfolio-rara-qualification.v1", "work_digest": path.stem,
                  "qualification_key": key, "engineering_complete": False, "merge_authorized": False}
        try:
            repo = work["repository"]
            if repo not in {"footloose9/" + r for r in REPOS}:
                raise ValueError("outside portfolio")
            name = repo.split("/")[1]
            patch = load_retained(root, work["patch_digest"])
            receipt = load_retained(root, work["receipt_digest"])
            for record in (patch, receipt):
                if any(record[k] != work[k] for k in ("repository", "target_revision")):
                    raise ValueError("scope mismatch")
            if patch["schema"] != "portfolio-rara-patch.v1" or receipt["schema"] != "portfolio-rara-native-restoration.v1":
                raise ValueError("schema mismatch")
            if receipt["retained_patches"].get(work["artifact"]) != work["patch_digest"]:
                raise ValueError("receipt linkage mismatch")
            raw = base64.b64decode(patch["content"], validate=True)
            if hashlib.sha256(raw).hexdigest() != patch["sha256"] or receipt["artifacts"].get(work["artifact"]) != patch["sha256"]:
                raise ValueError("patch digest mismatch")
            meta = get(name)
            head = get(name + "/commits/" + meta["default_branch"])["sha"]
            if head != work["target_revision"]:
                result["status"] = "rediscover"
            else:
                with tempfile.TemporaryDirectory() as tmp:
                    clone = Path(tmp) / "repo"
                    subprocess.run(["git", "clone", "--filter=blob:none", "--depth=1", "--no-tags", "--no-checkout", "https://github.com/" + repo + ".git", str(clone)], check=True, timeout=QUALIFICATION_SUBPROCESS_TIMEOUT)
                    subprocess.run(["git", "-C", str(clone), "checkout", "--detach", head], check=True, timeout=QUALIFICATION_SUBPROCESS_TIMEOUT)
                    check = subprocess.run(["git", "-C", str(clone), "apply", "--check", "--index", "-"], input=raw, capture_output=True, timeout=QUALIFICATION_SUBPROCESS_TIMEOUT)
                    result["status"] = "patch_applicable" if check.returncode == 0 else "patch_conflict"
                    result["patch_check_exit"] = check.returncode
                    result["diagnostic_sha256"] = hashlib.sha256(check.stderr).hexdigest()
                    result["regression_verified"] = False
                    if check.returncode == 0:
                        applied = subprocess.run(["git", "-C", str(clone), "apply", "--index", "-"], input=raw, capture_output=True, timeout=QUALIFICATION_SUBPROCESS_TIMEOUT)
                        result["apply_exit"] = applied.returncode
                        if applied.returncode == 0:
                            tree = subprocess.check_output(["git", "-C", str(clone), "write-tree"], text=True, timeout=QUALIFICATION_SUBPROCESS_TIMEOUT).strip()
                            result["candidate_tree"] = tree
                            result["status"] = "candidate_materialized"
                            result["regression_dispatch"] = {
                                "repository": repo, "base": head, "tree": tree,
                                "patch_digest": work["patch_digest"],
                                "required": "destination_native_ci",
                                "authority": "review-only"}
                            result["regression_dispatch"]["review_branch"] = "rara/review-" + path.stem
                            result["regression_dispatch"]["work_digest"] = path.stem
                        else:
                            result["status"] = "patch_conflict"
                dispatch = result.get("regression_dispatch")
                if dispatch:
                    from urllib.parse import quote
                    try:
                        ref = get(name + "/git/ref/heads/" + quote(dispatch["review_branch"], safe="/"))
                        revision = ref["object"]["sha"]
                        commit = get(name + "/git/commits/" + revision)
                        if commit["tree"]["sha"] == dispatch["tree"] and [p["sha"] for p in commit["parents"]] == [head]:
                            result["published_candidate_revision"] = revision
                            result["status"] = "candidate_published"
                            runs = list(pages(name + "/actions/runs?head_sha=" + revision, "workflow_runs"))
                            result["native_ci"] = [workflow_receipt(name, run, get) for run in runs
                                if run.get("head_sha") == revision and
                                (run.get("repository") or {}).get("id") == meta["id"]]
                            result["native_ci_observed"] = True
                            result["native_ci_state"] = (
                                "failure_observed" if any(run.get("conclusion") in ("failure", "cancelled", "timed_out") for run in result["native_ci"])
                                else "completed_observed" if result["native_ci"] and all(run.get("status") == "completed" and run.get("jobs_complete") for run in result["native_ci"])
                                else "pending_or_missing")
                            result["destination_review"] = [
                                {"number": pr["number"], "head": revision, "base": pr["base"]["sha"], "draft": pr["draft"]}
                                for pr in pages(name + "/pulls?state=open")
                                if pr["head"]["sha"] == revision and pr["head"]["ref"] == dispatch["review_branch"]
                                and (pr["head"].get("repo") or {}).get("id") == meta["id"]
                                and pr["base"]["ref"] == meta["default_branch"]]
                            result["regression_verified"] = False
                        else:
                            result["status"] = "review_branch_conflict"
                    except Exception as exc:
                        result["publication_observation_error"] = type(exc).__name__
                if get(name + "/commits/" + meta["default_branch"])["sha"] != head:
                    result["status"] = "rediscover"
        except Exception as exc:
            result["status"] = "qualification_error"
            result["error_type"] = type(exc).__name__
        qualification_digest = retain(root, result)
        if cacheable(result):
            prior[key] = result
        if result["status"] == "candidate_materialized" and result.get("regression_dispatch"):
            retain(root, {"schema": "portfolio-rara-publication-work.v1",
                "qualification_digest": qualification_digest,
                "work_digest": path.stem,
                "dispatch": result["regression_dispatch"],
                "required_authority": "destination_repository_write",
                "publication_mode": "non_force_review_branch",
                "merge_authorized": False})

if __name__ == "__main__":
    qualify(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
