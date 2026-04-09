"""LLM configuration for lesson and reasoning tasks.

Supports multiple providers with automatic fallback on rate limits.
Set LLM_PROVIDER in .env to one of: groq, gemini, claude, auto (default).
"""

import logging
import os

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_anthropic import ChatAnthropic
from langchain_groq import ChatGroq

logger = logging.getLogger(__name__)

# Which LLM to use for conversational turns
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "auto").lower()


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


def create_groq() -> ChatGroq:
    """Create a Groq chat model — Llama 3.3 70B by default.

    Requires GROQ_API_KEY. Free tier allows ~14k requests/day.
    Model can be overridden with GROQ_MODEL env var.
    """
    api_key = os.getenv("GROQ_API_KEY")
    model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    return ChatGroq(
        model=model,
        temperature=0.7,
        max_tokens=512,
        api_key=api_key,
    )


class FallbackLLM:
    """Wrapper that tries providers in order, falling back on rate limit errors."""

    def __init__(self, providers: list[str]):
        self._provider_names = providers
        self._current = 0
        self._instances: dict[str, object] = {}

    def _get(self, name: str):
        if name not in self._instances:
            factories = {
                "groq": create_groq,
                "gemini": create_gemini_flash,
                "claude": create_claude,
            }
            self._instances[name] = factories[name]()
            logger.info(f"Initialized LLM provider: {name}")
        return self._instances[name]

    async def ainvoke(self, messages, **kwargs):
        last_error = None
        for i in range(self._current, len(self._provider_names)):
            name = self._provider_names[i]
            try:
                llm = self._get(name)
                return await llm.ainvoke(messages, **kwargs)
            except Exception as e:
                err_str = str(e).lower()
                is_rate_limit = (
                    "429" in err_str
                    or "resource_exhausted" in err_str
                    or "rate" in err_str
                    or "quota" in err_str
                    or "credit balance" in err_str
                )
                if is_rate_limit and i + 1 < len(self._provider_names):
                    logger.warning(f"{name} unavailable ({type(e).__name__}), falling back to {self._provider_names[i+1]}")
                    self._current = i + 1
                    last_error = e
                    continue
                raise
        if last_error:
            raise last_error


def create_conversation_llm():
    """Create the primary LLM for conversational turns.

    Respects LLM_PROVIDER env var. Modes:
      - "groq": use Groq directly
      - "gemini": use Gemini directly
      - "claude": use Claude directly
      - "auto" (default): try providers in order based on available API keys
    """
    if LLM_PROVIDER == "groq":
        return create_groq()
    if LLM_PROVIDER == "gemini":
        return create_gemini_flash()
    if LLM_PROVIDER == "claude":
        return create_claude()

    # Auto: prefer Groq (generous free tier), then Gemini, then Claude
    providers = []
    if os.getenv("GROQ_API_KEY"):
        providers.append("groq")
    if os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"):
        providers.append("gemini")
    if os.getenv("ANTHROPIC_API_KEY"):
        providers.append("claude")

    if not providers:
        raise RuntimeError("No LLM API keys configured. Set GROQ_API_KEY, GEMINI_API_KEY, or ANTHROPIC_API_KEY.")

    return FallbackLLM(providers)
