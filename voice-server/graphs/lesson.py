"""LangGraph lesson graph — drives the structure of a returning-learner call.

Nodes: greeting -> review -> lesson_core -> free_practice -> wrap_up
Each node constructs an LLM prompt, calls Gemini 2.5 Flash, and returns
updated session state including the tutor's response text.
"""

from __future__ import annotations

import os
import pathlib
from typing import Annotated

from langgraph.graph import StateGraph, START, END
from langchain_core.messages import HumanMessage, SystemMessage

from graphs.shared_state import GraphInput, GraphOutput
from services.llm import create_gemini_flash

PROMPTS_DIR = pathlib.Path(__file__).resolve().parent.parent / "prompts"


def _load_system_prompt(persona_id: str) -> str:
    """Build the full system prompt from base + persona files."""
    base = (PROMPTS_DIR / "base_system.txt").read_text()
    persona_file = PROMPTS_DIR / f"{persona_id}.txt"
    persona = persona_file.read_text() if persona_file.exists() else ""
    return f"{base}\n\n{persona}"


# ---------------------------------------------------------------------------
# Graph state (superset of GraphInput + GraphOutput for internal routing)
# ---------------------------------------------------------------------------

class LessonGraphState(GraphInput, GraphOutput):
    """Combined state flowing through the lesson graph."""

    pass


# ---------------------------------------------------------------------------
# Node implementations
# ---------------------------------------------------------------------------

async def greeting(state: LessonGraphState) -> dict:
    """Greet a returning learner, referencing past context."""
    learner = state["learner_state"]
    session = state["session_state"]
    transcript = state["transcript"]

    llm = create_gemini_flash()
    system = _load_system_prompt(learner.get("persona_id", "marco"))

    prompt_context = (
        f"The learner's name is {learner.get('name', 'there')}. "
        f"Their level is {learner.get('estimated_level', 'A1')}. "
        f"Personal context: {learner.get('personal_context', {})}. "
        f"This is the GREETING phase. Welcome them back warmly, ask how they are, "
        f"and naturally transition toward today's lesson objective: "
        f"{session.get('lesson_objective', 'general conversation practice')}."
    )

    messages = [
        SystemMessage(content=system),
        SystemMessage(content=prompt_context),
    ]

    # Include conversation history for continuity
    for msg in session.get("conversation_history", []):
        if msg["role"] == "assistant":
            messages.append(SystemMessage(content=f"[You previously said]: {msg['content']}"))
        else:
            messages.append(HumanMessage(content=msg["content"]))

    if transcript:
        messages.append(HumanMessage(content=transcript))

    response = await llm.ainvoke(messages)

    return {
        "response_text": response.content,
        "next_state": "REVIEW",
        "corrections": [],
        "new_vocab": [],
        "score_updates": {},
    }


async def review(state: LessonGraphState) -> dict:
    """Review previously learned material, especially spaced-repetition vocab."""
    # TODO: Implement review node
    # - Pull vocabulary_due from learner_state
    # - Construct a prompt that naturally weaves review items into conversation
    # - Score the learner's recall and update spaced-repetition intervals
    learner = state["learner_state"]
    session = state["session_state"]
    transcript = state["transcript"]

    llm = create_gemini_flash()
    system = _load_system_prompt(learner.get("persona_id", "marco"))

    vocab_due = learner.get("vocabulary_due", [])
    prompt_context = (
        f"The learner's name is {learner.get('name', 'there')}. "
        f"Their level is {learner.get('estimated_level', 'A1')}. "
        f"This is the REVIEW phase. Naturally work these vocabulary items into "
        f"conversation to test recall: {vocab_due[:5]}. "
        f"Don't make it feel like a quiz."
    )

    messages = [
        SystemMessage(content=system),
        SystemMessage(content=prompt_context),
    ]
    if transcript:
        messages.append(HumanMessage(content=transcript))

    response = await llm.ainvoke(messages)

    return {
        "response_text": response.content,
        "next_state": "LESSON_CORE",
        "corrections": [],
        "new_vocab": [],
        "score_updates": {},
    }


async def lesson_core(state: LessonGraphState) -> dict:
    """Deliver the main lesson content for this session."""
    # TODO: Implement lesson_core node
    # - Use curriculum_plan to determine today's grammar/vocab focus
    # - Present new material through natural conversation
    # - Detect and correct errors using recasts
    # - Track corrections and new vocabulary introduced
    learner = state["learner_state"]
    session = state["session_state"]
    transcript = state["transcript"]

    llm = create_gemini_flash()
    system = _load_system_prompt(learner.get("persona_id", "marco"))

    prompt_context = (
        f"The learner's name is {learner.get('name', 'there')}. "
        f"Their level is {learner.get('estimated_level', 'A1')}. "
        f"This is the LESSON_CORE phase. Today's objective: "
        f"{session.get('lesson_objective', 'general practice')}. "
        f"Curriculum plan: {learner.get('curriculum_plan', {})}. "
        f"Teach through conversation. Correct errors with recasts."
    )

    messages = [
        SystemMessage(content=system),
        SystemMessage(content=prompt_context),
    ]
    if transcript:
        messages.append(HumanMessage(content=transcript))

    response = await llm.ainvoke(messages)

    return {
        "response_text": response.content,
        "next_state": "FREE_PRACTICE",
        "corrections": [],
        "new_vocab": [],
        "score_updates": {},
    }


