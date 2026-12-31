import json
import tempfile
import unittest
from pathlib import Path

from tools.execute_portfolio_evidence_mutations import apply_live_head_operations
from tools.verify_live_branch_heads import expand_scope, validate


class ScopedMutationTests(unittest.TestCase):
    def test_manifest_expansion_preserves_mutation_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scope = root / "scope.json"
            scope.write_text(json.dumps({
                "schema_version": "public-integrity.federation-manifest.v1",
                "active_repositories": [
                    {"repository": "Footloose9/acpx"},
                    {"repository": "Footloose9/hermes-agent"},
                ],
            }))
            raw = {
                "schema_version": "1.0",
                "manifest_type": "portfolio_live_branch_head_manifest",
                "repositories": [],
                "scope_manifest": "scope.json",
                "branch": "main",
            }
            expanded = expand_scope(raw, root / "live.json")
            resolver = lambda repository, branch: "a" * 40
            errors, observations = validate(expanded, resolver)
            self.assertEqual(errors, [])
            self.assertEqual(len(observations), 2)
            mutated = apply_live_head_operations(expanded, [{
                "kind": "set_repository_field",
                "repository": "Footloose9/acpx",
                "branch": "main",
                "field": "expected_head_sha",
                "value": "b" * 40,
            }])
            errors, _ = validate(mutated, resolver)
            self.assertTrue(errors)
            self.assertEqual(raw["repositories"], [])
            self.assertIsNone(expanded["repositories"][0]["expected_head_sha"])


if __name__ == "__main__":
    unittest.main()
