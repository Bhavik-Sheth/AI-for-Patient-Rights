import openai
from openai import AsyncOpenAI
import groq
from app.config import settings
import logging
from typing import AsyncGenerator
import json

logger = logging.getLogger(__name__)

class LLMService:
    def __init__(self):
        # NIM Primary
        self.nim_client = AsyncOpenAI(
            base_url=settings.NIM_BASE_URL,
            api_key=settings.NVIDIA_NIM_API_KEY or "dummy_key_to_bypass_init"
        )
        self.nim_model = settings.NIM_MODEL
        
        # Groq Fallback
        self.groq_client = groq.AsyncGroq(
            api_key=settings.GROQ_API_KEY or "dummy_key_to_bypass_init"
        )
        self.groq_model = settings.GROQ_MODEL

    async def complete_stream(self, messages: list[dict], system_prompt: str) -> AsyncGenerator[str, None]:
        full_messages = [{"role": "system", "content": system_prompt}] + messages
        
        try:
            # Try NIM first
            logger.info(f"Attempting LLM call via NIM ({self.nim_model})")
            stream = await self.nim_client.chat.completions.create(
                model=self.nim_model,
                messages=full_messages,
                stream=True,
                response_format={"type": "json_object"} # Require JSON output
            )
            async for chunk in stream:
                if chunk.choices[0].delta.content is not None:
                    yield chunk.choices[0].delta.content
                    
        except Exception as e:
            logger.warning(f"NIM failed: {str(e)}. Falling back to Groq.")
            try:
                # Fallback to Groq
                logger.info(f"Attempting LLM call via Groq ({self.groq_model})")
                stream = await self.groq_client.chat.completions.create(
                    model=self.groq_model,
                    messages=full_messages,
                    stream=True,
                    response_format={"type": "json_object"}
                )
                async for chunk in stream:
                    if chunk.choices[0].delta.content is not None:
                        yield chunk.choices[0].delta.content
            except Exception as groq_e:
                logger.error(f"Both NIM and Groq failed. Groq error: {str(groq_e)}")
                yield json.dumps({
                    "error": "LLM services unavailable",
                    "details": str(groq_e)
                })

llm_service = LLMService()
