"""LangGraph lesson graph — drives the structure of a returning-learner call.

Nodes: greeting -> review -> lesson_core -> free_practice -> wrap_up
Each node supports multi-turn conversation within its state before advancing.
"""

from __future__ import annotations

import pathlib
from typing import Annotated

from langgraph.graph import StateGraph, START, END
from langchain_core.messages import HumanMessage, SystemMessage

from graphs.shared_state import GraphInput, GraphOutput
from graphs.utils import META_INSTRUCTIONS, parse_structured_response
from services.llm import create_conversation_llm, create_claude

PROMPTS_DIR = pathlib.Path(__file__).resolve().parent.parent / "prompts"


def _load_system_prompt(persona_id: str) -> str:
    """Build the full system prompt from base + persona files."""
    base = (PROMPTS_DIR / "base_system.txt").read_text()
    persona_file = PROMPTS_DIR / f"{persona_id}.txt"
    persona = persona_file.read_text() if persona_file.exists() else ""
    return f"{base}\n\n{persona}"


# ---------------------------------------------------------------------------
# Graph state
# ---------------------------------------------------------------------------

class LessonGraphState(GraphInput, GraphOutput):
    """Combined state flowing through the lesson graph."""
    pass


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_history_messages(session: dict, limit: int = 8) -> list:
    """Build message list from conversation history."""
    messages = []
    for msg in session.get("conversation_history", [])[-limit:]:
        if msg["role"] == "assistant":
            messages.append(SystemMessage(content=f"[You previously said]: {msg['content']}"))
        else:
            messages.append(HumanMessage(content=msg["content"]))
    return messages


# ---------------------------------------------------------------------------
# Node implementations
# ---------------------------------------------------------------------------

async def greeting(state: LessonGraphState) -> dict:
    """Greet a returning learner, referencing past context."""
    learner = state["learner_state"]
    session = state["session_state"]
    transcript = state["transcript"]

    llm = create_conversation_llm()
    system = _load_system_prompt(learner.get("persona_id", "marco"))

    personal_context = learner.get("personal_context", {})

    prompt_context = (
        f"{system}\n\n"
        f"The learner's name is {learner.get('name', 'there')}. "
        f"Their level is {learner.get('estimated_level', 'A1')}. "
        f"Personal context: {personal_context}. "
        f"This is the GREETING phase. Welcome them back warmly:\n"
        f"- Ask how they've been since last time\n"
        f"- Reference something from their personal context if available\n"
        f"- Naturally lead toward today's lesson: "
        f"{session.get('lesson_objective', 'general conversation practice')}\n\n"
        f"{META_INSTRUCTIONS}\n"
        'For "extracted", include any personal info they share: '
        '{"personal_updates": "went to Rome last week"}\n'
        "Set advance=true after 1-2 warm exchanges. Don't linger — move to the lesson."
    )

    messages = [SystemMessage(content=prompt_context)]
    messages.extend(_build_history_messages(session))

    if transcript:
        messages.append(HumanMessage(content=transcript))
    elif not any(isinstance(m, HumanMessage) for m in messages):
        messages.append(HumanMessage(content="[The learner just connected. Greet them warmly.]"))

    response = await llm.ainvoke(messages)
    text, meta = parse_structured_response(response.content)
    advance = meta.get("advance", False)

    return {
        "response_text": text,
        "next_state": "REVIEW" if advance else "GREETING",
        "corrections": [],
        "new_vocab": [],
        "score_updates": {},
    }


