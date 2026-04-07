"""LLM configuration for lesson and reasoning tasks."""

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_anthropic import ChatAnthropic


def create_gemini_flash() -> ChatGoogleGenerativeAI:
    """Create a Gemini 2.5 Flash chat model for fast lesson interactions.

    Requires GOOGLE_API_KEY environment variable.
    """
    return ChatGoogleGenerativeAI(
        model="gemini-2.5-flash",
        temperature=0.7,
        max_output_tokens=256,
    )


def create_claude() -> ChatAnthropic:
    """Create a Claude model for complex reasoning tasks
    (e.g. curriculum planning, proficiency assessment).

    Requires ANTHROPIC_API_KEY environment variable.
    """
    return ChatAnthropic(
        model="claude-sonnet-4-20250514",
        temperature=0.5,
        max_tokens=512,
    )
