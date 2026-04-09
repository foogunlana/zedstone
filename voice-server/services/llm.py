"""LLM configuration for lesson and reasoning tasks.

Supports Gemini 2.5 Flash (default) with automatic fallback to Claude
when rate-limited. Set LLM_PROVIDER=claude in .env to use Claude directly.
"""

import logging
import os

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_anthropic import ChatAnthropic

logger = logging.getLogger(__name__)

# Which LLM to use for conversational turns: "gemini" or "claude"
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").lower()


def create_gemini_flash() -> ChatGoogleGenerativeAI:
    """Create a Gemini Flash chat model for fast lesson interactions."""
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    return ChatGoogleGenerativeAI(
        model=model,
        temperature=0.7,
        max_output_tokens=512,
        google_api_key=api_key,
    )


def create_claude() -> ChatAnthropic:
    """Create a Claude model for complex reasoning or as fallback."""
    return ChatAnthropic(
        model="claude-sonnet-4-20250514",
        temperature=0.7,
        max_tokens=512,
    )


class FallbackLLM:
    """Wrapper that tries Gemini first, falls back to Claude on rate limit errors."""

    def __init__(self):
        self._primary = create_gemini_flash()
        self._fallback = None  # lazy-init Claude only if needed
        self._use_fallback = False

    async def ainvoke(self, messages, **kwargs):
        if self._use_fallback:
            return await self._get_fallback().ainvoke(messages, **kwargs)

        try:
            return await self._primary.ainvoke(messages, **kwargs)
        except Exception as e:
            err_str = str(e)
            if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "rate" in err_str.lower():
                logger.warning("Gemini rate-limited, falling back to Claude")
                self._use_fallback = True
                return await self._get_fallback().ainvoke(messages, **kwargs)
            raise

    def _get_fallback(self):
        if self._fallback is None:
            self._fallback = create_claude()
        return self._fallback


def create_conversation_llm():
    """Create the primary LLM for conversational turns.

    Respects LLM_PROVIDER env var. Defaults to Gemini with Claude fallback.
    """
    if LLM_PROVIDER == "claude":
        logger.info("Using Claude as conversation LLM")
        return create_claude()
    elif LLM_PROVIDER == "gemini":
        return create_gemini_flash()
    else:
        # Auto mode: try Gemini, fall back to Claude
        return FallbackLLM()
