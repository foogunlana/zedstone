"""Pipecat pipeline setup — wires STT, LangGraph processing, and TTS together."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from pipecat.frames.frames import TextFrame, TranscriptionFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from graphs.lesson import lesson_graph
from graphs.onboarding import onboarding_graph
from graphs.shared_state import GraphInput, LearnerState, SessionState
from services import app_client
from services.stt import create_deepgram_stt
from services.tts import create_elevenlabs_tts

logger = logging.getLogger(__name__)


class LangGraphProcessor(FrameProcessor):
    """Custom Pipecat processor that invokes a LangGraph on each transcription.

    Sits between STT and TTS in the pipeline:
      STT -> LangGraphProcessor -> TTS

    On each TranscriptionFrame:
      1. Invokes the appropriate LangGraph (lesson or onboarding)
      2. Extracts the response text
      3. Pushes a TextFrame downstream for TTS
      4. Persists state updates to the App Server
    """

    def __init__(
        self,
        learner_state: LearnerState,
        session_state: SessionState,
        is_onboarding: bool = False,
    ):
        super().__init__()
        self._learner_state = learner_state
        self._session_state = session_state
        self._is_onboarding = is_onboarding

        # Onboarding-specific state
        self._onboarding_state: dict[str, Any] = {}
        if is_onboarding:
            self._onboarding_state = {
                "phone_number": "",
                "current_phase": "ONBOARDING_GREETING",
                "learner_name": "",
                "detected_level": "",
                "stated_goals": [],
                "selected_persona": "",
                "conversation_history": [],
                "response_text": "",
                "next_phase": "",
            }

    async def process_frame(self, frame, direction: FrameDirection):
        """Process incoming frames — invoke LangGraph on transcriptions."""
        await super().process_frame(frame, direction)

        if not isinstance(frame, TranscriptionFrame):
            # Pass through non-transcription frames unchanged
            await self.push_frame(frame, direction)
            return

        transcript = frame.text
        if not transcript or not transcript.strip():
            return

        logger.info(f"Received transcription: {transcript[:80]}...")

        try:
            if self._is_onboarding:
                response_text = await self._run_onboarding(transcript)
            else:
                response_text = await self._run_lesson(transcript)

            if response_text:
                # Push response text downstream to TTS
                await self.push_frame(TextFrame(text=response_text), FrameDirection.DOWNSTREAM)

        except Exception:
            logger.exception("Error processing transcription through LangGraph")
            # Send a graceful fallback response
            fallback = "Scusa, un momento... Puoi ripetere?"
            await self.push_frame(TextFrame(text=fallback), FrameDirection.DOWNSTREAM)

    async def _run_lesson(self, transcript: str) -> str:
        """Invoke the lesson graph and persist state updates."""
        graph_input: GraphInput = {
            "transcript": transcript,
            "learner_state": self._learner_state,
            "session_state": self._session_state,
            "response_text": "",
            "next_state": "",
            "corrections": [],
            "new_vocab": [],
            "score_updates": {},
        }

        result = await lesson_graph.ainvoke(graph_input)

        response_text = result.get("response_text", "")
        next_state = result.get("next_state", self._session_state.get("current_lesson_state", "GREETING"))
        corrections = result.get("corrections", [])
        new_vocab = result.get("new_vocab", [])
        score_updates = result.get("score_updates", {})

        # Update local session state
        self._session_state["current_lesson_state"] = next_state
        self._session_state["corrections"].extend(corrections)
        self._session_state["new_vocab"].extend(new_vocab)
        self._session_state["score_updates"].update(score_updates)
        self._session_state["conversation_history"].append(
            {"role": "user", "content": transcript}
        )
        self._session_state["conversation_history"].append(
            {"role": "assistant", "content": response_text}
        )

        # Persist to App Server (fire-and-forget style, but await to catch errors)
        try:
            await app_client.update_session(
                self._session_state["session_id"],
                {
                    "lesson_states_visited": [next_state],
                    "scores": score_updates,
                },
            )
            # Log any error patterns detected
            for correction in corrections:
                await app_client.log_error_pattern(
                    self._learner_state["learner_id"],
                    correction,
                )
        except Exception:
            logger.exception("Failed to persist state to App Server")

        return response_text

    async def _run_onboarding(self, transcript: str) -> str:
        """Invoke the onboarding graph and persist state updates."""
        self._onboarding_state["transcript"] = transcript

        result = await onboarding_graph.ainvoke(self._onboarding_state)

        response_text = result.get("response_text", "")
        next_phase = result.get("next_phase", "ONBOARDING_GREETING")

        # Update local onboarding state
        self._onboarding_state["current_phase"] = next_phase
        self._onboarding_state["conversation_history"].append(
            {"role": "user", "content": transcript}
        )
        self._onboarding_state["conversation_history"].append(
            {"role": "assistant", "content": response_text}
        )

        # Capture any detected info
        if result.get("learner_name"):
            self._onboarding_state["learner_name"] = result["learner_name"]
        if result.get("detected_level"):
            self._onboarding_state["detected_level"] = result["detected_level"]
        if result.get("selected_persona"):
            self._onboarding_state["selected_persona"] = result["selected_persona"]
        if result.get("stated_goals"):
            self._onboarding_state["stated_goals"] = result["stated_goals"]

        # If onboarding is complete, persist the new learner
        if next_phase == "END":
            try:
                await app_client.update_learner(
                    self._learner_state["learner_id"],
                    {
                        "name": self._onboarding_state.get("learner_name", ""),
                        "estimated_level": self._onboarding_state.get("detected_level", "A1"),
                        "persona_id": self._onboarding_state.get("selected_persona", "marco"),
                        "personal_context": {
                            "goals": self._onboarding_state.get("stated_goals", []),
                        },
                    },
                )
                # Generate initial curriculum
                level = self._onboarding_state.get("detected_level", "A1")
                goals = self._onboarding_state.get("stated_goals", [])
                await app_client.generate_curriculum(
                    self._learner_state["learner_id"], level, goals
                )
            except Exception:
                logger.exception("Failed to persist onboarding results")

        return response_text


def create_pipeline(
    transport,
    learner_state: LearnerState,
    session_state: SessionState,
    persona_voice_id: str,
    is_onboarding: bool = False,
) -> Pipeline:
    """Create the full Pipecat pipeline: Transport -> STT -> LangGraph -> TTS -> Transport.

    Used by the Twilio WebSocket flow. For local mic + speakers, use
    `create_voice_pipeline` which inserts a VAD processor.

    Args:
        transport: Any Pipecat transport (Twilio, LocalAudio, etc.).
        learner_state: The learner's persistent profile.
        session_state: The mutable session state for this call.
        persona_voice_id: ElevenLabs voice ID for the selected persona.
        is_onboarding: Whether this is a new-learner onboarding call.

    Returns:
        A compiled Pipecat Pipeline ready to run.
    """
    stt = create_deepgram_stt()
    tts = create_elevenlabs_tts(voice_id=persona_voice_id)
    graph_processor = LangGraphProcessor(
        learner_state=learner_state,
        session_state=session_state,
        is_onboarding=is_onboarding,
    )

    pipeline = Pipeline(
        [
            transport.input(),   # audio in
            stt,                 # Deepgram STT
            graph_processor,     # LangGraph lesson/onboarding logic
            tts,                 # ElevenLabs TTS
            transport.output(),  # audio out
        ]
    )

    return pipeline


def create_voice_pipeline(
    transport,
    learner_state: LearnerState,
    session_state: SessionState,
    persona_voice_id: str,
    is_onboarding: bool,
    vad_analyzer,
) -> Pipeline:
    """Pipeline variant for local mic/speaker mode with an explicit VAD processor.

    Pipeline: Transport -> VAD -> STT -> LangGraph -> TTS -> Transport
    """
    from pipecat.processors.audio.vad_processor import VADProcessor

    stt = create_deepgram_stt()
    tts = create_elevenlabs_tts(voice_id=persona_voice_id)
    graph_processor = LangGraphProcessor(
        learner_state=learner_state,
        session_state=session_state,
        is_onboarding=is_onboarding,
    )
    vad = VADProcessor(vad_analyzer=vad_analyzer)

    pipeline = Pipeline(
        [
            transport.input(),
            vad,
            stt,
            graph_processor,
            tts,
            transport.output(),
        ]
    )

    return pipeline
