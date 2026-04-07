"""LangGraph onboarding graph — drives the first call with a new learner.

Nodes: onboarding_greeting -> assessment -> goals -> persona_selection -> first_lesson
Guides the learner through initial setup, determining their level and preferences.
"""

from __future__ import annotations

import pathlib
from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from langchain_core.messages import HumanMessage, SystemMessage

from services.llm import create_gemini_flash

PROMPTS_DIR = pathlib.Path(__file__).resolve().parent.parent / "prompts"


# ---------------------------------------------------------------------------
# Onboarding-specific state
# ---------------------------------------------------------------------------

class OnboardingState(TypedDict):
    """State for the onboarding graph."""

    transcript: str
    phone_number: str
    current_phase: str  # ONBOARDING_GREETING, ASSESSMENT, GOALS, PERSONA_SELECTION, FIRST_LESSON
    learner_name: str
    detected_level: str
    stated_goals: list
    selected_persona: str
    conversation_history: list
    response_text: str
    next_phase: str


# ---------------------------------------------------------------------------
# Node implementations
# ---------------------------------------------------------------------------

async def onboarding_greeting(state: OnboardingState) -> dict:
    """Welcome a brand-new caller and start gathering basic info."""
    transcript = state.get("transcript", "")

    llm = create_gemini_flash()

    base_prompt = (PROMPTS_DIR / "base_system.txt").read_text()

    system_content = (
        f"{base_prompt}\n\n"
        "You are greeting a BRAND NEW student for the first time. "
        "You don't know anything about them yet. Your job right now:\n"
        "1. Welcome them warmly to Zedstone\n"
        "2. Introduce yourself briefly (you're their Italian tutor)\n"
        "3. Ask their name\n"
        "4. If they already told you their name, acknowledge it and ask if they've "
        "studied any Italian before\n\n"
        "Be warm, excited, and make them feel this is going to be fun. "
        "Use mostly English right now since you don't know their level. "
        "Sprinkle in just a tiny bit of Italian (like 'Ciao!' or 'Benvenuto!')."
    )

    messages = [SystemMessage(content=system_content)]

    # Include conversation history
    for msg in state.get("conversation_history", []):
        if msg["role"] == "assistant":
            messages.append(SystemMessage(content=f"[You previously said]: {msg['content']}"))
        else:
            messages.append(HumanMessage(content=msg["content"]))

    if transcript:
        messages.append(HumanMessage(content=transcript))

    response = await llm.ainvoke(messages)

    return {
        "response_text": response.content,
        "next_phase": "ASSESSMENT",
    }


async def assessment(state: OnboardingState) -> dict:
    """Assess the new learner's current Italian level through conversation."""
    # TODO: Implement assessment node
    # - Have a brief conversation mixing Italian and English
    # - Gradually increase Italian complexity to find their ceiling
    # - Detect comprehension level, vocabulary range, grammar accuracy
    # - Set detected_level based on assessment
    transcript = state.get("transcript", "")

    llm = create_gemini_flash()
    base_prompt = (PROMPTS_DIR / "base_system.txt").read_text()

    system_content = (
        f"{base_prompt}\n\n"
        "You are in the ASSESSMENT phase with a new student. "
        f"Their name is {state.get('learner_name', 'there')}. "
        "Your job: figure out their Italian level through natural conversation. "
        "Start with simple Italian phrases and see if they understand. "
        "Gradually increase complexity. Ask them to respond in Italian if they can. "
        "Be encouraging regardless of their level."
    )

    messages = [SystemMessage(content=system_content)]
    for msg in state.get("conversation_history", [])[-8:]:
        if msg["role"] == "assistant":
            messages.append(SystemMessage(content=f"[You previously said]: {msg['content']}"))
        else:
            messages.append(HumanMessage(content=msg["content"]))
    if transcript:
        messages.append(HumanMessage(content=transcript))

    response = await llm.ainvoke(messages)

    return {
        "response_text": response.content,
        "next_phase": "GOALS",
        "detected_level": "A1",  # TODO: actually detect from conversation
    }


async def goals(state: OnboardingState) -> dict:
    """Ask the learner about their goals for learning Italian."""
    # TODO: Implement goals node
    # - Ask what they want to achieve (travel, work, family, culture, etc.)
    # - Ask about their timeline and commitment level
    # - Use this to shape the curriculum plan
    transcript = state.get("transcript", "")

    llm = create_gemini_flash()
    base_prompt = (PROMPTS_DIR / "base_system.txt").read_text()

    system_content = (
        f"{base_prompt}\n\n"
        "You are in the GOALS phase with a new student. "
        f"Their name is {state.get('learner_name', 'there')}. "
        f"Their estimated level is {state.get('detected_level', 'beginner')}. "
        "Ask about their goals: Why Italian? Travel? Family? Work? Culture? "
        "How often can they practice? Any trip planned? "
        "Be genuinely curious and connect with their motivation."
    )

    messages = [SystemMessage(content=system_content)]
    for msg in state.get("conversation_history", [])[-8:]:
        if msg["role"] == "assistant":
            messages.append(SystemMessage(content=f"[You previously said]: {msg['content']}"))
        else:
            messages.append(HumanMessage(content=msg["content"]))
    if transcript:
        messages.append(HumanMessage(content=transcript))

    response = await llm.ainvoke(messages)

    return {
        "response_text": response.content,
        "next_phase": "PERSONA_SELECTION",
        "stated_goals": [],  # TODO: extract goals from conversation
    }


