import copy
import unittest

from harness.lm_eval_fixture import (
    BACKEND, CASES, MODES, TASK, answer, rows, task_config, validate_aggregate,
)


class FixtureTests(unittest.TestCase):
    def test_independent_oracle(self):
        for mode, expected in MODES.items():
            with self.subTest(mode=mode):
                actual = sum(answer(row["prompt"], mode) == row["target"] for row in rows())
                self.assertEqual(actual / len(CASES), expected)

    def test_fails_on_nonfixture_input(self):
        for prompt, mode in [("arbitrary prompt", "correct"), ("fixture:add 2 3", "unknown")]:
            with self.assertRaises(ValueError):
                answer(prompt, mode)

    def test_task_configuration(self):
        config = task_config()
        self.assertEqual(config["task"], TASK)
        self.assertEqual(config["num_fewshot"], 0)
        self.assertEqual(config["test_split"], "test")
        self.assertNotIn("dataset_path", config)

    def test_result_checker_rejects_wrong_score_or_context(self):
        mode = "one-error"
        document = {
            "git_hash": "2b2c5ea", "model_name": "fixture-arithmetic-one-error",
            "config": {"model": BACKEND, "model_revision": "fixture-r1-one-error", "limit": None},
            "n-shot": {TASK: 0}, "n-samples": {TASK: {"original": 4, "effective": 4}},
            "versions": {TASK: 1}, "higher_is_better": {TASK: {"exact_match": True}},
            "results": {TASK: {"exact_match,none": 0.75}},
        }
        self.assertEqual(validate_aggregate(document, mode, declared_git_hash="2b2c5ea"), 0.75)
        mutations = [
            lambda d: d.update(git_hash="elsewhere"),
            lambda d: d.update(model_name="another-model"),
            lambda d: d["config"].update(limit=2),
            lambda d: d["n-shot"].update({TASK: 1}),
            lambda d: d["n-samples"][TASK].update(effective=3),
            lambda d: d["results"][TASK].update({"exact_match,none": 1}),
            lambda d: d["higher_is_better"][TASK].update(exact_match=False),
        ]
        for mutate in mutations:
            altered = copy.deepcopy(document)
            mutate(altered)
            with self.assertRaises(ValueError):
                validate_aggregate(altered, mode, declared_git_hash="2b2c5ea")


if __name__ == "__main__":
    unittest.main()
