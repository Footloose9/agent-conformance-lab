"""Public Integrity authenticated workflow completion ingress (WSGI).
Deployment supplies a central installation token provider; never distribute the app key.
"""
import hashlib
import hmac
import json
import sqlite3
import os
import re
import urllib.request

DESTINATIONS = {"footloose9/acpx", "footloose9/hyperfabric-evolution",
                "footloose9/pro-se-legal-assistant", "footloose9/scientia-universalis",
                "footloose9/clawmas-repository-archaeologist"}
CENTRAL = "Footloose9/agent-conformance-lab"
INGRESS_SCHEMA = "portfolio-event-ingress.v1"
INGRESS_AUTHORITY = "authenticated-public-integrity-ingress"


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
        or run.get("status") != "completed"):
        return None
    rid, attempt, head = run["id"], run["run_attempt"], run["head_sha"]
    if type(rid) is not int or rid <= 0 or type(attempt) is not int or attempt <= 0 or not re.fullmatch("[0-9a-f]{40}", head):
        raise ValueError("invalid execution identity")
    identity = hashlib.sha256(f"{repo}:{rid}:{attempt}:{head}".encode()).hexdigest()
    return {"repository": repo, "run": rid, "attempt": attempt, "head": head, "identity": identity, "conclusion": run.get("conclusion")}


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


def validate_ingress_evidence(record, evidence, evidence_ref):
    """Require the exact central proof before resolving an unknown delivery."""
    if evidence.get("schema") != INGRESS_SCHEMA:
        raise ValueError("unexpected ingress schema")
    if evidence.get("authority") != INGRESS_AUTHORITY:
        raise ValueError("untrusted ingress authority")
    source = evidence.get("source_event")
    metadata = evidence.get("run_metadata")
    if not isinstance(source, dict) or not isinstance(metadata, dict):
        raise ValueError("ingress evidence is incomplete")
    for field in ("repository", "run", "attempt", "head", "identity", "conclusion"):
        if source.get(field) != record.get(field):
            raise ValueError(f"ingress source mismatch: {field}")
    if source.get("repository", "").casefold() != record["repository"].casefold():
        raise ValueError("ingress repository mismatch")
    if (
        metadata.get("id") != record["run"]
        or metadata.get("run_attempt") != record["attempt"]
        or metadata.get("head_sha") != record["head"]
        or metadata.get("head_branch") != "main"
        or metadata.get("status") != "completed"
        or metadata.get("path") != ".github/workflows/portfolio-publication.yml"
        or metadata.get("head_repository", {}).get("full_name", "").casefold()
        != record["repository"].casefold()
        or metadata.get("conclusion") != record.get("conclusion")
    ):
        raise ValueError("ingress run metadata does not match the admitted record")
    dispatch_id = evidence.get("dispatch_id")
    if not isinstance(dispatch_id, str) or not re.fullmatch("[0-9a-f]{64}", dispatch_id):
        raise ValueError("ingress dispatch identity is invalid")
    expected_prefix = f"refs/heads/evidence/event-ingress/{record['identity']}/"
    if (
        not isinstance(evidence_ref, str)
        or not evidence_ref.startswith(expected_prefix)
        or not re.fullmatch(expected_prefix + r"[0-9a-f]{64}", evidence_ref)
    ):
        raise ValueError("ingress evidence ref is not identity-bound")
    return True


