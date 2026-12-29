import importlib.util
import unittest


ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("ollama", ROOT / "tools" / "run_ollama_structural_r001.py")
ollama = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(ollama)


class OllamaStructuralAdapterTests(unittest.TestCase):
    def test_only_qualified_laptop_models_are_selectable(self):
        self.assertIn("deepseek-r1:1.5b", ollama.ALLOWED_MODELS)
        self.assertIn("nemotron-3-nano:4b", ollama.ALLOWED_MODELS)
        with self.assertRaises(SystemExit):
            ollama.call_ollama("oracle-text:3b", {}, "http://127.0.0.1:1")

    def test_candidate_shape_is_strict(self):
        value = {"status": "unique", "candidate_count": 1, "candidates": []}
        self.assertEqual(ollama.validate_candidate(value), value)
        with self.assertRaises(RuntimeError):
            ollama.validate_candidate({"status": "unique", "candidate_count": 1})


if __name__ == "__main__":
    unittest.main()