async def persona_selection(state: OnboardingState) -> dict:
    """Help the learner pick a tutor persona that fits their style."""
    # TODO: Implement persona_selection node
    # - Based on their level and goals, suggest 2-3 persona options
    # - Briefly describe each persona's personality and teaching style
    # - Let the learner pick, or recommend one based on their profile
    transcript = state.get("transcript", "")

    llm = create_gemini_flash()
    base_prompt = (PROMPTS_DIR / "base_system.txt").read_text()

    system_content = (
        f"{base_prompt}\n\n"
        "You are in the PERSONA_SELECTION phase. "
        f"The student's name is {state.get('learner_name', 'there')}. "
        f"Their level is {state.get('detected_level', 'beginner')}. "
        "Now help them choose their tutor personality. Briefly describe the options:\n"
        "- Marco: Relaxed Roman, jokes and carbonara, learns through chatting\n"
        "- Sofia: Elegant Florentine, art and culture lover, balanced teaching\n"
        "- Luca: Fast-paced Milanese, business-oriented, pushes harder\n"
        "- Giulia: Warm Neapolitan nonna, incredibly patient and encouraging\n"
        "- Alessio: Direct Turinese, demands precision and discipline\n\n"
        "Ask which style appeals to them. If they seem unsure, recommend one "
        "based on what you know about them."
    )

    messages = [SystemMessage(content=system_content)]
    for msg in state.get("conversation_history", [])[-8:]:
        if msg["role"] == "assistant":
            messages.append(SystemMessage(content=f"[You previously said]: {msg['content']}"))
        else:
            messages.append(HumanMessage(content=msg["content"]))
    if transcript:
        messages.append(HumanMessage(content=transcript))

    response = await llm.ainvoke(messages)

    return {
        "response_text": response.content,
        "next_phase": "FIRST_LESSON",
        "selected_persona": "marco",  # TODO: extract choice from conversation
    }


async def first_lesson(state: OnboardingState) -> dict:
    """Transition into the very first mini-lesson."""
    # TODO: Implement first_lesson node
    # - Smoothly transition from onboarding into actual learning
    # - Start with something simple and fun based on their level
    # - Make them feel successful by the end of this first interaction
    transcript = state.get("transcript", "")

    llm = create_gemini_flash()
    persona_id = state.get("selected_persona", "marco")
    base_prompt = (PROMPTS_DIR / "base_system.txt").read_text()
    persona_file = PROMPTS_DIR / f"{persona_id}.txt"
    persona_prompt = persona_file.read_text() if persona_file.exists() else ""

    system_content = (
        f"{base_prompt}\n\n{persona_prompt}\n\n"
        f"The student's name is {state.get('learner_name', 'there')}. "
        f"Their level is {state.get('detected_level', 'beginner')}. "
        "This is their VERY FIRST mini-lesson. You are now fully in character "
        "as their chosen tutor. Start teaching them something simple and practical "
        "(greetings, ordering coffee, basic introductions). Make them feel "
        "successful. End by saying you look forward to the next call."
    )

    messages = [SystemMessage(content=system_content)]
    for msg in state.get("conversation_history", [])[-8:]:
        if msg["role"] == "assistant":
            messages.append(SystemMessage(content=f"[You previously said]: {msg['content']}"))
        else:
            messages.append(HumanMessage(content=msg["content"]))
    if transcript:
        messages.append(HumanMessage(content=transcript))

    response = await llm.ainvoke(messages)

    return {
        "response_text": response.content,
        "next_phase": "END",
    }


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------

def route_by_onboarding_phase(state: OnboardingState) -> str:
    """Route to the correct onboarding node based on current phase."""
    phase = state.get("current_phase", "ONBOARDING_GREETING")
    phase_to_node = {
        "ONBOARDING_GREETING": "onboarding_greeting",
        "ASSESSMENT": "assessment",
        "GOALS": "goals",
        "PERSONA_SELECTION": "persona_selection",
        "FIRST_LESSON": "first_lesson",
    }
    return phase_to_node.get(phase, "onboarding_greeting")


# ---------------------------------------------------------------------------
# Build and compile
# ---------------------------------------------------------------------------

def build_onboarding_graph() -> StateGraph:
    """Build and compile the onboarding LangGraph."""
    builder = StateGraph(OnboardingState)

    # Add nodes
    builder.add_node("onboarding_greeting", onboarding_greeting)
    builder.add_node("assessment", assessment)
    builder.add_node("goals", goals)
    builder.add_node("persona_selection", persona_selection)
    builder.add_node("first_lesson", first_lesson)

    # Entry: route to the correct phase
    builder.add_conditional_edges(START, route_by_onboarding_phase)

    # Each node terminates the invocation; the processor re-invokes with
    # updated phase on the next transcription.
    builder.add_edge("onboarding_greeting", END)
    builder.add_edge("assessment", END)
    builder.add_edge("goals", END)
    builder.add_edge("persona_selection", END)
    builder.add_edge("first_lesson", END)

    return builder.compile()


# Pre-compiled graph instance
onboarding_graph = build_onboarding_graph()
