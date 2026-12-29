import unittest

from tools.run_openrouter_paid_qualification_r001 import (
    decimal_price,
    estimated_cost,
    provider_max_price,
    validate_model,
)


class PaidQualificationTests(unittest.TestCase):
    def test_validate_model_requires_structured_outputs_and_preserves_prices(self):
        entry = {
            "id": "example/model",
            "pricing": {"prompt": "0.03", "completion": "0.15"},
            "supported_parameters": ["structured_outputs"],
            "context_length": 1000,
        }
        result = validate_model(entry, "example/model")
        self.assertEqual(result["prompt_price"], "0.03")
        self.assertEqual(result["completion_price"], "0.15")

    def test_validate_model_rejects_missing_structured_outputs(self):
        with self.assertRaises(ValueError):
            validate_model(
                {
                    "id": "example/model",
                    "pricing": {"prompt": "0", "completion": "0"},
                    "supported_parameters": [],
                },
                "example/model",
            )

    def test_provider_max_price_converts_catalog_units(self):
        result = provider_max_price({"prompt_price": "0.00000003", "completion_price": "0.00000015"})
        self.assertEqual(result, {"prompt": 0.03, "completion": 0.15})

    def test_budget_estimate_is_positive_and_decimal(self):
        estimate = estimated_cost(
            "A synthetic qualification prompt.",
            384,
            {"prompt_price": "0.03", "completion_price": "0.15"},
        )
        self.assertGreater(estimate, decimal_price("0"))

    def test_reasoning_budget_is_not_part_of_price_guard(self):
        estimate = estimated_cost(
            "A synthetic qualification prompt.",
            768,
            {"prompt_price": "0.00000003", "completion_price": "0.00000015"},
        )
        self.assertLess(estimate, decimal_price("0.001"))


if __name__ == "__main__":
    unittest.main()
