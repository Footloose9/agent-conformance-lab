import os
import unittest

from tools.portfolio_free_transport import build_payload, select_model


class PortfolioFreeTransportTests(unittest.TestCase):
    def setUp(self):
        self.catalog = {
            "data": [
                {
                    "id": "short:free",
                    "context_length": 8192,
                    "pricing": {"prompt": "0", "completion": "0"},
                    "supported_parameters": ["structured_outputs"],
                },
                {
                    "id": "long:free",
                    "context_length": 32768,
                    "pricing": {"prompt": "0", "completion": "0"},
                    "supported_parameters": ["structured_outputs"],
                },
                {
                    "id": "paid:free",
                    "context_length": 65536,
                    "pricing": {"prompt": "0.000001", "completion": "0"},
                    "supported_parameters": ["structured_outputs"],
                },
            ]
        }

    def test_catalog_selection_is_stable_and_excludes_paid_entries(self):
        self.assertEqual(select_model(self.catalog), "long:free")
        self.assertEqual(select_model(self.catalog, "short:free"), "short:free")

    def test_explicit_model_must_be_eligible(self):
        with self.assertRaises(ValueError):
            select_model(self.catalog, "paid:free")
        with self.assertRaises(ValueError):
            select_model(self.catalog, "missing:free")

    def test_payload_disables_provider_fallback_and_sampling_variation(self):
        body = {
            "instructions": "inspect",
            "input": "evidence",
            "text": {
                "format": {
                    "name": "result",
                    "schema": {
                        "type": "object",
                        "properties": {"approved": {"type": "boolean"}},
                        "required": ["approved"],
                        "additionalProperties": False,
                    },
                }
            },
        }
        payload = build_payload(body, "long:free")
        self.assertEqual(payload["model"], "long:free")
        self.assertEqual(payload["temperature"], 0)
        self.assertFalse(payload["provider"]["allow_fallbacks"])
        self.assertTrue(payload["provider"]["require_parameters"])
        self.assertEqual(payload["provider"]["max_price"], {
            "prompt": 0, "completion": 0, "request": 0
        })
        self.assertTrue(payload["response_format"]["json_schema"]["strict"])


if __name__ == "__main__":
    unittest.main()
