import hashlib
import hmac
import io
import json
import tempfile
import unittest
from pathlib import Path
from tools.public_integrity_webhook import (
    Inbox,
    LocalHandoffInbox,
    completion,
    drain,
    durable_app,
    durable_local_handoff_app,
    local_handoff,
    load_federation_manifest,
)

SECRET = b"synthetic-test-secret"


def fixture():
    repo = "Footloose9/acpx"
    return {"action": "completed", "repository": {"full_name": repo},
            "workflow_run": {"id": 123, "run_attempt": 1, "head_sha": "a"*40,
            "head_branch": "main", "head_repository": {"full_name": repo},
            "path": ".github/workflows/portfolio-publication.yml",
            "status": "completed", "conclusion": "failure"}}


def signed(payload):
    body = json.dumps(payload).encode()
    return body, "sha256=" + hmac.new(SECRET, body, hashlib.sha256).hexdigest()


def ingress_evidence(record):
    return {
        "schema": "portfolio-event-ingress.v1",
        "source_event": dict(record),
        "run_metadata": {
            "id": record["run"],
            "run_attempt": record["attempt"],
            "head_sha": record["head"],
            "head_branch": "main",
            "status": "completed",
            "path": ".github/workflows/portfolio-publication.yml",
            "head_repository": {"full_name": "Footloose9/acpx"},
            "conclusion": record["conclusion"],
        },
        "dispatch_id": "c" * 64,
        "conclusion": record["conclusion"],
        "authority": "authenticated-public-integrity-ingress",
    }



