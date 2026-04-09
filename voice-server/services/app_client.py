"""HTTP client for communicating with the Zedstone App Server."""

import os
from typing import Any

import httpx

APP_SERVER_URL = os.getenv("APP_SERVER_URL", "http://localhost:3000")

_client: httpx.AsyncClient | None = None


def _get_client() -> httpx.AsyncClient:
    """Return a shared async HTTP client (lazy-initialized)."""
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            base_url=APP_SERVER_URL,
            timeout=10.0,
            headers={"Content-Type": "application/json"},
        )
    return _client


# ---------------------------------------------------------------------------
# Learner endpoints
# ---------------------------------------------------------------------------


async def get_learner(phone_number: str) -> dict | None:
    """Look up a learner by phone number. Returns None if not found."""
    client = _get_client()
    # Route: GET /api/learners/:phoneNumber
    resp = await client.get(f"/api/learners/{phone_number}")
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


async def create_learner(phone_number: str) -> dict:
    """Register a new learner with the given phone number."""
    client = _get_client()
    resp = await client.post("/api/learners", json={"phone_number": phone_number})
    resp.raise_for_status()
    return resp.json()


async def update_learner(learner_id: str, data: dict[str, Any]) -> dict:
    """Update a learner record with updated fields."""
    client = _get_client()
    resp = await client.put(f"/api/learners/{learner_id}", json=data)
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Vocabulary / spaced repetition
# ---------------------------------------------------------------------------


async def get_due_vocabulary(learner_id: str) -> list[dict]:
    """Fetch vocabulary items due for review via spaced repetition."""
    client = _get_client()
    resp = await client.get(f"/api/vocabulary/learner/{learner_id}/due")
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Session endpoints
# ---------------------------------------------------------------------------


async def create_session(learner_id: str) -> dict:
    """Create a new voice session record."""
    client = _get_client()
    resp = await client.post("/api/sessions", json={"learner_id": learner_id})
    resp.raise_for_status()
    return resp.json()


async def update_session(session_id: str, data: dict[str, Any]) -> dict:
    """Update a session with corrections, vocab, scores, etc."""
    client = _get_client()
    resp = await client.put(f"/api/sessions/{session_id}", json=data)
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Personas
# ---------------------------------------------------------------------------


async def get_personas() -> list[dict]:
    """Fetch the list of available tutor personas."""
    client = _get_client()
    resp = await client.get("/api/personas")
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Error patterns
# ---------------------------------------------------------------------------


async def get_error_patterns(learner_id: str) -> list[dict]:
    """Fetch active (unresolved) error patterns for a learner."""
    client = _get_client()
    resp = await client.get(f"/api/errors/learner/{learner_id}")
    resp.raise_for_status()
    return resp.json()


async def log_error_pattern(learner_id: str, error: dict) -> dict:
    """Log a recurring error pattern for a learner."""
    client = _get_client()
    resp = await client.post(
        f"/api/errors/learner/{learner_id}",
        json=error,
    )
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Curriculum
# ---------------------------------------------------------------------------


async def get_next_curriculum(learner_id: str) -> dict:
    """Ask the App Server for the next curriculum unit / lesson plan."""
    client = _get_client()
    resp = await client.get(f"/api/curriculum/learner/{learner_id}/next")
    resp.raise_for_status()
    return resp.json()


async def generate_curriculum(learner_id: str, level: str, goals: list) -> dict:
    """Generate an initial curriculum plan based on the learner's level and goals."""
    client = _get_client()
    resp = await client.post(
        f"/api/curriculum/learner/{learner_id}/generate",
        json={"level": level, "goals": goals},
    )
    resp.raise_for_status()
    return resp.json()


async def complete_curriculum_lesson(learner_id: str) -> dict:
    """Mark the current curriculum lesson as completed and advance."""
    client = _get_client()
    resp = await client.post(f"/api/curriculum/learner/{learner_id}/complete")
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Vocabulary helpers
# ---------------------------------------------------------------------------


async def add_vocabulary(learner_id: str, italian: str, english: str, context: str = "") -> dict:
    """Add a new vocabulary card for a learner."""
    client = _get_client()
    resp = await client.post(
        f"/api/vocabulary/learner/{learner_id}",
        json={
            "italian_word": italian,
            "english_translation": english,
            "context": context,
        },
    )
    resp.raise_for_status()
    return resp.json()


async def record_review(card_id: str, correct: bool) -> dict:
    """Record a vocabulary review result and update SRS intervals."""
    client = _get_client()
    resp = await client.put(
        f"/api/vocabulary/{card_id}/review",
        json={"correct": correct},
    )
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Cleanup
# ---------------------------------------------------------------------------


async def close() -> None:
    """Close the shared HTTP client (call on shutdown)."""
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
        _client = None
