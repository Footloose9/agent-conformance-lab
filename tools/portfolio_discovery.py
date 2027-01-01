"""Read-only discovery of explicitly selected public portfolio issues."""
import hashlib
import json
import os
import subprocess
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


def public_git_reachable(repo):
    """Confirm that a deferred API observation still names a public Git repository."""
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        subprocess.run(
            ["git", "ls-remote", "--exit-code", f"https://github.com/{repo}.git", "HEAD"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
            env=env,
        )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return False
    return True


def rate_limited(error):
    detail = str(error).lower()
    return (
        getattr(error, "code", None) in (403, 429)
        or "rate limit" in detail
        or "too many requests" in detail
    )


def discover():
    rows = []
    deferred = []
    for repo in sorted(PORTFOLIO):
        try:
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
        except HTTPError as error:
            if not rate_limited(error):
                raise
            # A public API 403 can be a GitHub-side policy or quota response. Do
            # not defer an unknown/private repository merely because it returned 403.
            if getattr(error, "code", None) == 403 and not public_git_reachable(repo):
                raise
            deferred.append(repo)
    result = {"schema": "portfolio-discovery.v1", "work": rows}
    if deferred:
        result["observation_status"] = "degraded_rate_limited"
        result["deferred_repositories"] = deferred
    return result


if __name__ == "__main__":
    print(json.dumps(discover(), indent=2, sort_keys=True))
