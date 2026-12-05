"""The chat model behind extraction and the agent, chosen by LLM_PROVIDER (SPEC 3.8)."""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_openai import ChatOpenAI

from einvoice.config import Settings

# The client waits forever by default; in A5 live a Gemini free-tier call hung for over 5 minutes.
REQUEST_TIMEOUT_SECONDS = 120


class ReplayChatModel(BaseChatModel):
    """Answers with recorded messages in order, so tests and CI never call a provider."""

    responses: list[AIMessage]
    position: int = 0

    @classmethod
    def from_file(cls, path: Path) -> "ReplayChatModel":
        recorded = json.loads(path.read_text(encoding="utf-8"))["responses"]
        return cls(responses=[AIMessage(**response) for response in recorded])

    @property
    def _llm_type(self) -> str:
        return "replay"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "ReplayChatModel":
        return self

    def _generate(self, messages: list[BaseMessage], stop=None, run_manager=None, **kwargs):
        if self.position == len(self.responses):
            raise RuntimeError(f"replay has only {len(self.responses)} recorded responses")
        message = self.responses[self.position]
        self.position += 1
        return ChatResult(generations=[ChatGeneration(message=message)])


class SignedToolCallsChatOpenAI(ChatOpenAI):
    """ChatOpenAI that hands Gemini's thought signatures back with the tool calls they came with.

    Gemini 3 rejects a tool result unless its call carries the `extra_content` it was sent with
    (ai.google.dev/gemini-api/docs/thought-signatures), and langchain-openai drops that field.
    """

    def _create_chat_result(self, response, generation_info=None) -> ChatResult:
        result = super()._create_chat_result(response, generation_info)
        raw = response if isinstance(response, dict) else response.model_dump()
        for choice, generation in zip(raw["choices"], result.generations, strict=True):
            extra = {
                call["id"]: call["extra_content"]
                for call in choice["message"].get("tool_calls") or []
                if call.get("extra_content")
            }
            if extra:
                generation.message.additional_kwargs["extra_content"] = extra
        return result

    def _get_request_payload(self, input_, *, stop=None, **kwargs) -> dict:
        payload = super()._get_request_payload(input_, stop=stop, **kwargs)
        messages = self._convert_input(input_).to_messages()
        for message, sent in zip(messages, payload["messages"], strict=True):
            extra = message.additional_kwargs.get("extra_content", {})
            for call in sent.get("tool_calls", []):
                if call["id"] in extra:
                    call["extra_content"] = extra[call["id"]]
        return payload


def chat_model(settings: Settings, replay_file: Path | None = None) -> BaseChatModel:
    provider = settings.llm_provider
    if provider == "replay":
        if replay_file is None:
            raise ValueError("LLM_PROVIDER=replay needs a recorded replay file")
        return ReplayChatModel.from_file(replay_file)
    limiter = None
    if settings.llm_requests_per_minute:
        # A bucket of one spreads the calls evenly instead of sending a burst after a pause.
        limiter = InMemoryRateLimiter(
            requests_per_second=settings.llm_requests_per_minute / 60, max_bucket_size=1
        )
    if provider == "ollama":
        # Ollama serves the OpenAI API under /v1 and ignores the key, which the client requires.
        return ChatOpenAI(
            model=settings.llm_model,
            base_url=f"{settings.ollama_base_url}/v1",
            api_key="ollama",
            rate_limiter=limiter,
        )
    if provider == "openai":
        return SignedToolCallsChatOpenAI(
            model=settings.llm_model,
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            timeout=REQUEST_TIMEOUT_SECONDS,
            rate_limiter=limiter,
        )
    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model=settings.llm_model, api_key=settings.anthropic_api_key, rate_limiter=limiter
        )
    raise ValueError(f"unknown LLM_PROVIDER {provider!r}: use replay, ollama, openai or anthropic")


def complete(model: BaseChatModel, prompt: str) -> str:
    """The `complete(prompt) -> str` that extraction takes, on top of a chat model."""
    return model.invoke(prompt).text


def recorded(message: AIMessage) -> dict:
    """One response in the replay file format that `ReplayChatModel.from_file` reads."""
    return {"content": message.content, "tool_calls": message.tool_calls}
