import unittest

from tools.validate_federated_inference_routing_policy import validate


class FederatedInferenceRoutingPolicyTests(unittest.TestCase):
    def test_luna_primary_scoped_production_lane_is_valid(self):
        result = validate()
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["luna_primary"], "gpt-5.6-luna")
        self.assertEqual(result["reasoning_effort"], "high")
        self.assertEqual(result["protected_ref"], "main")


if __name__ == "__main__":
    unittest.main()
