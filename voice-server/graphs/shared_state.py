"""Shared state schemas for LangGraph graphs."""

from typing import TypedDict


class LearnerState(TypedDict):
    """Persistent learner profile, loaded from and saved to the App Server."""

    learner_id: str
    name: str
    persona_id: str
    estimated_level: str  # A1, A2, B1, B2, C1, C2
    personal_context: dict  # interests, occupation, travel plans, etc.
    curriculum_plan: dict  # current unit, upcoming topics, pacing
    proficiency_profile: dict  # per-skill ratings (speaking, listening, grammar, vocab)
    error_patterns: list  # recurring mistakes to target
    vocabulary_due: list  # spaced-repetition items due for review


class SessionState(TypedDict):
    """Mutable state for a single voice session (one phone call)."""

    session_id: str
    current_lesson_state: str  # GREETING, REVIEW, LESSON_CORE, FREE_PRACTICE, WRAP_UP
    lesson_objective: str
    corrections: list  # corrections made during this session
    new_vocab: list  # new vocabulary introduced this session
    score_updates: dict  # proficiency score deltas to persist after session
    conversation_history: list  # list of {"role": ..., "content": ...} dicts


class GraphInput(TypedDict):
    """Input passed into a LangGraph invocation from the Pipecat processor."""

    transcript: str  # latest STT transcription from the learner
    learner_state: LearnerState
    session_state: SessionState


class GraphOutput(TypedDict):
    """Output returned from a LangGraph invocation to the Pipecat processor."""

    response_text: str  # text to send to TTS
    next_state: str  # the lesson state to transition to
    corrections: list  # any corrections identified in this turn
    new_vocab: list  # any new vocab introduced in this turn
    score_updates: dict  # proficiency score deltas from this turn
