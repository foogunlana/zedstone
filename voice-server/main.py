"""Zedstone Voice Server — entry point.

A FastAPI application that accepts Twilio Media Stream WebSocket connections,
runs a Pipecat voice pipeline with LangGraph-powered Italian tutoring logic.
"""

from __future__ import annotations

import logging
import os
import uuid

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineTask, PipelineParams

# Twilio support via FastAPIWebsocketTransport + TwilioFrameSerializer (Pipecat 0.0.108+)
try:
    from pipecat.transports.network.fastapi_websocket import (
        FastAPIWebsocketTransport,
        FastAPIWebsocketParams,
    )
    from pipecat.serializers.twilio import TwilioFrameSerializer
    TWILIO_AVAILABLE = True
except ImportError:
    TWILIO_AVAILABLE = False

from pipeline import create_pipeline
from services import app_client

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("zedstone.voice")

# ---------------------------------------------------------------------------
# Default persona voice IDs (ElevenLabs)
# Override via environment variables or App Server persona config.
# ---------------------------------------------------------------------------
DEFAULT_VOICE_IDS = {
    "marco": os.getenv("VOICE_ID_MARCO", "pNInz6obpgDQGcFmaJgB"),
    "sofia": os.getenv("VOICE_ID_SOFIA", "EXAVITQu4vr4xnSDxMaL"),
    "luca": os.getenv("VOICE_ID_LUCA", "VR6AewLTigWG4xSOukaG"),
    "giulia": os.getenv("VOICE_ID_GIULIA", "ThT5KcBeYPX3keUQqHPh"),
    "alessio": os.getenv("VOICE_ID_ALESSIO", "ErXwobaYiN019PkySvjV"),
}

app = FastAPI(title="Zedstone Voice Server", version="0.1.0")


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/health")
async def health():
    """Simple health check endpoint."""
    return JSONResponse({"status": "ok", "service": "zedstone-voice-server"})


# ---------------------------------------------------------------------------
# Twilio Media Stream WebSocket endpoint
# ---------------------------------------------------------------------------

