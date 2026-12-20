from __future__ import annotations

import json
from pathlib import Path
import unittest

from harness.adapter_contract import RunRequest, RunStatus
from harness.qualification_manifest import validate_descriptor_match, validate_qualification_manifest
from harness.protocol_transformations import (
    build_ollama_chat_request,
    build_ollama_generate_request,
    build_openai_compatible_chat_request,
    create_ollama_chat_adapter,
    create_ollama_generate_adapter,
    create_openai_compatible_chat_adapter,
    parse_ollama_chat_response,
    parse_ollama_generate_response,
    parse_openai_compatible_chat_response,
)


def request(task_input: dict[str, object]) -> RunRequest:
    return RunRequest(
        run_id="run-1",
        manifest={"benchmark_id": "b", "benchmark_revision": "r1"},
        task={"task_id": "t", "input": task_input},
    )


QUALIFICATION_FILES = (
    ("adapters/ollama-chat-v1/qualification.json", create_ollama_chat_adapter),
    ("adapters/ollama-generate-v1/qualification.json", create_ollama_generate_adapter),
    ("adapters/openai-compatible-chat-v1/qualification.json", create_openai_compatible_chat_adapter),
)


class ProtocolTransformationTests(unittest.TestCase):
    def test_qualification_manifests_match_concrete_descriptors(self) -> None:
        root = Path(__file__).resolve().parents[1]
        for relative_path, factory in QUALIFICATION_FILES:
            with self.subTest(relative_path=relative_path):
                value = json.loads((root / relative_path).read_text(encoding="utf-8"))
                if "ollama-chat" in relative_path:
                    adapter = factory(
                        "http://127.0.0.1:1/api/chat",
                        model_id="model-r1",
                    )
                elif "ollama-generate" in relative_path:
                    adapter = factory(
                        "http://127.0.0.1:1/api/generate",
                        model_id="model-r1",
                    )
                else:
                    adapter = factory(
                        "http://127.0.0.1:1/v1/chat/completions",
                        model_id="model-r1",
                    )
                self.assertEqual(validate_qualification_manifest(value), [])
                self.assertEqual(
                    validate_descriptor_match(value, adapter.discover()),
                    [],
                )

    def test_ollama_chat_builder_is_non_streaming_and_preserves_messages(self) -> None:
        body = build_ollama_chat_request(
            request(
                {
                    "messages": [
                        {"role": "system", "content": "be precise"},
                        {"role": "user", "content": "hello"},
                    ]
                }
            ),
            model_id="local-model:r1",
            generation_settings={"temperature": 0, "stream": True},
        )

        self.assertEqual(body["model"], "local-model:r1")
        self.assertEqual(body["stream"], False)
        self.assertEqual(len(body["messages"]), 2)
        self.assertEqual(body["temperature"], 0)

    def test_prompt_fallback_builds_chat_message(self) -> None:
        body = build_openai_compatible_chat_request(
            request({"prompt": "Say hello"}),
            model_id="model-r1",
        )

        self.assertEqual(body["messages"], [{"role": "user", "content": "Say hello"}])
        self.assertEqual(body["stream"], False)

    def test_ollama_generate_builder_uses_prompt(self) -> None:
        body = build_ollama_generate_request(
            request({"prompt": "Explain"}),
            model_id="model-r1",
            generation_settings={"format": "json"},
        )

        self.assertEqual(body["prompt"], "Explain")
        self.assertEqual(body["format"], "json")
        self.assertFalse(body["stream"])

    def test_ollama_chat_parser_returns_message_observation(self) -> None:
        observation = parse_ollama_chat_response(
            {
                "model": "m",
                "message": {"role": "assistant", "content": "hello"},
                "done": True,
            }
        )

        self.assertEqual(observation["content"], "hello")

    def test_ollama_generate_parser_preserves_completion_observation(self) -> None:
        observation = parse_ollama_generate_response(
            {"response": "hello", "done": True, "done_reason": "stop"}
        )

        self.assertEqual(observation["response"], "hello")
        self.assertTrue(observation["done"])

    def test_openai_compatible_parser_returns_first_message(self) -> None:
        observation = parse_openai_compatible_chat_response(
            {
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "hello"},
                    }
                ]
            }
        )

        self.assertEqual(observation["role"], "assistant")
        self.assertEqual(observation["content"], "hello")

    def test_concrete_factory_remains_network_disabled_by_default(self) -> None:
        adapter = create_ollama_chat_adapter(
            "http://127.0.0.1:1/api/chat",
            model_id="local-model:r1",
        )
        result = __import__("harness.runner", fromlist=["run"]).run(
            adapter,
            request({"prompt": "hello"}),
        )

        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(result.failures[0]["kind"], "network_disabled")
        self.assertEqual(adapter.discover().adapter_id, "ollama.chat.json")

    def test_generation_credentials_are_rejected_before_network(self) -> None:
        adapter = create_openai_compatible_chat_adapter(
            "http://127.0.0.1:1/v1/chat/completions",
            model_id="model-r1",
            generation_settings={"apiKey": "not-allowed"},
        )

        with self.assertRaises(ValueError):
            adapter.prepare(request({"prompt": "hello"}))


if __name__ == "__main__":
    unittest.main()
