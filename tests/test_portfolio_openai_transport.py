import unittest

from tools.portfolio_openai_transport import build_payload


class PortfolioOpenAITransportTests(unittest.TestCase):
    def test_payload_is_bound_to_luna_high_and_strict_schema(self):
        body = {
            "instructions": "review",
            "input": "evidence",
            "text": {
                "format": {
                    "name": "review",
                    "schema": {
                        "type": "object",
                        "properties": {"approved": {"type": "boolean"}},
                        "required": ["approved"],
                        "additionalProperties": False,
                    },
                }
            },
        }
        payload = build_payload(body, "gpt-5.6-luna")
        self.assertEqual(payload["model"], "gpt-5.6-luna")
        self.assertEqual(payload["reasoning"], {"effort": "high"})
        self.assertEqual(payload["text"]["format"]["type"], "json_schema")
        self.assertTrue(payload["text"]["format"]["strict"])


if __name__ == "__main__":
    unittest.main()
