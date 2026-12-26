import hashlib
import hmac
import io
import json
import tempfile
import unittest
from pathlib import Path
from tools.public_integrity_webhook import Inbox, completion, drain, durable_app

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

class WebhookTests(unittest.TestCase):
    def test_authentication_and_scope(self):
        body, sig = signed(fixture())
        self.assertEqual(completion(body, sig, "workflow_run", SECRET)["conclusion"], "failure")
        with self.assertRaises(PermissionError):
            completion(body, "sha256="+"0"*64, "workflow_run", SECRET)
        p = fixture()
        p["repository"]["full_name"] = "other/acpx"
        self.assertIsNone(completion(*signed(p), "workflow_run", SECRET))

    def test_rara_completion_is_in_scope(self):
        payload = fixture()
        payload["repository"]["full_name"] = "Footloose9/clawmas-repository-archaeologist"
        payload["workflow_run"]["head_repository"]["full_name"] = "Footloose9/clawmas-repository-archaeologist"
        result = completion(*signed(payload), "workflow_run", SECRET)
        self.assertEqual(result["repository"], "footloose9/clawmas-repository-archaeologist")

    def test_replay_and_interruption(self):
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
            self.assertEqual(Inbox(path).pending(), [record])
            seen = []
            drain(Inbox(path), lambda: "synthetic", lambda r,t: seen.append(r))
            inbox.admit(record)
            self.assertEqual(seen, [record])
            self.assertEqual(Inbox(path).pending(), [])
            with self.assertRaises(ValueError):
                inbox.admit(dict(record, conclusion="success"))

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