async def free_practice(state: LessonGraphState) -> dict:
    """Open-ended conversation practice on a topic the learner enjoys."""
    learner = state["learner_state"]
    session = state["session_state"]
    transcript = state["transcript"]

    llm = create_gemini_flash()
    system = _load_system_prompt(learner.get("persona_id", "marco"))

    personal_context = learner.get("personal_context", {})
    interests = personal_context.get("interests", ["travel", "food", "music"])
    error_patterns = learner.get("error_patterns", [])

    prompt_context = (
        f"The learner's name is {learner.get('name', 'there')}. "
        f"Their level is {learner.get('estimated_level', 'A1')}. "
        f"This is the FREE_PRACTICE phase. Have a natural conversation about "
        f"something they enjoy: {interests}. "
        f"Subtly create opportunities for them to practice structures from today's lesson. "
        f"Watch for these recurring error patterns and gently correct with recasts: "
        f"{error_patterns[:3]}. "
        f"Keep it fun and conversational."
    )

    messages = [
        SystemMessage(content=system),
        SystemMessage(content=prompt_context),
    ]

    # Include recent conversation history for context continuity
    for msg in session.get("conversation_history", [])[-6:]:
        if msg["role"] == "assistant":
            messages.append(SystemMessage(content=f"[You previously said]: {msg['content']}"))
        else:
            messages.append(HumanMessage(content=msg["content"]))

    if transcript:
        messages.append(HumanMessage(content=transcript))

    response = await llm.ainvoke(messages)

    # Analyze the learner's utterance for corrections
    corrections = state.get("corrections", [])
    new_vocab = state.get("new_vocab", [])

    return {
        "response_text": response.content,
        "next_state": "WRAP_UP",
        "corrections": corrections,
        "new_vocab": new_vocab,
        "score_updates": {},
    }


async def wrap_up(state: LessonGraphState) -> dict:
    """Wrap up the lesson with a summary and encouragement."""
    # TODO: Implement wrap_up node
    # - Summarize what was covered today
    # - Highlight improvements and areas to work on
    # - Preview what's coming next session
    # - End with a warm, encouraging goodbye
    learner = state["learner_state"]
    session = state["session_state"]
    transcript = state["transcript"]

    llm = create_gemini_flash()
    system = _load_system_prompt(learner.get("persona_id", "marco"))

    prompt_context = (
        f"The learner's name is {learner.get('name', 'there')}. "
        f"This is the WRAP_UP phase. Summarize today's session briefly. "
        f"Corrections made: {session.get('corrections', [])}. "
        f"New vocab introduced: {session.get('new_vocab', [])}. "
        f"Be warm and encouraging. Say goodbye naturally."
    )

    messages = [
        SystemMessage(content=system),
        SystemMessage(content=prompt_context),
    ]
    if transcript:
        messages.append(HumanMessage(content=transcript))

    response = await llm.ainvoke(messages)

    return {
        "response_text": response.content,
        "next_state": "END",
        "corrections": session.get("corrections", []),
        "new_vocab": session.get("new_vocab", []),
        "score_updates": session.get("score_updates", {}),
    }


# ---------------------------------------------------------------------------
# Router — decides which node to execute based on current lesson state
# ---------------------------------------------------------------------------

def route_by_lesson_state(state: LessonGraphState) -> str:
    """Route to the correct node based on the current lesson state."""
    lesson_state = state.get("session_state", {}).get("current_lesson_state", "GREETING")
    state_to_node = {
        "GREETING": "greeting",
        "REVIEW": "review",
        "LESSON_CORE": "lesson_core",
        "FREE_PRACTICE": "free_practice",
        "WRAP_UP": "wrap_up",
    }
    return state_to_node.get(lesson_state, "greeting")


# ---------------------------------------------------------------------------
# Build and compile the graph
# ---------------------------------------------------------------------------

def build_lesson_graph() -> StateGraph:
    """Build and compile the lesson LangGraph."""
    builder = StateGraph(LessonGraphState)

    # Add nodes
    builder.add_node("greeting", greeting)
    builder.add_node("review", review)
    builder.add_node("lesson_core", lesson_core)
    builder.add_node("free_practice", free_practice)
    builder.add_node("wrap_up", wrap_up)

    # Entry: route to the correct node based on current lesson state
    builder.add_conditional_edges(START, route_by_lesson_state)

    # Each node terminates the graph invocation (the processor will re-invoke
    # on the next transcription with the updated state).
    builder.add_edge("greeting", END)
    builder.add_edge("review", END)
    builder.add_edge("lesson_core", END)
    builder.add_edge("free_practice", END)
    builder.add_edge("wrap_up", END)

    return builder.compile()


# Pre-compiled graph instance
lesson_graph = build_lesson_graph()
