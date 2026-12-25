"""Public Integrity authenticated workflow completion ingress (WSGI).
Deployment supplies a central installation token provider; never distribute the app key.
"""
import hashlib
import hmac
import json
import os
import re
import urllib.request

DESTINATIONS = {"footloose9/acpx", "footloose9/hyperfabric-evolution",
                "footloose9/pro-se-legal-assistant", "footloose9/scientia-universalis"}
CENTRAL = "Footloose9/agent-conformance-lab"

def completion(body, signature, event, secret):
    expected = "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise PermissionError("invalid signature")
    if event != "workflow_run":
        return None
    payload = json.loads(body)
    if payload.get("action") != "completed":
        return None
    repo = payload["repository"]["full_name"].casefold()
    run = payload["workflow_run"]
    if (repo not in DESTINATIONS or run.get("head_branch") != "main"
        or run.get("head_repository", {}).get("full_name", "").casefold() != repo
        or run.get("path") != ".github/workflows/portfolio-publication.yml"
        or run.get("conclusion") != "success"):
        return None
    rid, attempt, head = run["id"], run["run_attempt"], run["head_sha"]
    if type(rid) is not int or rid <= 0 or type(attempt) is not int or attempt <= 0 or not re.fullmatch("[0-9a-f]{40}", head):
        raise ValueError("invalid execution identity")
    identity = hashlib.sha256(f"{repo}:{rid}:{attempt}:{head}".encode()).hexdigest()
    return {"repository": repo, "run": rid, "attempt": attempt, "head": head, "identity": identity}

def dispatch(record, token):
    request = urllib.request.Request(
        f"https://api.github.com/repos/{CENTRAL}/dispatches",
        data=json.dumps({"event_type": "portfolio-destination-completed", "client_payload": record}).encode(),
        headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json", "X-GitHub-Api-Version": "2022-11-28",
                 "User-Agent": "public-integrity"}, method="POST")
    with urllib.request.urlopen(request, timeout=20) as response:
        if response.status != 204:
            raise RuntimeError("dispatch not accepted")

def make_app(secret, token_provider, deliver=dispatch):
    if not secret:
        raise ValueError("webhook secret required")
    def app(environ, start_response):
        status = "204 No Content"
        try:
            if environ.get("REQUEST_METHOD") != "POST" or environ.get("PATH_INFO") != "/github/webhook":
                status = "404 Not Found"
            else:
                length = int(environ.get("CONTENT_LENGTH") or 0)
                if not 0 < length <= 25 * 1024 * 1024:
                    raise ValueError("invalid body length")
                body = environ["wsgi.input"].read(length)
                if len(body) != length:
                    raise ValueError("truncated body")
                record = completion(body, environ.get("HTTP_X_HUB_SIGNATURE_256", ""),
                                    environ.get("HTTP_X_GITHUB_EVENT", ""), secret)
                if record:
                    deliver(record, token_provider())
        except PermissionError:
            status = "401 Unauthorized"
        except (ValueError, KeyError, TypeError):
            status = "400 Bad Request"
        except Exception:
            status = "503 Service Unavailable"
        start_response(status, [("Content-Length", "0")])
        return [b""]
    return app
