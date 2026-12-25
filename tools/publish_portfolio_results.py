"""Publish ledger receipts to issues in the executing repository only."""
import hashlib
import json
import os
import re
from pathlib import Path
from urllib.request import Request, urlopen

def main():
    repo = os.environ["GITHUB_REPOSITORY"].lower()
    token = os.environ["GITHUB_TOKEN"]
    root = Path("provider/portfolio-ledger")
    def request(path, body=None):
        req = Request("https://api.github.com/repos/" + repo + path,
                      data=None if body is None else json.dumps(body).encode(),
                      headers={"Authorization": "Bearer " + token,
                               "Accept": "application/vnd.github+json",
                               "Content-Type": "application/json"})
        with urlopen(req, timeout=30) as response:
            return json.load(response)
    receipts = []
    for route in json.loads((root / "routes.json").read_text())["routes"]:
        if route["repository"] != repo:
            continue
        key, issue = route["review_key"], route["issue"]
        if not re.fullmatch(r"[0-9a-f]{64}", key) or type(issue) is not int or issue <= 0:
            raise ValueError("invalid route")
        raw = (root / "results" / (key + ".json")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != route["result_sha256"]:
            raise ValueError("result mismatch")
        result = json.loads(raw)
        if result.get("status") != "completed" or result.get("review_key") != key:
            raise ValueError("invalid result")
        marker = "<!-- portfolio-review:" + key + " -->"
        endpoint = "/issues/" + str(issue) + "/comments"
        page = 1
        found = None
        while True:
            comments = request(endpoint + "?per_page=100&page=" + str(page))
            found = next((c for c in comments if marker in c.get("body", "") and c.get("user", {}).get("login") == "github-actions[bot]"), None)
            if found:
                break
            if len(comments) < 100:
                break
            page += 1
        disposition = "existing" if found else "published"
        if not found:
            url = "https://github.com/Footloose9/agent-conformance-lab/blob/" + os.environ["PROVIDER_SHA"] + "/portfolio-ledger/results/" + key + ".json"
            found = request(endpoint, {"body": marker + "\nCompleted advisory inference: " + url + "\n\nIndependent engineering verification required. Token usage: " + json.dumps(result["usage"])})
        observed = request("/issues/comments/" + str(found["id"]))
        if marker not in observed.get("body", "") or observed.get("user", {}).get("login") != "github-actions[bot]" or observed.get("issue_url") != "https://api.github.com/repos/" + repo + "/issues/" + str(issue):
            # GitHub may preserve repository name casing in issue_url.
            if marker not in observed.get("body", "") or observed.get("user", {}).get("login") != "github-actions[bot]" or observed.get("issue_url", "").lower() != "https://api.github.com/repos/" + repo + "/issues/" + str(issue):
                raise ValueError("comment readback mismatch")
        receipts.append({"review_key":key,"issue":issue,"result_sha256":route["result_sha256"],"comment_id":observed["id"],"url":observed["html_url"],"disposition":disposition})
    Path(os.environ.get("PORTFOLIO_ADVISORY_RECEIPTS","advisory-receipts.json")).write_text(json.dumps({"schema":"portfolio-advisory-effects.v1","repository":repo,"ledger_revision":os.environ["PROVIDER_SHA"],"receipts":receipts},sort_keys=True)+"\n")
if __name__ == "__main__":
    main()
