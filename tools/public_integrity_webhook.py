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
from contextlib import contextmanager
from pathlib import Path

INGRESS_SCHEMA = "portfolio-event-ingress.v1"
INGRESS_AUTHORITY = "authenticated-public-integrity-ingress"
_LOCAL_MANIFEST = Path(__file__).resolve().parent.parent / "registry" / "federation-manifest-v1.json"
FEDERATION_MANIFEST_URL = os.environ.get(
    "PUBLIC_INTEGRITY_FEDERATION_MANIFEST_URL",
    str(_LOCAL_MANIFEST)
    if _LOCAL_MANIFEST.exists()
    else "https://raw.githubusercontent.com/Footloose9/agent-conformance-lab/main/registry/federation-manifest-v1.json",
)


def load_federation_manifest(source=FEDERATION_MANIFEST_URL):
    """Load and validate the current federation manifest."""
    if source.startswith("file://"):
        manifest = json.loads(Path(source[7:]).read_text(encoding="utf-8"))
    elif Path(source).exists():
        manifest = json.loads(Path(source).read_text(encoding="utf-8"))
    else:
        with urllib.request.urlopen(source, timeout=20) as response:
            manifest = json.load(response)
    if manifest.get("schema_version") != "public-integrity.federation-manifest.v1":
        raise ValueError("unexpected federation manifest schema")
    if not isinstance(manifest.get("owner"), str) or not manifest["owner"]:
        raise ValueError("federation manifest owner is missing")
    rows = manifest.get("active_repositories")
    if not isinstance(rows, list) or not rows:
        raise ValueError("federation manifest has no active repositories")
    if any(not isinstance(row, dict) or not isinstance(row.get("repository"), str) for row in rows):
        raise ValueError("federation manifest contains an invalid repository record")
    return manifest


def federation_control_plane(manifest):
    control_plane = manifest.get("control_plane")
    central = control_plane.get("repository") if isinstance(control_plane, dict) else None
    repositories = {row["repository"].casefold() for row in manifest["active_repositories"]}
    if not isinstance(central, str) or central.casefold() not in repositories:
        raise ValueError("control-plane repository is absent from federation manifest")
    return central


def load_federation_destinations(source=FEDERATION_MANIFEST_URL):
    """Load the current managed scope from the central manifest and fail closed."""
    manifest = load_federation_manifest(source)
    central = federation_control_plane(manifest)
    repositories = {row["repository"].casefold() for row in manifest["active_repositories"]}
    return repositories - {central.casefold()}


def completion(body, signature, event, secret, destinations=None):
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
    allowed_destinations = load_federation_destinations() if destinations is None else destinations
    if (repo not in allowed_destinations or run.get("head_branch") != "main"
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
        f"https://api.github.com/repos/{federation_control_plane(load_federation_manifest())}/dispatches",
        data=json.dumps({"event_type": "portfolio-destination-completed", "client_payload": record}).encode(),
        headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json", "X-GitHub-Api-Version": "2022-11-28",
                 "User-Agent": "public-integrity"}, method="POST")
    with urllib.request.urlopen(request, timeout=20) as response:
        if response.status != 204:
            raise RuntimeError("dispatch not accepted")


def make_app(secret, token_provider, deliver=dispatch, destinations_provider=load_federation_destinations):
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
                                    environ.get("HTTP_X_GITHUB_EVENT", ""), secret,
                                    destinations_provider())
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


