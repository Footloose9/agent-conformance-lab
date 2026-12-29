import unittest

from tools.validate_openrouter_routing_policy import validate


class OpenRouterRoutingPolicyTests(unittest.TestCase):
    def test_registered_policy_is_valid(self):
        result = validate()
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(
            result["preferred_paid_candidate"],
            "deepseek/deepseek-v4.1-flash-1214",
        )
        self.assertEqual(
            result["qualified_comparison_candidate"],
            "thinkingmachines/inkling-2-small",
        )


if __name__ == "__main__":
    unittest.main()
