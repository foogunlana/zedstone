"""LangGraph onboarding graph — drives the first call with a new learner.

Nodes: onboarding_greeting -> assessment -> goals -> persona_selection -> first_lesson
Each node supports multi-turn conversation within its phase before advancing.
"""

from __future__ import annotations

import pathlib
from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from langchain_core.messages import HumanMessage, SystemMessage

from graphs.utils import META_INSTRUCTIONS, parse_structured_response
from services.llm import create_conversation_llm, create_claude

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
    phase_turn_count: int  # turns spent in current phase


# Max turns allowed in each phase before forcing advance
MAX_TURNS_PER_PHASE = {
    "ONBOARDING_GREETING": 2,
    "ASSESSMENT": 4,
    "GOALS": 3,
    "PERSONA_SELECTION": 3,
    "FIRST_LESSON": 4,
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_history_messages(state: OnboardingState, limit: int = 10) -> list:
    """Build message list from conversation history."""
    messages = []
    for msg in state.get("conversation_history", [])[-limit:]:
        if msg["role"] == "assistant":
            messages.append(SystemMessage(content=f"[You previously said]: {msg['content']}"))
        else:
            messages.append(HumanMessage(content=msg["content"]))
    return messages


def _should_force_advance(state: OnboardingState) -> bool:
    """Check if we've hit the max turns for the current phase."""
    phase = state.get("current_phase", "ONBOARDING_GREETING")
    turn_count = state.get("phase_turn_count", 0)
    return turn_count >= MAX_TURNS_PER_PHASE.get(phase, 5)


def _turn_count_hint(state: OnboardingState) -> str:
    """Generate a prompt hint about turn count pressure."""
    phase = state.get("current_phase", "ONBOARDING_GREETING")
    turn_count = state.get("phase_turn_count", 0)
    max_turns = MAX_TURNS_PER_PHASE.get(phase, 5)
    remaining = max_turns - turn_count
    if remaining <= 1:
        return f"\n\nURGENT: This is exchange {turn_count + 1} of {max_turns} in this phase. You MUST set advance=true now and move on."
    elif remaining == 2:
        return f"\n\nYou are on exchange {turn_count + 1} of {max_turns}. Consider advancing soon."
    return f"\n\nYou are on exchange {turn_count + 1} of {max_turns} in this phase."


# ---------------------------------------------------------------------------
# Node implementations
# ---------------------------------------------------------------------------

async def onboarding_greeting(state: OnboardingState) -> dict:
    """Welcome a brand-new caller and get their name."""
    transcript = state.get("transcript", "")
    learner_name = state.get("learner_name", "")

    llm = create_conversation_llm()
    base_prompt = (PROMPTS_DIR / "base_system.txt").read_text()

    system_content = (
        f"{base_prompt}\n\n"
        "You are greeting a BRAND NEW student for the first time. "
        "You don't know anything about them yet. Your job right now:\n"
        "1. Welcome them warmly to Zedstone\n"
        "2. Introduce yourself briefly (you're their Italian tutor)\n"
        "3. Ask their name\n"
        "4. If they already told you their name, acknowledge it warmly\n\n"
        "Be warm, excited, and make them feel this is going to be fun. "
        "Use mostly English right now since you don't know their level. "
        "Sprinkle in just a tiny bit of Italian (like 'Ciao!' or 'Benvenuto!').\n\n"
        f"Known so far: name={learner_name or 'unknown'}\n\n"
        f"{META_INSTRUCTIONS}\n"
        "REQUIRED extracted fields: {\"name\": \"their name\"} once they tell you.\n"
        "Set advance=true once you know their name and have welcomed them.\n"
        "When advance=true, extracted MUST contain {\"name\": \"TheirName\"}."
        f"{_turn_count_hint(state)}"
    )

    messages = [SystemMessage(content=system_content)]
    messages.extend(_build_history_messages(state))

    if transcript:
        messages.append(HumanMessage(content=transcript))
    elif not any(isinstance(m, HumanMessage) for m in messages):
        messages.append(HumanMessage(content="[The learner just connected to the call. Greet them warmly.]"))

    response = await llm.ainvoke(messages)
    text, meta = parse_structured_response(response.content)

    extracted = meta.get("extracted", {})
    new_name = extracted.get("name", "") or learner_name
    llm_advance = meta.get("advance", False)
    force = _should_force_advance(state)
    advance = (llm_advance and new_name) or force

    result = {
        "response_text": text,
        "next_phase": "ASSESSMENT" if advance else "ONBOARDING_GREETING",
        "phase_turn_count": 0 if advance else state.get("phase_turn_count", 0) + 1,
    }
    if new_name:
        result["learner_name"] = new_name

    return result


async def assessment(state: OnboardingState) -> dict:
    """Assess the new learner's current Italian level through conversation."""
    transcript = state.get("transcript", "")
    learner_name = state.get("learner_name", "there")
    detected_level = state.get("detected_level", "")

    llm = create_conversation_llm()
    base_prompt = (PROMPTS_DIR / "base_system.txt").read_text()

    system_content = (
        f"{base_prompt}\n\n"
        f"You are in the ASSESSMENT phase with a new student named {learner_name}. "
        "Your job: figure out their Italian level through natural conversation.\n\n"
        "Strategy:\n"
        "- Start with simple Italian: 'Come stai?' 'Di dove sei?'\n"
        "- If they understand, try harder: 'Cosa fai nella vita?' 'Raccontami della tua settimana'\n"
        "- If they struggle, switch to more English and simpler Italian\n"
        "- Listen for: vocabulary range, verb tense accuracy, pronunciation cues, "
        "hesitation, self-correction, avoidance patterns\n"
        "- Ask them to try responding in Italian if they can\n"
        "- Be encouraging regardless of level!\n\n"
        "Level guide:\n"
        "- A1: Knows almost nothing, basic greetings at most\n"
        "- A2: Can handle basic social exchanges, simple present tense\n"
        "- B1: Can discuss familiar topics, past tense, some future\n"
        "- B2: Can handle most situations, good range of tenses\n"
        "- C1: Fluent with occasional errors, complex grammar\n"
        "- C2: Near-native\n\n"
        f"Current assessment so far: {detected_level or 'not yet determined'}\n\n"
        f"{META_INSTRUCTIONS}\n"
        "REQUIRED extracted fields: {\"level\": \"A1\"} (or A2, B1, B2, C1, C2).\n"
        "You MUST include your best level estimate in extracted on EVERY turn.\n"
        "Set advance=true after 2-3 exchanges when you have a reasonable estimate.\n"
        "When advance=true, extracted MUST contain {\"level\": \"XX\"}."
        f"{_turn_count_hint(state)}"
    )

    messages = [SystemMessage(content=system_content)]
    messages.extend(_build_history_messages(state))
    if transcript:
        messages.append(HumanMessage(content=transcript))
    elif not any(isinstance(m, HumanMessage) for m in messages):
        messages.append(HumanMessage(content=f"[{learner_name} is ready for assessment. Start the conversation.]"))

    response = await llm.ainvoke(messages)
    text, meta = parse_structured_response(response.content)

    extracted = meta.get("extracted", {})
    new_level = extracted.get("level", "") or detected_level
    llm_advance = meta.get("advance", False)
    force = _should_force_advance(state)
    advance = llm_advance or force

    # If forcing advance without a level, default to A2
    if advance and not new_level:
        new_level = "A2"

    result = {
        "response_text": text,
        "next_phase": "GOALS" if advance else "ASSESSMENT",
        "phase_turn_count": 0 if advance else state.get("phase_turn_count", 0) + 1,
    }
    if new_level:
        result["detected_level"] = new_level

    return result


async def goals(state: OnboardingState) -> dict:
    """Ask the learner about their goals for learning Italian."""
    transcript = state.get("transcript", "")
    learner_name = state.get("learner_name", "there")
    detected_level = state.get("detected_level", "A1")
    stated_goals = state.get("stated_goals", [])

    llm = create_conversation_llm()
    base_prompt = (PROMPTS_DIR / "base_system.txt").read_text()

    system_content = (
        f"{base_prompt}\n\n"
        f"You are in the GOALS phase with {learner_name} (level: {detected_level}). "
        "Ask about their goals and motivations:\n"
        "- Why are they learning Italian? (travel, family, work, culture, love, food?)\n"
        "- Any upcoming trip or deadline?\n"
        "- How often can they practice?\n"
        "- What are they most excited about?\n\n"
        "Be genuinely curious. Connect with their motivation. "
        "This information shapes their entire curriculum.\n\n"
        f"Goals captured so far: {stated_goals}\n\n"
        f"{META_INSTRUCTIONS}\n"
        "REQUIRED extracted fields: {\"goals\": [\"travel\", \"family\", etc.]}\n"
        "You MUST include goals in extracted on EVERY turn where the learner mentions them.\n"
        "Set advance=true after 1-2 exchanges when you understand their motivation.\n"
        "When advance=true, extracted MUST contain {\"goals\": [...]}."
        f"{_turn_count_hint(state)}"
    )

    messages = [SystemMessage(content=system_content)]
    messages.extend(_build_history_messages(state))
    if transcript:
        messages.append(HumanMessage(content=transcript))
    elif not any(isinstance(m, HumanMessage) for m in messages):
        messages.append(HumanMessage(content=f"[Transition to asking about {learner_name}'s goals.]"))

    response = await llm.ainvoke(messages)
    text, meta = parse_structured_response(response.content)

    extracted = meta.get("extracted", {})
    new_goals = extracted.get("goals", [])
    if new_goals:
        stated_goals = list(set(stated_goals + new_goals))
    llm_advance = meta.get("advance", False)
    force = _should_force_advance(state)
    advance = llm_advance or force

    result = {
        "response_text": text,
        "next_phase": "PERSONA_SELECTION" if advance else "GOALS",
        "phase_turn_count": 0 if advance else state.get("phase_turn_count", 0) + 1,
    }
    if stated_goals:
        result["stated_goals"] = stated_goals

    return result


async def persona_selection(state: OnboardingState) -> dict:
    """Help the learner pick a tutor persona that fits their style."""
    transcript = state.get("transcript", "")
    learner_name = state.get("learner_name", "there")
    detected_level = state.get("detected_level", "A1")
    stated_goals = state.get("stated_goals", [])
    selected_persona = state.get("selected_persona", "")

    llm = create_conversation_llm()
    base_prompt = (PROMPTS_DIR / "base_system.txt").read_text()

    system_content = (
        f"{base_prompt}\n\n"
        f"You are in the PERSONA_SELECTION phase with {learner_name} "
        f"(level: {detected_level}, goals: {stated_goals}). "
        "Help them choose their tutor personality:\n\n"
        "- **Marco**: Relaxed Roman, loves football and carbonara, learns through chatting and humor. "
        "Great for building confidence.\n"
        "- **Sofia**: Elegant Florentine, art and literature lover, balanced and methodical. "
        "Good all-rounder.\n"
        "- **Luca**: Fast-paced Milanese, business-oriented, pushes harder. "
        "For ambitious learners.\n"
        "- **Giulia**: Warm Neapolitan nonna, incredibly patient and encouraging. "
        "Perfect for beginners or anxious learners.\n"
        "- **Alessio**: Direct Turinese intellectual, demands precision. "
        "For serious advanced learners.\n\n"
        "Describe them in a fun, engaging way. Based on their level and goals, "
        "suggest which 1-2 might be best for them, but let them choose.\n\n"
        f"Selection so far: {selected_persona or 'none yet'}\n\n"
        f"{META_INSTRUCTIONS}\n"
        "REQUIRED extracted fields: {\"persona\": \"marco\"} (lowercase ID).\n"
        "Valid persona IDs: marco, sofia, luca, giulia, alessio\n"
        "Include your recommendation in extracted even before they choose.\n"
        "Set advance=true once they've picked a persona.\n"
        "When advance=true, extracted MUST contain {\"persona\": \"chosen_id\"}."
        f"{_turn_count_hint(state)}"
    )

    messages = [SystemMessage(content=system_content)]
    messages.extend(_build_history_messages(state))
    if transcript:
        messages.append(HumanMessage(content=transcript))
    elif not any(isinstance(m, HumanMessage) for m in messages):
        messages.append(HumanMessage(content=f"[Transition to persona selection for {learner_name}.]"))

    response = await llm.ainvoke(messages)
    text, meta = parse_structured_response(response.content)

    extracted = meta.get("extracted", {})
    new_persona = extracted.get("persona", "").lower()
    valid_personas = {"marco", "sofia", "luca", "giulia", "alessio"}
    if new_persona in valid_personas:
        selected_persona = new_persona

    llm_advance = meta.get("advance", False) and selected_persona
    force = _should_force_advance(state)
    # If forced without selection, default to sofia (balanced)
    if force and not selected_persona:
        selected_persona = "sofia"
    advance = llm_advance or force

    result = {
        "response_text": text,
        "next_phase": "FIRST_LESSON" if advance else "PERSONA_SELECTION",
        "phase_turn_count": 0 if advance else state.get("phase_turn_count", 0) + 1,
    }
    if selected_persona:
        result["selected_persona"] = selected_persona

    return result


async def first_lesson(state: OnboardingState) -> dict:
    """Transition into the very first mini-lesson."""
    transcript = state.get("transcript", "")
    learner_name = state.get("learner_name", "there")
    detected_level = state.get("detected_level", "A1")
    selected_persona = state.get("selected_persona", "marco")

    llm = create_conversation_llm()
    base_prompt = (PROMPTS_DIR / "base_system.txt").read_text()
    persona_file = PROMPTS_DIR / f"{selected_persona}.txt"
    persona_prompt = persona_file.read_text() if persona_file.exists() else ""

    system_content = (
        f"{base_prompt}\n\n{persona_prompt}\n\n"
        f"You are now fully in character as {selected_persona.title()}, "
        f"teaching {learner_name} (level: {detected_level}). "
        "This is their VERY FIRST mini-lesson! Make it:\n"
        "- Fun and light — they should feel successful\n"
        "- Practical — teach something they can use immediately "
        "(greetings, ordering coffee, basic introductions)\n"
        "- Brief — this is just a taste of what's coming\n\n"
        "End by telling them what they did well, what you'll work on next time, "
        "and that you look forward to the next call.\n\n"
        f"{META_INSTRUCTIONS}\n"
        'For "extracted", include: {"vocab_introduced": ["ciao", "buongiorno"]} '
        "for any Italian words you taught.\n"
        "Set advance=true after 2-3 exchanges of mini-lesson content, "
        "then wrap up warmly."
        f"{_turn_count_hint(state)}"
    )

    messages = [SystemMessage(content=system_content)]
    messages.extend(_build_history_messages(state))
    if transcript:
        messages.append(HumanMessage(content=transcript))
    elif not any(isinstance(m, HumanMessage) for m in messages):
        messages.append(HumanMessage(content=f"[Start the first mini-lesson with {learner_name} as {selected_persona.title()}.]"))

    response = await llm.ainvoke(messages)
    text, meta = parse_structured_response(response.content)

    llm_advance = meta.get("advance", False)
    force = _should_force_advance(state)
    advance = llm_advance or force

    return {
        "response_text": text,
        "next_phase": "END" if advance else "FIRST_LESSON",
        "phase_turn_count": 0 if advance else state.get("phase_turn_count", 0) + 1,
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

    builder.add_node("onboarding_greeting", onboarding_greeting)
    builder.add_node("assessment", assessment)
    builder.add_node("goals", goals)
    builder.add_node("persona_selection", persona_selection)
    builder.add_node("first_lesson", first_lesson)

    builder.add_conditional_edges(START, route_by_onboarding_phase)

    builder.add_edge("onboarding_greeting", END)
    builder.add_edge("assessment", END)
    builder.add_edge("goals", END)
    builder.add_edge("persona_selection", END)
    builder.add_edge("first_lesson", END)

    return builder.compile()


# Pre-compiled graph instance
onboarding_graph = build_onboarding_graph()
