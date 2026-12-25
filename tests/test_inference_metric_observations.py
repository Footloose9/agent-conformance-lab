import unittest
from tools.inference_metric_observations import observations
class Metrics(unittest.TestCase):
    def test_aliases(self):
        self.assertEqual(observations(dict(prompt_tokens=2,completion_tokens=3,total_tokens=5,cost=0)),observations(dict(input_tokens=2,output_tokens=3,total_tokens=5,cost=0)))
    def test_missing(self):
        self.assertEqual(observations({})[-1]["status"],"missing")
        self.assertIsNone(observations({})[-1]["value"])
    def test_zero(self):
        self.assertEqual(observations({"cost":0})[-1]["status"],"observed")
    def test_conflict(self):
        with self.assertRaises(ValueError): observations(dict(input_tokens=1,prompt_tokens=2))
    def test_invalid(self):
        with self.assertRaises(ValueError): observations(dict(cost=-1))