async def review(state: LessonGraphState) -> dict:
    """Review previously learned material via spaced-repetition drills."""
    learner = state["learner_state"]
    session = state["session_state"]
    transcript = state["transcript"]

    llm = create_conversation_llm()
    system = _load_system_prompt(learner.get("persona_id", "marco"))

    vocab_due = learner.get("vocabulary_due", [])
    vocab_summary = ""
    if vocab_due:
        items = [f"{v.get('italian_word', '?')} ({v.get('english_translation', '?')})" for v in vocab_due[:5]]
        vocab_summary = ", ".join(items)
    else:
        vocab_summary = "No vocabulary due for review — skip to casual warm-up conversation."

    prompt_context = (
        f"{system}\n\n"
        f"The learner's name is {learner.get('name', 'there')}. "
        f"Their level is {learner.get('estimated_level', 'A1')}. "
        f"This is the REVIEW phase. Naturally work these vocabulary items into "
        f"conversation to test recall: {vocab_summary}\n\n"
        "Strategy:\n"
        "- Don't make it feel like a quiz\n"
        "- Weave review words into natural questions and scenarios\n"
        "- If they remember a word, acknowledge it warmly\n"
        "- If they forget, naturally use it in context as a hint, then ask them to try\n"
        "- Track which words they got right and which they struggled with\n\n"
        f"{META_INSTRUCTIONS}\n"
        'For "extracted", include:\n'
        '  {"recalled": ["ciao", "grazie"], "forgotten": ["arrivederci"]}\n'
        "Set advance=true after reviewing the due items (2-4 exchanges), "
        "or immediately if no vocab is due."
    )

    messages = [SystemMessage(content=prompt_context)]
    messages.extend(_build_history_messages(session))
    if transcript:
        messages.append(HumanMessage(content=transcript))
    elif not any(isinstance(m, HumanMessage) for m in messages):
        messages.append(HumanMessage(content="[Transition to vocabulary review.]"))

    response = await llm.ainvoke(messages)
    text, meta = parse_structured_response(response.content)

    extracted = meta.get("extracted", {})
    advance = meta.get("advance", False)

    # Build score updates from recall data
    score_updates = {}
    recalled = extracted.get("recalled", [])
    forgotten = extracted.get("forgotten", [])
    if recalled or forgotten:
        total = len(recalled) + len(forgotten)
        score_updates["vocabulary_recall"] = len(recalled) / total if total > 0 else 0

    return {
        "response_text": text,
        "next_state": "LESSON_CORE" if advance else "REVIEW",
        "corrections": [],
        "new_vocab": [],
        "score_updates": score_updates,
    }


async def lesson_core(state: LessonGraphState) -> dict:
    """Deliver the main lesson content for this session."""
    learner = state["learner_state"]
    session = state["session_state"]
    transcript = state["transcript"]

    llm = create_conversation_llm()
    system = _load_system_prompt(learner.get("persona_id", "marco"))

    objective = session.get("lesson_objective", "general practice")
    error_patterns = learner.get("error_patterns", [])
    error_summary = ""
    if error_patterns:
        items = [f"{e.get('error_type', '?')}: {e.get('description', '?')}" for e in error_patterns[:3]]
        error_summary = f"Known error patterns to watch for: {'; '.join(items)}"

    prompt_context = (
        f"{system}\n\n"
        f"The learner's name is {learner.get('name', 'there')}. "
        f"Their level is {learner.get('estimated_level', 'A1')}. "
        f"This is the LESSON_CORE phase. Today's objective: {objective}\n\n"
        "Teaching approach:\n"
        "- Teach through conversation, NOT lectures\n"
        "- Introduce new vocabulary/grammar naturally\n"
        "- Use recasts to correct errors (repeat back correctly without stopping the flow)\n"
        "- Create situations where the learner must use the target structure\n"
        "- Give them chances to produce language, not just listen\n"
        f"- {error_summary}\n\n"
        "Curriculum context:\n"
        f"- Curriculum plan: {learner.get('curriculum_plan', {})}\n"
        f"- Personal context for anchoring: {learner.get('personal_context', {})}\n\n"
        f"{META_INSTRUCTIONS}\n"
        'For "extracted", include:\n'
        '  {"corrections": [{"type": "grammar", "error": "ho andato", "correct": "sono andato"}],\n'
        '   "new_vocab": [{"italian": "buongiorno", "english": "good morning", "context": "greeting at a cafe"}]}\n'
        "Set advance=true after 3-5 exchanges of teaching content."
    )

    messages = [SystemMessage(content=prompt_context)]
    messages.extend(_build_history_messages(session))
    if transcript:
        messages.append(HumanMessage(content=transcript))
    elif not any(isinstance(m, HumanMessage) for m in messages):
        messages.append(HumanMessage(content=f"[Start teaching: {objective}]"))

    response = await llm.ainvoke(messages)
    text, meta = parse_structured_response(response.content)

    extracted = meta.get("extracted", {})
    advance = meta.get("advance", False)

    corrections = extracted.get("corrections", [])
    new_vocab = extracted.get("new_vocab", [])

    return {
        "response_text": text,
        "next_state": "FREE_PRACTICE" if advance else "LESSON_CORE",
        "corrections": corrections,
        "new_vocab": new_vocab,
        "score_updates": {},
    }