@contextmanager
def database(path):
    connection = sqlite3.connect(path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


class Inbox:
    """Persistent admission with a fail-closed ambiguous-delivery hold."""

    def __init__(self, path):
        self.path = path
        with database(path) as db:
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
        with database(self.path) as db:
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
        with database(self.path) as db:
            return [
                json.loads(row[0])
                for row in db.execute(
                    "SELECT payload FROM events WHERE state='pending' ORDER BY identity"
                )
            ]

    def claim_pending(self):
        """Atomically move one pending event into the non-replayable delivery hold."""
        with database(self.path) as db:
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
        with database(self.path) as db:
            db.execute(
                "UPDATE events SET state='dispatch_accepted', "
                "last_error=NULL, resolution_ref=NULL "
                "WHERE identity=? AND state='dispatch_started'",
                (identity,),
            )

    def uncertain(self, identity, error):
        with database(self.path) as db:
            db.execute(
                "UPDATE events SET state='delivery_unknown', last_error=?, "
                "resolution_ref=NULL WHERE identity=? AND state='dispatch_started'",
                (error[:1000], identity),
            )

    def unknown(self):
        with database(self.path) as db:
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
        with database(self.path) as db:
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


class LocalHandoffInbox:
    """Separate durable admission for local inference; never consumed by workflow dispatch."""

    def __init__(self, path):
        self.path = path
        with database(path) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS local_handoffs ("
                "identity TEXT PRIMARY KEY, payload TEXT NOT NULL, "
                "state TEXT NOT NULL DEFAULT 'pending')"
            )

    def admit(self, record):
        payload = json.dumps(record, sort_keys=True, separators=(",", ":"))
        with database(self.path) as db:
            db.execute(
                "INSERT OR IGNORE INTO local_handoffs(identity,payload) VALUES (?,?)",
                (record["identity"], payload),
            )
            existing = db.execute(
                "SELECT payload FROM local_handoffs WHERE identity=?",
                (record["identity"],),
            ).fetchone()
            if existing[0] != payload:
                raise ValueError("conflicting local handoff")

    def pending(self):
        with database(self.path) as db:
            return [
                json.loads(row[0])
                for row in db.execute(
                    "SELECT payload FROM local_handoffs WHERE state='pending' ORDER BY identity"
                )
            ]


def durable_app(secret, inbox):
    return make_app(secret, lambda: None, lambda record, _: inbox.admit(record))



LOCAL_HANDOFF_SCHEMA = "agent-conformance-lab.local-inference-federation-handoff.v1"
LOCAL_HANDOFF_AUTHORITY = "launchpad-local-codex"
LOCAL_HANDOFF_REPOSITORY = "Footloose9/scientia-universalis"


def local_handoff(body, signature, secret):
    """Authenticate and normalize one sanitized Launchpad federation handoff."""
    expected = "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise PermissionError("invalid local handoff signature")
    payload = json.loads(body)
    if not isinstance(payload, dict):
        raise ValueError("local handoff body must be an object")
    if payload.get("schema") != LOCAL_HANDOFF_SCHEMA:
        raise ValueError("unexpected local handoff schema")
    if payload.get("authority") != LOCAL_HANDOFF_AUTHORITY:
        raise ValueError("untrusted local handoff authority")
    if payload.get("publication") != "pending":
        raise ValueError("local handoff is not pending")
    if payload.get("raw_output") != "excluded" or payload.get("credentials") != "excluded":
        raise ValueError("local handoff is not sanitized")
    if payload.get("github_writes") != []:
        raise ValueError("local handoff claims a GitHub write")
    receipt = payload.get("receipt")
    if not isinstance(receipt, dict) or receipt.get("schema") != "agent-conformance-lab.local-inference-receipt.v1":
        raise ValueError("local handoff receipt is missing or unsupported")
    if receipt.get("status") != "completed" or receipt.get("source_repository") != LOCAL_HANDOFF_REPOSITORY:
        raise ValueError("local handoff receipt is not an authorized completion")
    if receipt.get("raw_output") != "excluded" or receipt.get("credentials") != "excluded":
        raise ValueError("local handoff receipt is not sanitized")
    if receipt.get("github_writes") != []:
        raise ValueError("local handoff receipt claims a GitHub write")
    if payload.get("job_id") != receipt.get("job_id") or payload.get("request_sha256") != receipt.get("request_sha256"):
        raise ValueError("local handoff identity fields do not match the receipt")
    receipt_digest = hashlib.sha256(
        json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if payload.get("receipt_sha256") != receipt_digest:
        raise ValueError("local handoff receipt digest mismatch")
    identity = hashlib.sha256(
        f"local-inference:{payload['job_id']}:{payload['request_sha256']}:{receipt_digest}".encode("utf-8")
    ).hexdigest()
    return {
        "identity": identity,
        "job_id": payload["job_id"],
        "request_sha256": payload["request_sha256"],
        "receipt_sha256": receipt_digest,
        "handoff": payload,
        "authority": LOCAL_HANDOFF_AUTHORITY,
    }


def durable_local_handoff_app(secret, inbox):
    """WSGI intake for sanitized handoffs; admission only, never publication."""
    def app(environ, start_response):
        status = "204 No Content"
        try:
            if environ.get("REQUEST_METHOD") != "POST" or environ.get("PATH_INFO") != "/local-inference/handoff":
                status = "404 Not Found"
            else:
                length = int(environ.get("CONTENT_LENGTH") or 0)
                if not 0 < length <= 1024 * 1024:
                    raise ValueError("invalid local handoff body length")
                body = environ["wsgi.input"].read(length)
                if len(body) != length:
                    raise ValueError("truncated local handoff body")
                record = local_handoff(
                    body,
                    environ.get("HTTP_X_PUBLIC_INTEGRITY_SIGNATURE", ""),
                    secret,
                )
                inbox.admit(record)
        except PermissionError:
            status = "401 Unauthorized"
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            status = "400 Bad Request"
        except Exception:
            status = "503 Service Unavailable"
        start_response(status, [("Content-Length", "0")])
        return [b""]
    return app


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
            f"https://api.github.com/repos/{federation_control_plane(load_federation_manifest())}/installation", headers=headers), timeout=20) as response:
        installation = json.load(response)["id"]
    request = urllib.request.Request(
        f"https://api.github.com/app/installations/{installation}/access_tokens",
        data=json.dumps({"repositories":[federation_control_plane(load_federation_manifest()).split("/", 1)[1]],"permissions":{"contents":"write"}}).encode(),
        headers=dict(headers, **{"Content-Type":"application/json"}), method="POST")
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)["token"]


def serve():
    """Single durable consumer, awakened by admission or process recovery."""
    import threading
    from wsgiref.simple_server import make_server
    inbox = Inbox(os.environ["PUBLIC_INTEGRITY_INBOX"])
    local_inbox_path = os.environ.get(
        "PUBLIC_INTEGRITY_HANDOFF_INBOX", inbox.path + ".local"
    )
    local_inbox = LocalHandoffInbox(local_inbox_path)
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
    github_app = make_app(secret, lambda: None, admit, load_federation_destinations)
    handoff_secret = os.environ.get("PUBLIC_INTEGRITY_HANDOFF_SECRET")
    if handoff_secret:
        local_app = durable_local_handoff_app(handoff_secret.encode(), local_inbox)
    else:
        def local_app(environ, start_response):
            start_response("503 Service Unavailable", [("Content-Length", "0")])
            return [b""]
    def combined_app(environ, start_response):
        if environ.get("PATH_INFO") == "/local-inference/handoff":
            return local_app(environ, start_response)
        return github_app(environ, start_response)
    with make_server("0.0.0.0", int(os.environ.get("PORT", "8080")),
                     combined_app) as server:
        server.serve_forever()


if __name__ == "__main__":
    serve()
