import copy
import json
import os
import unittest
from urllib.error import HTTPError
from pathlib import Path
from unittest.mock import patch, MagicMock

from tools.public_federation_scope import load_names, repository_names, verify_public, verify_inventory, public_inventory
from tools.integration_census import REPOS


class PublicFederationScopeTests(unittest.TestCase):
    def setUp(self):
        self.manifest = {
            "schema_version": "public-integrity.federation-manifest.v1",
            "owner": "Footloose9",
            "repository_visibility": "public",
            "public_auxiliary_repositories": [{"repository": "Footloose9/demo"}],
            "control_plane": {"repository": "Footloose9/central"},
            "active_repositories": [
                {"repository": "Footloose9/central"},
                {"repository": "Footloose9/zeta"},
            ],
        }

    def test_scope_tracks_addition_removal_and_order(self):
        initial = repository_names(self.manifest)
        self.assertEqual(initial, ("Footloose9/central", "Footloose9/zeta"))
        self.manifest["active_repositories"].insert(0, {"repository": "Footloose9/alpha"})
        self.assertEqual(repository_names(self.manifest),
                         ("Footloose9/alpha", "Footloose9/central", "Footloose9/zeta"))
        self.manifest["active_repositories"].pop()
        self.assertEqual(repository_names(self.manifest), ("Footloose9/alpha", "Footloose9/central"))

    def test_invalid_scope_is_rejected(self):
        for replacement in ("Other/alpha", "Footloose9/central/extra", "Footloose9/CENTRAL"):
            with self.subTest(replacement=replacement):
                manifest = copy.deepcopy(self.manifest)
                manifest["active_repositories"][1]["repository"] = replacement
                with self.assertRaises(ValueError):
                    repository_names(manifest)
        self.manifest["repository_visibility"] = "private"
        with self.assertRaises(ValueError):
            repository_names(self.manifest)

    def test_visibility_requires_positive_public_metadata(self):
        names = repository_names(self.manifest)
        def visible(name):
            return {"full_name": name, "private": False, "visibility": "public"}
        self.assertEqual(verify_public(names, visible), names)
        for invalid in (
            {"full_name": names[1], "private": True, "visibility": "private"},
            {"full_name": "Other/renamed", "private": False, "visibility": "public"},
            {"full_name": names[1], "private": False},
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    verify_public(names, lambda name: visible(name) if name == names[0] else invalid)

    def test_unavailable_public_metadata_fails_closed(self):
        def unavailable(name):
            raise OSError("public metadata unavailable")
        with self.assertRaises(OSError):
            verify_public(repository_names(self.manifest), unavailable)

    def test_auxiliary_inventory_is_observed_not_admitted(self):
        def public(name):
            return {"full_name": name, "private": False, "visibility": "public"}
        rows = [public("Footloose9/central"), public("Footloose9/zeta"), public("Footloose9/demo")]
        self.assertEqual(verify_inventory(self.manifest, lambda page: rows),
                         ("Footloose9/central", "Footloose9/zeta"))
        with self.assertRaisesRegex(ValueError, "unclassified"):
            verify_inventory(self.manifest, lambda page: rows + [public("Footloose9/new")])
        with self.assertRaisesRegex(ValueError, "missing"):
            verify_inventory(self.manifest, lambda page: rows[:-1])

    def test_duplicate_active_auxiliary_is_refused(self):
        self.manifest["public_auxiliary_repositories"] = [{"repository": "Footloose9/CENTRAL"}]
        with self.assertRaisesRegex(ValueError, "overlapping"):
            verify_inventory(self.manifest, lambda page: [])

    def test_public_inventory_token_never_targets_private_listing(self):
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value.read.return_value = b'[]'
        with patch.dict(os.environ, {"GITHUB_TOKEN": "test-token"}), \
                patch("tools.public_federation_scope.urllib.request.build_opener", return_value=opener):
            self.assertEqual(public_inventory(1), [])
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.github.com/users/Footloose9/repos?type=owner&per_page=100&page=1")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-token")

    def test_public_inventory_accepts_gh_token_alias(self):
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value.read.return_value = b'[]'
        with (
            patch.dict(os.environ, {"GITHUB_TOKEN": "", "GH_TOKEN": "gh-token"}),
            patch("tools.public_federation_scope.urllib.request.build_opener", return_value=opener),
        ):
            self.assertEqual(public_inventory(1), [])
        request = opener.open.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer gh-token")

    def test_public_inventory_falls_back_after_token_forbidden(self):
        opener = MagicMock()
        fallback = MagicMock()
        fallback.__enter__.return_value.read.return_value = b'[]'
        opener.open.side_effect = [
            HTTPError("https://api.github.com/users/Footloose9/repos", 403, "forbidden", {}, None),
            fallback,
        ]
        with (
            patch.dict(os.environ, {"GITHUB_TOKEN": "test-token"}),
            patch("tools.public_federation_scope.urllib.request.build_opener", return_value=opener),
        ):
            self.assertEqual(public_inventory(1), [])
        self.assertIsNone(opener.open.call_args_list[1].args[0].get_header("Authorization"))

    def test_public_membership_rejects_missing_repository(self):
        with patch("tools.public_federation_scope.read_public_inventory", return_value={"footloose9/central"}):
            with self.assertRaisesRegex(ValueError, "not verified public"):
                verify_public(repository_names(self.manifest))

    def test_census_scope_is_identical_to_manifest(self):
        self.assertEqual(REPOS, tuple(name.split("/", 1)[1] for name in load_names()))


if __name__ == "__main__":
    unittest.main()