@app.websocket("/ws")
async def websocket_twilio(ws: WebSocket):
    """Handle an incoming Twilio Media Stream WebSocket connection.

    Flow:
      1. Accept the WebSocket
      2. Wait for Twilio's 'start' event to get the caller's phone number
      3. Look up the learner in the App Server
      4. Create a session
      5. Build the Pipecat pipeline (onboarding or lesson)
      6. Run the pipeline until the call ends
    """
    await ws.accept()
    logger.info("WebSocket connection accepted")

    # -----------------------------------------------------------------------
    # Extract caller info from Twilio's start message
    # -----------------------------------------------------------------------
    caller_phone = None
    stream_sid = None

    # Twilio sends a 'start' event with metadata before audio frames
    try:
        start_data = await ws.receive_json()
        if start_data.get("event") == "connected":
            # Sometimes Twilio sends 'connected' first, then 'start'
            start_data = await ws.receive_json()

        if start_data.get("event") == "start":
            start_info = start_data.get("start", {})
            stream_sid = start_info.get("streamSid", "")
            custom_params = start_info.get("customParameters", {})
            caller_phone = custom_params.get(
                "callerNumber",
                start_info.get("from", ""),
            )
            logger.info(f"Stream started: sid={stream_sid}, caller={caller_phone}")
    except Exception:
        logger.exception("Failed to parse Twilio start event")
        await ws.close()
        return

    if not caller_phone:
        logger.warning("No caller phone number found, using stream SID as fallback")
        caller_phone = stream_sid or f"unknown-{uuid.uuid4().hex[:8]}"

    # -----------------------------------------------------------------------
    # Look up or create learner
    # -----------------------------------------------------------------------
    is_onboarding = False
    try:
        learner = await app_client.get_learner(caller_phone)
        if learner is None:
            logger.info(f"New caller {caller_phone}, creating learner and starting onboarding")
            learner = await app_client.create_learner(caller_phone)
            is_onboarding = True
        else:
            logger.info(f"Returning learner: {learner.get('name', 'unknown')} ({learner.get('id', '')})")
    except Exception:
        logger.exception("Failed to look up learner, proceeding with defaults")
        learner = {
            "id": f"temp-{uuid.uuid4().hex[:8]}",
            "name": "",
            "persona_id": "marco",
            "estimated_level": "A1",
            "personal_context": {},
            "curriculum_plan": {},
            "proficiency_profile": {},
            "error_patterns": [],
            "vocabulary_due": [],
        }
        is_onboarding = True

    learner_id = learner.get("id", "")
    persona_id = learner.get("persona_id", "marco")

    # -----------------------------------------------------------------------
    # Create session
    # -----------------------------------------------------------------------
    try:
        session = await app_client.create_session(learner_id)
        session_id = session.get("id", str(uuid.uuid4()))
    except Exception:
        logger.exception("Failed to create session, using temp ID")
        session_id = str(uuid.uuid4())

    # -----------------------------------------------------------------------
    # Load vocabulary due for review (for returning learners)
    # -----------------------------------------------------------------------
    vocabulary_due = []
    if not is_onboarding:
        try:
            vocabulary_due = await app_client.get_due_vocabulary(learner_id)
        except Exception:
            logger.warning("Failed to load due vocabulary, continuing without it")

    # -----------------------------------------------------------------------
    # Build learner and session state
    # -----------------------------------------------------------------------
    learner_state = {
        "learner_id": learner_id,
        "name": learner.get("name", ""),
        "persona_id": persona_id,
        "estimated_level": learner.get("estimated_level", "A1"),
        "personal_context": learner.get("personal_context", {}),
        "curriculum_plan": learner.get("curriculum_plan", {}),
        "proficiency_profile": learner.get("proficiency_profile", {}),
        "error_patterns": [],
        "vocabulary_due": vocabulary_due,
    }

    # Determine lesson objective for returning learners
    lesson_objective = "general conversation practice"
    if not is_onboarding:
        try:
            curriculum = await app_client.get_next_curriculum(learner_id)
            lesson_objective = curriculum.get("objective", lesson_objective)
        except Exception:
            logger.warning("Failed to load curriculum, using default objective")

    session_state = {
        "session_id": session_id,
        "current_lesson_state": "GREETING",
        "lesson_objective": lesson_objective,
        "corrections": [],
        "new_vocab": [],
        "score_updates": {},
        "conversation_history": [],
    }

    # -----------------------------------------------------------------------
    # Build and run the Pipecat pipeline
    # -----------------------------------------------------------------------
    voice_id = DEFAULT_VOICE_IDS.get(persona_id, DEFAULT_VOICE_IDS["marco"])

    if not TWILIO_AVAILABLE:
        logger.error("Twilio support not available — install pipecat with the correct extras")
        await ws.close()
        return

    # Twilio via FastAPIWebsocketTransport + serializer (Pipecat 0.0.108+)
    serializer = TwilioFrameSerializer(
        stream_sid=stream_sid,
        account_sid=os.getenv("TWILIO_ACCOUNT_SID", ""),
        auth_token=os.getenv("TWILIO_AUTH_TOKEN", ""),
    )
    transport = FastAPIWebsocketTransport(
        websocket=ws,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            add_wav_header=False,
            serializer=serializer,
        ),
    )

    pipeline = create_pipeline(
        transport=transport,
        learner_state=learner_state,
        session_state=session_state,
        persona_voice_id=voice_id,
        is_onboarding=is_onboarding,
    )

    runner = PipelineRunner()
    task = PipelineTask(pipeline, params=PipelineParams(allow_interruptions=True))

    logger.info(
        f"Starting pipeline: learner={learner_id}, "
        f"persona={persona_id}, onboarding={is_onboarding}"
    )

    try:
        await runner.run(task)
    except WebSocketDisconnect:
        logger.info(f"Call ended for learner {learner_id}")
    except Exception:
        logger.exception(f"Pipeline error for learner {learner_id}")
    finally:
        logger.info(f"Pipeline finished for learner {learner_id}")
        # Final session update
        try:
            await app_client.update_session(
                session_id,
                {
                    "ended_at": "now",
                    "scores": session_state.get("score_updates", {}),
                    "notes": f"Voice call completed. Corrections: {len(session_state.get('corrections', []))}",
                },
            )
        except Exception:
            logger.warning("Failed to finalize session")


# ---------------------------------------------------------------------------
# Shutdown hook
# ---------------------------------------------------------------------------

@app.on_event("shutdown")
async def shutdown():
    """Clean up resources on server shutdown."""
    await app_client.close()


# ---------------------------------------------------------------------------
# Run with uvicorn
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8765"))
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=port,
        reload=os.getenv("ENV", "development") == "development",
        log_level="info",
    )