class Inbox:
    """Persistent admission with a fail-closed ambiguous-delivery hold."""

    def __init__(self, path):
        self.path = path
        with sqlite3.connect(path) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS events ("
                "identity TEXT PRIMARY KEY, payload TEXT NOT NULL, "
                "state TEXT NOT NULL DEFAULT 'pending', last_error TEXT, "
                "resolution_ref TEXT)"
            )
            for column, definition in (
                ("last_error", "TEXT"),
                ("resolution_ref", "TEXT"),
            ):
                try:
                    db.execute(f"ALTER TABLE events ADD COLUMN {column} {definition}")
                except sqlite3.OperationalError as error:
                    if "duplicate column name" not in str(error).lower():
                        raise
            # A process interruption after claim but before the acknowledgement
            # is also ambiguous. Hold it rather than silently replaying it.
            db.execute(
                "UPDATE events SET state='delivery_unknown', "
                "last_error=COALESCE(last_error, ?) "
                "WHERE state='dispatch_started'",
                ("consumer interruption during delivery",),
            )

    def admit(self, record):
        payload = json.dumps(record, sort_keys=True, separators=(",", ":"))
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT OR IGNORE INTO events(identity,payload) VALUES (?,?)",
                (record["identity"], payload),
            )
            existing = db.execute(
                "SELECT payload FROM events WHERE identity=?",
                (record["identity"],),
            ).fetchone()
            if existing[0] != payload:
                raise ValueError("conflicting semantic event")

    def pending(self):
        with sqlite3.connect(self.path) as db:
            return [
                json.loads(row[0])
                for row in db.execute(
                    "SELECT payload FROM events WHERE state='pending' ORDER BY identity"
                )
            ]

    def claim_pending(self):
        """Atomically move one pending event into the non-replayable delivery hold."""
        with sqlite3.connect(self.path) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT identity, payload FROM events "
                "WHERE state='pending' ORDER BY identity LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            db.execute(
                "UPDATE events SET state='dispatch_started', last_error=NULL, "
                "resolution_ref=NULL WHERE identity=? AND state='pending'",
                (row[0],),
            )
            return json.loads(row[1])

    def accepted(self, identity):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "UPDATE events SET state='dispatch_accepted', "
                "last_error=NULL, resolution_ref=NULL "
                "WHERE identity=? AND state='dispatch_started'",
                (identity,),
            )

    def uncertain(self, identity, error):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "UPDATE events SET state='delivery_unknown', last_error=?, "
                "resolution_ref=NULL WHERE identity=? AND state='dispatch_started'",
                (error[:1000], identity),
            )

    def unknown(self):
        with sqlite3.connect(self.path) as db:
            return [
                {
                    "identity": row[0],
                    "payload": json.loads(row[1]),
                    "state": row[2],
                    "last_error": row[3],
                    "resolution_ref": row[4],
                }
                for row in db.execute(
                    "SELECT identity, payload, state, last_error, resolution_ref "
                    "FROM events WHERE state='delivery_unknown' ORDER BY identity"
                )
            ]

    def accept_reconciled(self, identity, evidence, evidence_ref):
        """Resolve only from exact identity-bound central ingress proof."""
        with sqlite3.connect(self.path) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT payload, state FROM events WHERE identity=?",
                (identity,),
            ).fetchone()
            if row is None:
                raise KeyError(f"unknown event identity: {identity}")
            if row[1] != "delivery_unknown":
                raise ValueError("only delivery_unknown records may be reconciled")
            record = json.loads(row[0])
            validate_ingress_evidence(record, evidence, evidence_ref)
            db.execute(
                "UPDATE events SET state='dispatch_accepted', last_error=NULL, "
                "resolution_ref=? WHERE identity=? AND state='delivery_unknown'",
                (evidence_ref, identity),
            )


def durable_app(secret, inbox):
    return make_app(secret, lambda: None, lambda record, _: inbox.admit(record))


def drain(inbox, token_provider, deliver=dispatch):
    """Deliver each admission once; ambiguous results enter a durable hold."""
    while True:
        record = inbox.claim_pending()
        if record is None:
            return
        try:
            deliver(record, token_provider())
        except Exception as error:
            # The external effect may have committed even when the reply was
            # lost. Never retry this identity without explicit reconciliation.
            inbox.uncertain(record["identity"], f"{type(error).__name__}: {error}")
            raise
        inbox.accepted(record["identity"])


def installation_token():
    """Mint a short-lived central-only token using deployed App credentials."""
    import time
    import jwt
    now = int(time.time())
    assertion = jwt.encode({"iat": now-60, "exp": now+540,
                            "iss": os.environ["PUBLIC_INTEGRITY_APP_ID"]},
                           os.environ["PUBLIC_INTEGRITY_APP_PRIVATE_KEY"], algorithm="RS256")
    headers = {"Authorization": "Bearer "+assertion, "Accept":"application/vnd.github+json",
               "X-GitHub-Api-Version":"2022-11-28", "User-Agent":"public-integrity"}
    with urllib.request.urlopen(urllib.request.Request(
            f"https://api.github.com/repos/{CENTRAL}/installation", headers=headers), timeout=20) as response:
        installation = json.load(response)["id"]
    request = urllib.request.Request(
        f"https://api.github.com/app/installations/{installation}/access_tokens",
        data=json.dumps({"repositories":["agent-conformance-lab"],"permissions":{"contents":"write"}}).encode(),
        headers=dict(headers, **{"Content-Type":"application/json"}), method="POST")
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)["token"]


def serve():
    """Single durable consumer, awakened by admission or process recovery."""
    import threading
    from wsgiref.simple_server import make_server
    inbox = Inbox(os.environ["PUBLIC_INTEGRITY_INBOX"])
    secret = os.environ["PUBLIC_INTEGRITY_WEBHOOK_SECRET"].encode()
    wake = threading.Event()
    def admit(record, _):
        inbox.admit(record)
        wake.set()
    def consumer():
        while True:
            wake.wait()
            wake.clear()
            try:
                drain(inbox, installation_token)
            except Exception:
                # The Inbox has durably held the ambiguous identity. Do not
                # wake a blind retry loop.
                continue
    threading.Thread(target=consumer, daemon=True).start()
    wake.set()
    with make_server("0.0.0.0", int(os.environ.get("PORT", "8080")),
                     make_app(secret, lambda: None, admit)) as server:
        server.serve_forever()


if __name__ == "__main__":
    serve()