def local_handoff_fixture():
    receipt = {
        "schema": "agent-conformance-lab.local-inference-receipt.v1",
        "job_id": "local-job-001",
        "request_sha256": "a" * 64,
        "status": "completed",
        "run_id": "chatgpt-codex-local-local-job-001",
        "adapter_id": "model.openai.chatgpt-codex.local",
        "adapter_revision": "r1",
        "model_id": "gpt-5.6-luna",
        "reasoning_effort": "high",
        "source_repository": "Footloose9/scientia-universalis",
        "source_revision": "b" * 40,
        "challenge_id": "scientia-r001",
        "challenge_revision": "r001",
        "result_sha256": "c" * 64,
        "raw_output": "excluded",
        "credentials": "excluded",
        "github_writes": [],
    }
    receipt_sha256 = hashlib.sha256(
        json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    payload = {
        "schema": "agent-conformance-lab.local-inference-federation-handoff.v1",
        "job_id": receipt["job_id"],
        "request_sha256": receipt["request_sha256"],
        "receipt_sha256": receipt_sha256,
        "receipt": receipt,
        "publication": "pending",
        "authority": "launchpad-local-codex",
        "raw_output": "excluded",
        "credentials": "excluded",
        "github_writes": [],
    }
    body = json.dumps(payload, sort_keys=True).encode()
    signature = "sha256=" + hmac.new(SECRET, body, hashlib.sha256).hexdigest()
    return body, signature, payload


class WebhookTests(unittest.TestCase):
    def test_manifest_loader_uses_strict_public_scope_contract(self):
        manifest = {
            "schema_version": "public-integrity.federation-manifest.v1",
            "owner": "Other",
            "repository_visibility": "public",
            "control_plane": {"repository": "Other/central"},
            "active_repositories": [{"repository": "Other/central"}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "manifest.json"
            path.write_text(json.dumps(manifest))
            with self.assertRaises(ValueError):
                load_federation_manifest(str(path))

    def test_authentication_and_scope(self):
        body, sig = signed(fixture())
        self.assertEqual(completion(body, sig, "workflow_run", SECRET)["conclusion"], "failure")
        with self.assertRaises(PermissionError):
            completion(body, "sha256="+"0"*64, "workflow_run", SECRET)
        p = fixture()
        p["repository"]["full_name"] = "other/acpx"
        self.assertIsNone(completion(*signed(p), "workflow_run", SECRET))

    def test_replay_and_interruption_is_held(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"inbox.db"
            body, sig = signed(fixture())
            record = completion(body, sig, "workflow_run", SECRET)
            inbox = Inbox(path)
            inbox.admit(record)
            inbox.admit(record)
            self.assertEqual(Inbox(path).pending(), [record])

            def fail(*args):
                raise OSError("simulated interruption")

            with self.assertRaises(OSError):
                drain(inbox, lambda: "synthetic", fail)

            self.assertEqual(inbox.pending(), [])
            self.assertEqual([row["identity"] for row in inbox.unknown()],
                             [record["identity"]])
            seen = []
            drain(Inbox(path), lambda: "synthetic", lambda r, t: seen.append(r))
            self.assertEqual(seen, [])
            self.assertEqual(len(inbox.unknown()), 1)
            inbox.admit(record)
            self.assertEqual(len(inbox.unknown()), 1)
            with self.assertRaises(ValueError):
                inbox.admit(dict(record, conclusion="success"))

    def test_verified_ingress_resolves_unknown_without_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            inbox = Inbox(Path(tmp)/"inbox.db")
            record = completion(*signed(fixture()), "workflow_run", SECRET)
            inbox.admit(record)
            claimed = inbox.claim_pending()
            self.assertEqual(claimed, record)
            inbox.uncertain(record["identity"], "reply lost")
            evidence = ingress_evidence(record)
            evidence_ref = (
                f"refs/heads/evidence/event-ingress/{record['identity']}/"
                + "b" * 64
            )
            inbox.accept_reconciled(record["identity"], evidence, evidence_ref)
            self.assertEqual(inbox.pending(), [])
            self.assertEqual(inbox.unknown(), [])
            seen = []
            drain(inbox, lambda: "synthetic", lambda r, t: seen.append(r))
            self.assertEqual(seen, [])

    def test_unrelated_ingress_cannot_resolve_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            inbox = Inbox(Path(tmp)/"inbox.db")
            record = completion(*signed(fixture()), "workflow_run", SECRET)
            inbox.admit(record)
            inbox.claim_pending()
            inbox.uncertain(record["identity"], "reply lost")
            evidence = ingress_evidence(dict(record, run=999))
            evidence_ref = (
                f"refs/heads/evidence/event-ingress/{record['identity']}/"
                + "b" * 64
            )
            with self.assertRaises(ValueError):
                inbox.accept_reconciled(record["identity"], evidence, evidence_ref)
            self.assertEqual(len(inbox.unknown()), 1)

    def test_rara_completion_is_in_scope(self):
        payload = fixture()
        repo = "Footloose9/clawmas-repository-archaeologist"
        payload["repository"]["full_name"] = repo
        payload["workflow_run"]["head_repository"]["full_name"] = repo
        record = completion(*signed(payload), "workflow_run", SECRET)
        self.assertEqual(record["repository"], repo.casefold())

    def test_wsgi_durable_admission(self):
        with tempfile.TemporaryDirectory() as tmp:
            inbox = Inbox(Path(tmp)/"inbox.db")
            app = durable_app(SECRET, inbox)
            body, sig = signed(fixture())
            status = []
            app({"REQUEST_METHOD":"POST","PATH_INFO":"/github/webhook",
                 "CONTENT_LENGTH":str(len(body)), "wsgi.input":io.BytesIO(body),
                 "HTTP_X_HUB_SIGNATURE_256":sig,"HTTP_X_GITHUB_EVENT":"workflow_run"},
                lambda s,h: status.append(s))
            self.assertEqual(status, ["204 No Content"])
            self.assertEqual(len(inbox.pending()), 1)


    def test_local_handoff_authentication_and_durable_admission(self):
        body, signature, payload = local_handoff_fixture()
        record = local_handoff(body, signature, SECRET)
        self.assertEqual(record["handoff"], payload)
        self.assertEqual(record["authority"], "launchpad-local-codex")
        with tempfile.TemporaryDirectory() as tmp:
            inbox_path = Path(tmp) / "handoff.db"
            inbox = LocalHandoffInbox(inbox_path)
            app = durable_local_handoff_app(SECRET, inbox)
            status = []
            app(
                {
                    "REQUEST_METHOD": "POST",
                    "PATH_INFO": "/local-inference/handoff",
                    "CONTENT_LENGTH": str(len(body)),
                    "wsgi.input": io.BytesIO(body),
                    "HTTP_X_PUBLIC_INTEGRITY_SIGNATURE": signature,
                },
                lambda s, h: status.append(s),
            )
            self.assertEqual(status, ["204 No Content"])
            self.assertEqual(inbox.pending()[0]["identity"], record["identity"])
            self.assertEqual(Inbox(inbox_path).pending(), [])
            inbox.admit(record)
            self.assertEqual(len(inbox.pending()), 1)

    def test_local_handoff_rejects_tampering_and_untrusted_content(self):
        body, signature, payload = local_handoff_fixture()
        with self.assertRaises(PermissionError):
            local_handoff(body, "sha256=" + "0" * 64, SECRET)
        tampered = dict(payload, publication="approved")
        tampered_body = json.dumps(tampered, sort_keys=True).encode()
        tampered_signature = "sha256=" + hmac.new(
            SECRET, tampered_body, hashlib.sha256
        ).hexdigest()
        with self.assertRaises(ValueError):
            local_handoff(tampered_body, tampered_signature, SECRET)
        status = []
        app = durable_local_handoff_app(SECRET, Inbox(":memory:"))
        app(
            {
                "REQUEST_METHOD": "POST",
                "PATH_INFO": "/wrong",
                "CONTENT_LENGTH": str(len(body)),
                "wsgi.input": io.BytesIO(body),
                "HTTP_X_PUBLIC_INTEGRITY_SIGNATURE": signature,
            },
            lambda s, h: status.append(s),
        )
        self.assertEqual(status, ["404 Not Found"])

if __name__ == "__main__":
    unittest.main()
