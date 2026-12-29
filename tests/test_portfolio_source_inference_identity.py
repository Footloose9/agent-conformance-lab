import hashlib
import json
import unittest

from tools.portfolio_source_inference import partition_engineering_work


class EngineeringWorkPartitionTests(unittest.TestCase):
    def _record(self, repository, source_head, engineering_key=None):
        record = {
            "repository": repository,
            "source_head": source_head,
            "work_key": "work-key",
            "issue": 1,
            "issue_body_sha256": "issue-sha",
            "execution_binding": "binding",
        }
        binding = {key: record[key] for key in ("repository", "source_head", "work_key", "issue", "issue_body_sha256", "execution_binding")}
        record["engineering_key"] = engineering_key or hashlib.sha256(json.dumps(binding, sort_keys=True).encode()).hexdigest()
        return record

    def test_invalid_identity_is_quarantined_without_blocking_valid_local_work(self):
        base = "a" * 40
        work_set = {
            "schema": "portfolio-engineering-work-set.v1",
            "work": [
                self._record("Footloose9/agent-conformance-lab", base),
                self._record("Footloose9/scientia-universalis", "b" * 40, engineering_key="stale"),
            ],
        }

        local, remote, quarantined = partition_engineering_work(
            work_set, base, "Footloose9/agent-conformance-lab"
        )

        self.assertEqual([local[0]["repository"]], ["Footloose9/agent-conformance-lab"])
        self.assertEqual(remote, [])
        self.assertEqual(len(quarantined), 1)
        self.assertEqual(quarantined[0]["reason"], "engineering_key_mismatch")
        self.assertEqual(quarantined[0]["repository"], "Footloose9/scientia-universalis")

    def test_invalid_schema_remains_fatal(self):
        with self.assertRaises(ValueError):
            partition_engineering_work({"schema": "wrong", "work": []}, "a" * 40, "repo")


if __name__ == "__main__":
    unittest.main()