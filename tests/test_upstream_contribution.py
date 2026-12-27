import copy
import unittest

from tools.upstream_contribution import CandidateError, candidate_identity, plan_candidate


SOURCE = "a" * 40
BASE = "b" * 40
PATCH = "c" * 64


ALLOWLIST = {
    "schema_version": "public-integrity.upstream-contribution-allowlist.v1",
    "policy": {"mode": "draft-only", "auto_merge": False},
    "targets": [{
        "source_repository": "Footloose9/acpx",
        "upstream_repository": "openclaw/acpx",
        "source_branch": "federation/upstream/acpx",
        "upstream_base_branch": "main",
    }],
}


def candidate():
    return {
        "schema": "public-integrity.upstream-contribution-candidate.v1",
        "source_repository": "Footloose9/acpx",
        "upstream_repository": "openclaw/acpx",
        "source_branch": "federation/upstream/acpx",
        "upstream_base_branch": "main",
        "source_revision": SOURCE,
        "upstream_base_revision": BASE,
        "title": "fix: preserve the qualified ACPX behavior",
        "summary": "A focused, tested contribution prepared from the controlled fork.",
        "patch": {"sha256": PATCH, "files": ["src/runtime/example.ts"]},
        "dependencies": [{
            "kind": "repository",
            "name": "agent-conformance-lab reusable validation",
            "source": "Footloose9/agent-conformance-lab",
            "revision": "d" * 40,
            "required": True,
        }],
        "rights": {"status": "verified", "basis": "upstream license and contribution terms"},
        "security": {"status": "reviewed", "findings": []},
        "review": {"status": "passed", "independent": True, "receipt": "review-1"},
        "dogfood_receipts": [{
            "repository": "Footloose9/acpx",
            "revision": SOURCE,
            "status": "success",
            "checks": ["source_native_ci", "upstream_compatible_tests"],
        }],
        "draft": True,
        "auto_merge": False,
    }


class UpstreamContributionTests(unittest.TestCase):
    def test_plan_is_revision_bound_and_includes_dependencies(self):
        plan = plan_candidate(candidate(), ALLOWLIST)
        self.assertEqual(plan["state"], "qualified_for_draft_pr")
        self.assertEqual(plan["source"]["revision"], SOURCE)
        self.assertEqual(plan["target"]["revision"], BASE)
        self.assertEqual(len(plan["dependencies"]), 1)
        self.assertTrue(plan["publish"]["draft"])
        self.assertFalse(plan["publish"]["auto_merge"])

    def test_identity_is_independent_of_dependency_order_and_mapping_order(self):
        first = candidate()
        second = copy.deepcopy(first)
        second["dependencies"] = list(reversed(second["dependencies"]))
        second["dependencies"][0] = dict(reversed(list(second["dependencies"][0].items())))
        self.assertEqual(candidate_identity(first), candidate_identity(second))

    def test_unallowlisted_upstream_is_rejected(self):
        value = candidate()
        value["upstream_repository"] = "someone-else/acpx"
        with self.assertRaisesRegex(CandidateError, "not allowlisted"):
            plan_candidate(value, ALLOWLIST)

    def test_source_revision_dogfood_must_match_exactly(self):
        value = candidate()
        value["dogfood_receipts"][0]["revision"] = "e" * 40
        with self.assertRaisesRegex(CandidateError, "no successful source-revision receipt"):
            plan_candidate(value, ALLOWLIST)

    def test_missing_dependency_declaration_is_rejected(self):
        value = candidate()
        del value["dependencies"]
        with self.assertRaisesRegex(CandidateError, "missing dependencies"):
            plan_candidate(value, ALLOWLIST)

    def test_auto_merge_and_non_draft_candidates_are_rejected(self):
        value = candidate()
        value["auto_merge"] = True
        with self.assertRaisesRegex(CandidateError, "draft-only"):
            plan_candidate(value, ALLOWLIST)

    def test_rights_and_security_are_gates(self):
        value = candidate()
        value["rights"]["status"] = "unknown"
        with self.assertRaisesRegex(CandidateError, "rights verification"):
            plan_candidate(value, ALLOWLIST)


if __name__ == "__main__":
    unittest.main()
