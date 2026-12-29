import unittest

from tools.resolve_openrouter_route import resolve, DEFAULT_POLICY


class OpenRouterRouteResolverTests(unittest.TestCase):
    def test_manual_paid_inference_resolves_registered_preferred_model(self):
        result = resolve(DEFAULT_POLICY, "manual_paid_inference")
        self.assertEqual(result["model"], "deepseek/deepseek-v4.1-flash-1214")
        self.assertFalse(result["allow_fallbacks"])
        self.assertTrue(result["require_structured_outputs"])

    def test_unknown_purpose_is_rejected(self):
        with self.assertRaises(ValueError):
            resolve(DEFAULT_POLICY, "autonomous_mutation")


if __name__ == "__main__":
    unittest.main()
