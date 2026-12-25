"""Read-only discovery of explicitly selected public portfolio issues."""
import hashlib
import json
import os
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from portfolio_request import PORTFOLIO

def get(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "portfolio-discovery"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    req = Request("https://api.github.com/" + path, headers=headers)
    try:
        with urlopen(req, timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        if "Authorization" not in headers or exc.code not in (401, 403, 404):
            raise
        # A quota or throttling response is not an authentication failure.
        if exc.code == 403 and (exc.headers.get("X-RateLimit-Remaining") == "0"
                                or exc.headers.get("Retry-After") is not None):
            raise
        headers.pop("Authorization")
        with urlopen(Request("https://api.github.com/" + path, headers=headers), timeout=30) as response:
            return json.load(response)

def discover():
    rows = []
    for repo in sorted(PORTFOLIO):
        meta = get("repos/" + repo)
        if meta.get("private") is not False or meta.get("visibility") != "public":
            raise ValueError("repository not public: " + repo)
        head = get("repos/" + repo + "/commits/" + meta["default_branch"])["sha"]
        page = 1
        while True:
            issues = get("repos/" + repo + "/issues?state=open&labels=federation-ready&per_page=100&page=" + str(page))
            for issue in issues:
                if "pull_request" in issue:
                    continue
                body = issue.get("body") or ""
                identity = {"repository": repo, "issue": issue["number"], "source_head": head,
                            "issue_body_sha256": hashlib.sha256(body.encode()).hexdigest()}
                key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
                rows.append({**identity, "work_key": key, "title": issue["title"], "authority": "proposal"})
            if len(issues) < 100:
                break
            page += 1
    return {"schema": "portfolio-discovery.v1", "work": rows}

if __name__ == "__main__":
    print(json.dumps(discover(), indent=2, sort_keys=True))
