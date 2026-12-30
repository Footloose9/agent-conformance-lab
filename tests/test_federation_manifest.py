import json
import unittest
from pathlib import Path

from tools.validate_federation_manifest import (
    build_plan,
    validate_evidence_publication_contract,
    validate_manifest,
    validate_resolved_heads,
)


class FederationManifestTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        self.manifest = json.loads(
            (root / "registry" / "federation-manifest-v1.json").read_text(encoding="utf-8")
        )

    def test_manifest_declares_unique_active_repositories(self):
        rows = validate_manifest(self.manifest)
        self.assertGreater(len(rows), 0)
        self.assertEqual(len(rows), len({row["repository"] for row in rows}))

    def test_contract_policy_is_non_promoting(self):
        validate_manifest(self.manifest)
        self.assertEqual(self.manifest["dogfood_policy"]["initial_mode"], "contract-only")
        self.assertIn("never implicit", self.manifest["dogfood_policy"]["promotion"])

    def test_evidence_publication_contract_is_shared_by_all_consumers(self):
        validate_manifest(self.manifest)
        contract = validate_evidence_publication_contract(self.manifest)
        self.assertEqual(contract["source_branch"], "evidence/federated-census")
        self.assertEqual(
            contract["publication_root"],
            "portfolio-ledger/federated-structural-evidence-reconciliation",
        )
        self.assertEqual(
            contract["report_schema"],
            "public-integrity.federated-structural-artifact-reconciliation.v1",
        )
        self.assertEqual(
            contract["publication_schema"],
            "public-integrity.federated-structural-evidence-publication.v1",
        )
        self.assertEqual(contract["retention"], "content-addressed-exact-bytes")
        self.assertEqual(contract["identical_replay"], "reused")
        self.assertEqual(contract["promotion"], "not-promoted")

    def test_execution_adapters_are_explicit_and_network_scoped(self):
        validate_manifest(self.manifest)
        adapters = self.manifest["execution_adapters"]
        self.assertEqual(
            len(adapters),
            sum(adapter["status"] == "enabled" for adapter in adapters),
        )
        orchestrated = self.manifest["execution_policy"]["orchestrated_capabilities"]
        self.assertEqual(
            {(row["repository"], row["capability"]) for row in orchestrated},
            {
                ("Footloose9/agent-conformance-lab", "integration-census"),
                ("Footloose9/agent-conformance-lab", "rara-reconciliation"),
            },
        )
        self.assertEqual(
            {row["receipt_schema"] for row in orchestrated},
            {"public-integrity.orchestration-receipt.v1"},
        )
        self.assertEqual({adapter["status"] for adapter in adapters}, {"enabled"})

        cross_repository = [
            adapter for adapter in adapters
            if adapter["kind"] not in {
                "cross-repository-native-check",
                "cross-repository-package-check",
                "cross-repository-isolated-install-check",
            }
        ]
        native = [
            adapter for adapter in adapters
            if adapter["kind"] == "cross-repository-native-check"
        ]
        package_checks = [
            adapter for adapter in adapters
            if adapter["kind"] == "cross-repository-package-check"
        ]
        isolated = [
            adapter for adapter in adapters
            if adapter["kind"] == "cross-repository-isolated-install-check"
        ]
        self.assertEqual(len(cross_repository), 3)
        self.assertEqual(len(native), 10)
        self.assertEqual(len(package_checks), 2)
        self.assertEqual(len(isolated), 1)
        self.assertEqual(
            {adapter["capability"] for adapter in package_checks},
            {"acpx-check", "acpx-docs-check"},
        )
        self.assertEqual(
            {adapter["consumer_scope"] for adapter in package_checks},
            {"producer_only"},
        )
        self.assertEqual(
            {adapter["side_effects"] for adapter in package_checks},
            {"local-output-only"},
        )
        self.assertEqual(
            {adapter["network"] for adapter in package_checks},
            {"package-registry-only"},
        )
        self.assertEqual(isolated[0]["capability"], "rara-cli-contract")
        self.assertEqual(isolated[0]["consumer_scope"], "producer_only")
        self.assertEqual(isolated[0]["side_effects"], "isolated-install-only")
        self.assertEqual(isolated[0]["network"], "package-registry-only")
        self.assertEqual(
            {adapter["network"] for adapter in cross_repository + native},
            {"disabled"},
        )
        self.assertEqual(
            {adapter["network"] for adapter in package_checks},
            {"package-registry-only"},
        )
        self.assertEqual(
            {adapter["consumer_scope"] for adapter in cross_repository},
            {"all_active_repositories"},
        )
        self.assertEqual(
            {adapter["consumer_scope"] for adapter in native},
            {"producer_only"},
        )
        self.assertEqual(
            {adapter["capability"] for adapter in native},
            {
                "public-integrity-observer-contract",
                "hyperfabric-python-tests",
                "hyperfabric-javascript-tests",
                "hyperfabric-site-syntax",
                "pro-se-site-tests",
                "pro-se-workflow-syntax",
                "pro-se-diff-hygiene",
                "scientia-tests",
                "scientia-atlas-syntax",
                "rara-unit-tests",
            },
        )
        projection = next(adapter for adapter in adapters if adapter["id"] == "destination-evidence-projection.v1")
        self.assertEqual(projection["source_branch"], "evidence/federated-census")
        contract = self.manifest["control_plane"]["evidence_publication"]
        for field in (
            "publication_root",
            "report_schema",
            "publication_schema",
            "retention",
            "identical_replay",
        ):
            self.assertEqual(projection[field], contract[field])

    def test_resolved_heads_must_cover_the_exact_set(self):
        rows = validate_manifest(self.manifest)
        heads = [{"repository": row["repository"], "head": "a" * 40} for row in rows]
        self.assertEqual(len(validate_resolved_heads(heads, rows)), len(rows))

    def test_plan_is_complete_for_manifest_matrix(self):
        rows = validate_manifest(self.manifest)
        repositories = [row["repository"] for row in rows]
        heads = {repository: "a" * 40 for repository in repositories}
        capability_rows = {repository: [] for repository in repositories}
        plan = build_plan(self.manifest, capability_rows, heads)
        self.assertEqual(plan["repository_count"], len(repositories))
        self.assertEqual(plan["pair_count"], len(repositories) ** 2)
        self.assertTrue(plan["include_self_tests"])
        self.assertTrue(all(pair["status"] == "ready" for pair in plan["pairs"]))
        self.assertTrue(all(pair["producer_head"] == "a" * 40 for pair in plan["pairs"]))


if __name__ == "__main__":
    unittest.main()