async def free_practice(state: LessonGraphState) -> dict:
    """Open-ended conversation practice steering toward today's objectives."""
    learner = state["learner_state"]
    session = state["session_state"]
    transcript = state["transcript"]

    llm = create_conversation_llm()
    system = _load_system_prompt(learner.get("persona_id", "marco"))

    personal_context = learner.get("personal_context", {})
    interests = personal_context.get("interests", ["travel", "food", "music"])
    error_patterns = learner.get("error_patterns", [])

    prompt_context = (
        f"{system}\n\n"
        f"The learner's name is {learner.get('name', 'there')}. "
        f"Their level is {learner.get('estimated_level', 'A1')}. "
        f"This is the FREE_PRACTICE phase.\n\n"
        "Have a natural, fun conversation:\n"
        f"- Topics they enjoy: {interests}\n"
        "- Create opportunities to practice structures from today's lesson\n"
        "- Use word games, storytelling, or roleplay scenarios if appropriate\n"
        "- Correct errors with recasts — keep the flow going\n"
        f"- Watch for recurring errors: {error_patterns[:3]}\n\n"
        "Make it feel like chatting with a friend, not a test.\n\n"
        f"{META_INSTRUCTIONS}\n"
        'For "extracted", include any corrections or new vocab as before.\n'
        "Set advance=true after 3-4 exchanges of free practice."
    )

    messages = [SystemMessage(content=prompt_context)]
    messages.extend(_build_history_messages(session))
    if transcript:
        messages.append(HumanMessage(content=transcript))
    elif not any(isinstance(m, HumanMessage) for m in messages):
        messages.append(HumanMessage(content="[Transition to free conversation practice.]"))

    response = await llm.ainvoke(messages)
    text, meta = parse_structured_response(response.content)

    extracted = meta.get("extracted", {})
    advance = meta.get("advance", False)
    corrections = extracted.get("corrections", [])
    new_vocab = extracted.get("new_vocab", [])

    return {
        "response_text": text,
        "next_state": "WRAP_UP" if advance else "FREE_PRACTICE",
        "corrections": corrections,
        "new_vocab": new_vocab,
        "score_updates": {},
    }


async def wrap_up(state: LessonGraphState) -> dict:
    """Wrap up the lesson with a summary and encouragement."""
    learner = state["learner_state"]
    session = state["session_state"]
    transcript = state["transcript"]

    llm = create_conversation_llm()
    system = _load_system_prompt(learner.get("persona_id", "marco"))

    corrections = session.get("corrections", [])
    new_vocab = session.get("new_vocab", [])
    history_len = len(session.get("conversation_history", []))

    prompt_context = (
        f"{system}\n\n"
        f"The learner's name is {learner.get('name', 'there')}. "
        f"This is the WRAP_UP phase. Summarize today's session:\n\n"
        f"- Corrections made: {corrections}\n"
        f"- New vocabulary introduced: {new_vocab}\n"
        f"- Number of exchanges: {history_len}\n"
        f"- Today's objective was: {session.get('lesson_objective', 'general practice')}\n\n"
        "Your summary should:\n"
        "- Highlight what they did well\n"
        "- Mention 1-2 things to practice before next time\n"
        "- Be warm and encouraging\n"
        "- Say goodbye naturally — you look forward to the next call\n"
        "- Keep it brief (2-3 sentences)\n\n"
        f"{META_INSTRUCTIONS}\n"
        'For "extracted", include:\n'
        '  {"session_scores": {"pronunciation": 0.7, "grammar": 0.6, "vocabulary": 0.8, "fluency": 0.5}}\n'
        "Estimate scores from 0.0-1.0 based on the session.\n"
        "Set advance=true to end the session (usually after 1 exchange)."
    )

    messages = [SystemMessage(content=prompt_context)]
    messages.extend(_build_history_messages(session))
    if transcript:
        messages.append(HumanMessage(content=transcript))
    elif not any(isinstance(m, HumanMessage) for m in messages):
        messages.append(HumanMessage(content="[Time to wrap up the session.]"))

    response = await llm.ainvoke(messages)
    text, meta = parse_structured_response(response.content)

    extracted = meta.get("extracted", {})
    advance = meta.get("advance", False)
    session_scores = extracted.get("session_scores", {})

    return {
        "response_text": text,
        "next_state": "END" if advance else "WRAP_UP",
        "corrections": session.get("corrections", []),
        "new_vocab": session.get("new_vocab", []),
        "score_updates": session_scores,
    }


# ---------------------------------------------------------------------------
# Router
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
# Build and compile
# ---------------------------------------------------------------------------

def build_lesson_graph() -> StateGraph:
    """Build and compile the lesson LangGraph."""
    builder = StateGraph(LessonGraphState)

    builder.add_node("greeting", greeting)
    builder.add_node("review", review)
    builder.add_node("lesson_core", lesson_core)
    builder.add_node("free_practice", free_practice)
    builder.add_node("wrap_up", wrap_up)

    builder.add_conditional_edges(START, route_by_lesson_state)

    builder.add_edge("greeting", END)
    builder.add_edge("review", END)
    builder.add_edge("lesson_core", END)
    builder.add_edge("free_practice", END)
    builder.add_edge("wrap_up", END)

    return builder.compile()


# Pre-compiled graph instance
lesson_graph = build_lesson_graph()
