"""The only place that talks to a chat model. Personal details are redacted before they leave."""
import json
import logging
from collections.abc import AsyncIterator, Sequence

from openai import AsyncOpenAI

from app.config import settings
from app.services.redaction import redact, request_names, restore, restore_stream

logger = logging.getLogger(__name__)

# The model's reasoning tokens count against max_tokens, so a small budget returns nothing
MIN_MAX_TOKENS = 2048


class LLMUnavailable(Exception):
    """The model could not give a complete reply."""


class LLMService:
    def __init__(self):
        self.client = AsyncOpenAI(
            base_url=settings.SARVAM_BASE_URL,
            api_key=settings.SARVAM_API_KEY or "dummy_key_to_bypass_init",
            timeout=30,
        )

    async def complete(
        self,
        messages: list[dict],
        system_prompt: str = "",
        *,
        json_mode: bool = False,
        max_tokens: int = MIN_MAX_TOKENS,
        temperature: float = 0.0,
        names: Sequence[str] = (),
    ) -> str:
        request, mapping = self._build_request(
            messages, system_prompt, json_mode, max_tokens, temperature, names
        )
        try:
            response = await self.client.chat.completions.create(**request)
            choice = response.choices[0]
            content = choice.message.content
        except Exception as e:
            logger.error(f"LLM call failed: {self._describe(e)}")
            raise LLMUnavailable("LLM call failed") from e
        self._check_complete(content, choice.finish_reason)
        return restore(content, mapping)

    async def complete_stream(
        self,
        messages: list[dict],
        system_prompt: str,
        *,
        json_mode: bool = True,
        names: Sequence[str] = (),
    ) -> AsyncIterator[str]:
        request, mapping = self._build_request(
            messages, system_prompt, json_mode, MIN_MAX_TOKENS, 0.0, names
        )
        async for text in restore_stream(self._stream(request), mapping):
            yield text

    async def _stream(self, request: dict) -> AsyncIterator[str]:
        content, finish_reason = "", None
        try:
            stream = await self.client.chat.completions.create(**request, stream=True)
            async for chunk in stream:
                if not chunk.choices:  # the usage chunk
                    continue
                choice = chunk.choices[0]
                finish_reason = choice.finish_reason or finish_reason
                if choice.delta.content:
                    content += choice.delta.content
                    yield choice.delta.content
        except Exception as e:
            logger.error(f"LLM stream failed: {self._describe(e)}")
            raise LLMUnavailable("LLM stream failed") from e
        self._check_complete(content, finish_reason)

    @staticmethod
    def _build_request(messages, system_prompt, json_mode, max_tokens, temperature, names):
        if system_prompt:
            messages = [{"role": "system", "content": system_prompt}, *messages]
        names = [*names, *request_names.get()]
        # Inside JSON a name with quotes is written escaped, so look for that form too
        escaped = {e: n for n in names if (e := json.dumps(n, ensure_ascii=False)[1:-1]) != n}
        texts, mapping = redact([m["content"] for m in messages], [*names, *escaped])
        mapping = {k: escaped.get(v, v) for k, v in mapping.items()}
        request = {
            "model": settings.SARVAM_MODEL,
            "messages": [{**m, "content": text} for m, text in zip(messages, texts)],
            "max_tokens": max(max_tokens, MIN_MAX_TOKENS),
            "temperature": temperature,
            "reasoning_effort": "low",
        }
        if json_mode:
            request["response_format"] = {"type": "json_object"}
            # Restored values land inside JSON strings, so escape them
            mapping = {k: json.dumps(v, ensure_ascii=False)[1:-1] for k, v in mapping.items()}
        return request, mapping

    @staticmethod
    def _describe(error: Exception) -> str:
        """Type and status only: a provider's error body can echo the request text."""
        return f"{type(error).__name__} (status {getattr(error, 'status_code', None)})"

    @staticmethod
    def _check_complete(content: str | None, finish_reason: str | None) -> None:
        # "length" means the token budget ran out: the reply is missing or cut off
        if finish_reason == "length" or not (content and content.strip()):
            logger.error(f"LLM reply unusable (finish_reason={finish_reason})")
            raise LLMUnavailable("LLM reply was empty or cut off")


llm_service = LLMService()
