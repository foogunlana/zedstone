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
    resp = await client.get("/api/learners", params={"phone": phone_number})
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


async def create_learner(phone_number: str) -> dict:
    """Register a new learner with the given phone number."""
    client = _get_client()
    resp = await client.post("/api/learners", json={"phone": phone_number})
    resp.raise_for_status()
    return resp.json()


async def update_learner(learner_id: str, data: dict[str, Any]) -> dict:
    """Patch a learner record with updated fields."""
    client = _get_client()
    resp = await client.patch(f"/api/learners/{learner_id}", json=data)
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Vocabulary / spaced repetition
# ---------------------------------------------------------------------------


async def get_due_vocabulary(learner_id: str) -> list[dict]:
    """Fetch vocabulary items due for review via spaced repetition."""
    client = _get_client()
    resp = await client.get(f"/api/learners/{learner_id}/vocabulary/due")
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Session endpoints
# ---------------------------------------------------------------------------


async def create_session(learner_id: str) -> dict:
    """Create a new voice session record."""
    client = _get_client()
    resp = await client.post("/api/sessions", json={"learnerId": learner_id})
    resp.raise_for_status()
    return resp.json()


async def update_session(session_id: str, data: dict[str, Any]) -> dict:
    """Update a session with corrections, vocab, scores, etc."""
    client = _get_client()
    resp = await client.patch(f"/api/sessions/{session_id}", json=data)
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


async def log_error_pattern(learner_id: str, error: dict) -> dict:
    """Log a recurring error pattern for a learner."""
    client = _get_client()
    resp = await client.post(
        f"/api/learners/{learner_id}/errors",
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
    resp = await client.get(f"/api/learners/{learner_id}/curriculum/next")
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
