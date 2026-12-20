"""Concrete protocol transformations built on the generic HTTP/JSON adapter.

These helpers isolate protocol-specific request and response shapes. The
benchmark core remains unaware of Ollama, OpenAI-compatible services, or any
other vendor/API family. No helper performs network access during construction;
the returned adapter remains disabled unless explicitly enabled.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from .adapter_contract import RunRequest
from .http_json_adapter import HttpJsonAdapter, HttpJsonConfig


def _model_id(model_id: str) -> str:
    if not isinstance(model_id, str) or not model_id.strip():
        raise ValueError("model_id must be a nonempty string")
    return model_id


def _settings(value: Mapping[str, Any] | None) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise ValueError("generation_settings must be a mapping")
    return dict(value)


def _messages_from_task(request: RunRequest) -> list[Mapping[str, Any]]:
    task_input = request.task.get("input")
    if not isinstance(task_input, Mapping):
        raise ValueError("task input must be an object")

    messages = task_input.get("messages")
    if isinstance(messages, list) and messages and all(
        isinstance(item, Mapping) for item in messages
    ):
        return [dict(item) for item in messages]

    prompt = task_input.get("prompt")
    if isinstance(prompt, str) and prompt:
        return [{"role": "user", "content": prompt}]

    raise ValueError("task input must contain messages or a nonempty prompt")


def _prompt_from_task(request: RunRequest) -> str:
    task_input = request.task.get("input")
    if not isinstance(task_input, Mapping):
        raise ValueError("task input must be an object")
    prompt = task_input.get("prompt")
    if not isinstance(prompt, str) or not prompt:
        raise ValueError("task input must contain a nonempty prompt")
    return prompt


def build_ollama_chat_request(
    request: RunRequest,
    *,
    model_id: str,
    generation_settings: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    body = _settings(generation_settings)
    body.update(
        {
            "model": _model_id(model_id),
            "messages": _messages_from_task(request),
            "stream": False,
        }
    )
    return body


def parse_ollama_chat_response(value: Any) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError("Ollama chat response must be an object")
    message = value.get("message")
    if not isinstance(message, Mapping):
        raise ValueError("Ollama chat response must contain message")
    return dict(message)


def build_ollama_generate_request(
    request: RunRequest,
    *,
    model_id: str,
    generation_settings: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    body = _settings(generation_settings)
    body.update(
        {
            "model": _model_id(model_id),
            "prompt": _prompt_from_task(request),
            "stream": False,
        }
    )
    return body


def parse_ollama_generate_response(value: Any) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError("Ollama generate response must be an object")
    if not isinstance(value.get("response"), str):
        raise ValueError("Ollama generate response must contain response text")
    return {
        "response": value["response"],
        "done": value.get("done"),
        "done_reason": value.get("done_reason"),
    }


def build_openai_compatible_chat_request(
    request: RunRequest,
    *,
    model_id: str,
    generation_settings: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    body = _settings(generation_settings)
    body.update(
        {
            "model": _model_id(model_id),
            "messages": _messages_from_task(request),
            "stream": False,
        }
    )
    return body


def parse_openai_compatible_chat_response(value: Any) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError("chat completion response must be an object")
    choices = value.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ValueError("chat completion response must contain choices")
    first = choices[0]
    if not isinstance(first, Mapping) or not isinstance(first.get("message"), Mapping):
        raise ValueError("chat completion choice must contain message")
    return dict(first["message"])


def create_ollama_chat_adapter(
    endpoint_url: str,
    *,
    model_id: str,
    subject: Mapping[str, Any] | None = None,
    generation_settings: Mapping[str, Any] | None = None,
    allow_network: bool = False,
    timeout_seconds: float = 30.0,
) -> HttpJsonAdapter:
    return HttpJsonAdapter(
        HttpJsonConfig(
            endpoint_url=endpoint_url,
            adapter_id="ollama.chat.json",
            adapter_revision="r1",
            subject=dict(subject or {"model_id": model_id}),
            request_builder=lambda request: build_ollama_chat_request(
                request,
                model_id=model_id,
                generation_settings=generation_settings,
            ),
            response_parser=parse_ollama_chat_response,
            allow_network=allow_network,
            timeout_seconds=timeout_seconds,
        )
    )


def create_ollama_generate_adapter(
    endpoint_url: str,
    *,
    model_id: str,
    subject: Mapping[str, Any] | None = None,
    generation_settings: Mapping[str, Any] | None = None,
    allow_network: bool = False,
    timeout_seconds: float = 30.0,
) -> HttpJsonAdapter:
    return HttpJsonAdapter(
        HttpJsonConfig(
            endpoint_url=endpoint_url,
            adapter_id="ollama.generate.json",
            adapter_revision="r1",
            subject=dict(subject or {"model_id": model_id}),
            request_builder=lambda request: build_ollama_generate_request(
                request,
                model_id=model_id,
                generation_settings=generation_settings,
            ),
            response_parser=parse_ollama_generate_response,
            allow_network=allow_network,
            timeout_seconds=timeout_seconds,
        )
    )


def create_openai_compatible_chat_adapter(
    endpoint_url: str,
    *,
    model_id: str,
    subject: Mapping[str, Any] | None = None,
    generation_settings: Mapping[str, Any] | None = None,
    allow_network: bool = False,
    timeout_seconds: float = 30.0,
) -> HttpJsonAdapter:
    return HttpJsonAdapter(
        HttpJsonConfig(
            endpoint_url=endpoint_url,
            adapter_id="openai-compatible.chat.json",
            adapter_revision="r1",
            subject=dict(subject or {"model_id": model_id}),
            request_builder=lambda request: build_openai_compatible_chat_request(
                request,
                model_id=model_id,
                generation_settings=generation_settings,
            ),
            response_parser=parse_openai_compatible_chat_response,
            allow_network=allow_network,
            timeout_seconds=timeout_seconds,
        )
    )
