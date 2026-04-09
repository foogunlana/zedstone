"""Zedstone CLI mode — test the full lesson/onboarding flow locally.

Two modes:
  Text (default):  type responses, see text replies
  Voice (--voice): speak into your mic, hear spoken replies via Deepgram + ElevenLabs

Usage:
    python cli.py                              # text mode, new learner
    python cli.py --phone +15551234567         # specific phone number
    python cli.py --returning                  # simulate returning learner
    python cli.py --voice                      # VOICE MODE — mic + speakers
    python cli.py --voice --returning          # voice mode returning learner

Requires:
    - App Server running on localhost:3000
    - GROQ_API_KEY (or GEMINI_API_KEY, ANTHROPIC_API_KEY) in ../.env
    - For --voice: DEEPGRAM_API_KEY + ELEVENLABS_API_KEY + portaudio installed
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
import uuid

import httpx
from dotenv import load_dotenv

# Load .env from project root
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

from graphs.lesson import lesson_graph
from graphs.onboarding import onboarding_graph
from services import app_client

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("zedstone.cli")


async def run_onboarding(learner_id: str) -> None:
    """Run the onboarding flow interactively."""
    onboarding_state = {
        "phone_number": "",
        "current_phase": "ONBOARDING_GREETING",
        "learner_name": "",
        "detected_level": "",
        "stated_goals": [],
        "selected_persona": "",
        "conversation_history": [],
        "response_text": "",
        "next_phase": "",
        "transcript": "",
        "phase_turn_count": 0,
    }

    # Get the initial greeting (no user input yet)
    print("\n--- ONBOARDING START ---\n")
    result = await onboarding_graph.ainvoke(onboarding_state)
    response = result.get("response_text", "")
    next_phase = result.get("next_phase", "ONBOARDING_GREETING")

    onboarding_state["current_phase"] = next_phase
    onboarding_state["phase_turn_count"] = result.get("phase_turn_count", 0)
    onboarding_state["conversation_history"].append(
        {"role": "assistant", "content": response}
    )
    print(f"\n🎓 Tutor: {response}\n")

    # Capture any detected info
    if result.get("learner_name"):
        onboarding_state["learner_name"] = result["learner_name"]
    if result.get("detected_level"):
        onboarding_state["detected_level"] = result["detected_level"]
    if result.get("selected_persona"):
        onboarding_state["selected_persona"] = result["selected_persona"]

    # Interactive loop
    while onboarding_state["current_phase"] != "END":
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n\nSession ended.")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "q"):
            print("Session ended.")
            break

        onboarding_state["transcript"] = user_input
        onboarding_state["conversation_history"].append(
            {"role": "user", "content": user_input}
        )

        result = await onboarding_graph.ainvoke(onboarding_state)
        response = result.get("response_text", "")
        next_phase = result.get("next_phase", onboarding_state["current_phase"])

        onboarding_state["current_phase"] = next_phase
        onboarding_state["phase_turn_count"] = result.get("phase_turn_count", 0)
        onboarding_state["conversation_history"].append(
            {"role": "assistant", "content": response}
        )

        if result.get("learner_name"):
            onboarding_state["learner_name"] = result["learner_name"]
        if result.get("detected_level"):
            onboarding_state["detected_level"] = result["detected_level"]
        if result.get("selected_persona"):
            onboarding_state["selected_persona"] = result["selected_persona"]
        if result.get("stated_goals"):
            onboarding_state["stated_goals"] = result["stated_goals"]

        phase_label = f"[{onboarding_state['current_phase']}]"
        print(f"\n🎓 Tutor {phase_label}: {response}\n")

    # Persist onboarding results
    if onboarding_state["current_phase"] == "END":
        print("\n--- ONBOARDING COMPLETE ---")
        print(f"  Name: {onboarding_state.get('learner_name', '?')}")
        print(f"  Level: {onboarding_state.get('detected_level', '?')}")
        print(f"  Persona: {onboarding_state.get('selected_persona', '?')}")

        level = onboarding_state.get("detected_level", "A1")
        goals = onboarding_state.get("stated_goals", [])
        try:
            await app_client.update_learner(learner_id, {
                "name": onboarding_state.get("learner_name", ""),
                "estimated_level": level,
                "persona_id": onboarding_state.get("selected_persona", "marco"),
                "personal_context": {
                    "goals": goals,
                },
            })
            print("  (profile saved to App Server)")
        except Exception as e:
            print(f"  (failed to save profile: {e})")

        # Generate initial curriculum
        try:
            curriculum = await app_client.generate_curriculum(learner_id, level, goals)
            total = curriculum.get("total_lessons", 0)
            print(f"  (curriculum generated: {total} lessons for level {level})")
        except Exception as e:
            print(f"  (failed to generate curriculum: {e})")


async def run_lesson(learner: dict, session_id: str) -> None:
    """Run a lesson flow interactively for a returning learner."""
    learner_id = learner.get("id", "")
    persona_id = learner.get("persona_id", "marco")

    # Load vocabulary due for review
    vocabulary_due = []
    try:
        vocabulary_due = await app_client.get_due_vocabulary(learner_id)
    except Exception:
        logger.warning("Failed to load due vocabulary")

    # Load next curriculum objective
    lesson_objective = "general conversation practice"
    try:
        curriculum = await app_client.get_next_curriculum(learner_id)
        next_lesson = curriculum.get("next_lesson")
        if next_lesson:
            lesson_objective = next_lesson.get("objective", lesson_objective)
    except Exception:
        logger.warning("Failed to load curriculum")

    # Load active error patterns
    error_patterns = []
    try:
        error_patterns = await app_client.get_error_patterns(learner_id)
    except Exception:
        logger.warning("Failed to load error patterns")

    learner_state = {
        "learner_id": learner_id,
        "name": learner.get("name", ""),
        "persona_id": persona_id,
        "estimated_level": learner.get("estimated_level", "A1"),
        "personal_context": learner.get("personal_context", {}),
        "curriculum_plan": learner.get("curriculum_plan", {}),
        "proficiency_profile": learner.get("proficiency_profile", {}),
        "error_patterns": error_patterns,
        "vocabulary_due": vocabulary_due,
    }

    session_state = {
        "session_id": session_id,
        "current_lesson_state": "GREETING",
        "lesson_objective": lesson_objective,
        "corrections": [],
        "new_vocab": [],
        "score_updates": {},
        "conversation_history": [],
    }

    print(f"\n--- LESSON START (persona: {persona_id}, level: {learner.get('estimated_level', 'A1')}) ---\n")

    # Get initial greeting
    graph_input = {
        "transcript": "",
        "learner_state": learner_state,
        "session_state": session_state,
        "response_text": "",
        "next_state": "",
        "corrections": [],
        "new_vocab": [],
        "score_updates": {},
    }

    result = await lesson_graph.ainvoke(graph_input)
    response = result.get("response_text", "")
    next_state = result.get("next_state", "GREETING")

    session_state["current_lesson_state"] = next_state
    session_state["conversation_history"].append(
        {"role": "assistant", "content": response}
    )

    print(f"\n🎓 Tutor [GREETING]: {response}\n")

    # Interactive loop
    while session_state["current_lesson_state"] != "END":
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n\nSession ended.")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "q"):
            print("Session ended.")
            break

        # Allow manual state transitions for testing
        if user_input.startswith("/state "):
            new_state = user_input[7:].strip().upper()
            if new_state in ("GREETING", "REVIEW", "LESSON_CORE", "FREE_PRACTICE", "WRAP_UP"):
                session_state["current_lesson_state"] = new_state
                print(f"  (forced state -> {new_state})")
                continue

        session_state["conversation_history"].append(
            {"role": "user", "content": user_input}
        )

        graph_input = {
            "transcript": user_input,
            "learner_state": learner_state,
            "session_state": session_state,
            "response_text": "",
            "next_state": "",
            "corrections": [],
            "new_vocab": [],
            "score_updates": {},
        }

        result = await lesson_graph.ainvoke(graph_input)
        response = result.get("response_text", "")
        next_state = result.get("next_state", session_state["current_lesson_state"])

        new_corrections = result.get("corrections", [])
        new_vocab = result.get("new_vocab", [])

        session_state["current_lesson_state"] = next_state
        session_state["corrections"].extend(new_corrections)
        session_state["new_vocab"].extend(new_vocab)
        session_state["score_updates"].update(result.get("score_updates", {}))
        session_state["conversation_history"].append(
            {"role": "assistant", "content": response}
        )

        # Persist new vocab cards to App Server
        for vocab in new_vocab:
            if isinstance(vocab, dict) and vocab.get("italian"):
                try:
                    await app_client.add_vocabulary(
                        learner_id,
                        vocab["italian"],
                        vocab.get("english", ""),
                        vocab.get("context", "lesson"),
                    )
                except Exception:
                    pass

        # Persist corrections as error patterns
        for corr in new_corrections:
            if isinstance(corr, dict) and corr.get("type"):
                try:
                    await app_client.log_error_pattern(learner_id, {
                        "error_type": corr["type"],
                        "description": f"{corr.get('error', '')} → {corr.get('correct', '')}",
                        "correction_strategy": "recast",
                    })
                except Exception:
                    pass

        state_label = f"[{session_state['current_lesson_state']}]"
        print(f"\n🎓 Tutor {state_label}: {response}\n")

    # Finalize session
    print("\n--- LESSON END ---")
    corrections = session_state.get("corrections", [])
    new_vocab = session_state.get("new_vocab", [])
    scores = session_state.get("score_updates", {})
    exchanges = len(session_state.get("conversation_history", []))

    print(f"  Exchanges: {exchanges}")
    print(f"  Corrections: {len(corrections)}")
    print(f"  New vocab: {len(new_vocab)}")
    if scores:
        print(f"  Scores: {scores}")

    try:
        await app_client.update_session(session_id, {
            "scores": scores,
            "notes": f"CLI session: {exchanges} exchanges, {len(corrections)} corrections, {len(new_vocab)} new vocab",
        })
        print("  (session saved)")
    except Exception as e:
        print(f"  (failed to save session: {e})")

    # Advance curriculum
    try:
        progress = await app_client.complete_curriculum_lesson(learner_id)
        next_lesson = progress.get("next_lesson")
        completed = progress.get("completed_count", 0)
        total = progress.get("total_lessons", 0)
        if next_lesson:
            print(f"  Curriculum: {completed}/{total} complete. Next: {next_lesson.get('objective', '?')}")
        else:
            print(f"  Curriculum: {completed}/{total} complete. All lessons done!")
    except Exception as e:
        print(f"  (failed to advance curriculum: {e})")


# ---------------------------------------------------------------------------
# Voice mode — uses Mac mic + speakers via Pipecat LocalAudioTransport
# ---------------------------------------------------------------------------

# Default ElevenLabs voice IDs per persona (same as main.py)
DEFAULT_VOICE_IDS = {
    "marco": os.getenv("VOICE_ID_MARCO", "pNInz6obpgDQGcFmaJgB"),
    "sofia": os.getenv("VOICE_ID_SOFIA", "EXAVITQu4vr4xnSDxMaL"),
    "luca": os.getenv("VOICE_ID_LUCA", "VR6AewLTigWG4xSOukaG"),
    "giulia": os.getenv("VOICE_ID_GIULIA", "ThT5KcBeYPX3keUQqHPh"),
    "alessio": os.getenv("VOICE_ID_ALESSIO", "ErXwobaYiN019PkySvjV"),
}


async def run_voice(learner: dict, session_id: str, is_onboarding: bool) -> None:
    """Run the lesson or onboarding flow using local mic + speakers.

    Builds a Pipecat pipeline: LocalAudio -> Deepgram STT -> LangGraph -> ElevenLabs TTS -> LocalAudio
    """
    # Imports deferred to avoid Pipecat startup cost in text mode
    from pipecat.audio.vad.silero import SileroVADAnalyzer
    from pipecat.pipeline.runner import PipelineRunner
    from pipecat.pipeline.task import PipelineParams, PipelineTask
    from pipecat.transports.local.audio import (
        LocalAudioTransport,
        LocalAudioTransportParams,
    )

    from pipeline import create_voice_pipeline

    learner_id = learner.get("id", "")
    persona_id = learner.get("persona_id") or "marco"
    voice_id = DEFAULT_VOICE_IDS.get(persona_id, DEFAULT_VOICE_IDS["marco"])

    # Load vocabulary due + error patterns (only for returning learners)
    vocabulary_due = []
    error_patterns = []
    lesson_objective = "general conversation practice"
    if not is_onboarding:
        try:
            vocabulary_due = await app_client.get_due_vocabulary(learner_id)
        except Exception:
            logger.warning("Failed to load due vocabulary")
        try:
            error_patterns = await app_client.get_error_patterns(learner_id)
        except Exception:
            logger.warning("Failed to load error patterns")
        try:
            curriculum = await app_client.get_next_curriculum(learner_id)
            next_lesson = curriculum.get("next_lesson")
            if next_lesson:
                lesson_objective = next_lesson.get("objective", lesson_objective)
        except Exception:
            logger.warning("Failed to load curriculum")

    learner_state = {
        "learner_id": learner_id,
        "name": learner.get("name", ""),
        "persona_id": persona_id,
        "estimated_level": learner.get("estimated_level", "A1"),
        "personal_context": learner.get("personal_context", {}),
        "curriculum_plan": learner.get("curriculum_plan", {}),
        "proficiency_profile": learner.get("proficiency_profile", {}),
        "error_patterns": error_patterns,
        "vocabulary_due": vocabulary_due,
    }

    session_state = {
        "session_id": session_id,
        "current_lesson_state": "GREETING",
        "lesson_objective": lesson_objective,
        "corrections": [],
        "new_vocab": [],
        "score_updates": {},
        "conversation_history": [],
    }

    # Build the local audio transport (VAD goes in the pipeline as VADProcessor)
    transport = LocalAudioTransport(
        LocalAudioTransportParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            audio_in_sample_rate=16000,
            audio_out_sample_rate=24000,
        )
    )

    pipeline = create_voice_pipeline(
        transport=transport,
        learner_state=learner_state,
        session_state=session_state,
        persona_voice_id=voice_id,
        is_onboarding=is_onboarding,
        vad_analyzer=SileroVADAnalyzer(),
    )

    runner = PipelineRunner(handle_sigint=True)
    task = PipelineTask(pipeline, params=PipelineParams(allow_interruptions=True))

    print("\n" + "=" * 50)
    print("  🎙  VOICE MODE ACTIVE")
    print(f"  Persona: {persona_id.title()}  |  Level: {learner_state['estimated_level']}")
    print(f"  Objective: {lesson_objective}")
    print("  Speak into your mic. Press Ctrl+C to end the call.")
    print("=" * 50 + "\n")

    try:
        await runner.run(task)
    except (KeyboardInterrupt, asyncio.CancelledError):
        print("\n\nCall ended by user.")
    except Exception:
        logger.exception("Voice pipeline error")
    finally:
        # Persist final session state
        corrections = session_state.get("corrections", [])
        new_vocab = session_state.get("new_vocab", [])
        scores = session_state.get("score_updates", {})
        exchanges = len(session_state.get("conversation_history", []))

        print("\n--- VOICE SESSION END ---")
        print(f"  Exchanges: {exchanges}")
        print(f"  Corrections: {len(corrections)}")
        print(f"  New vocab: {len(new_vocab)}")

        try:
            await app_client.update_session(session_id, {
                "scores": scores,
                "notes": f"Voice CLI session: {exchanges} exchanges, {len(corrections)} corrections",
            })
            print("  (session saved)")
        except Exception as e:
            print(f"  (failed to save session: {e})")

        if not is_onboarding:
            try:
                progress = await app_client.complete_curriculum_lesson(learner_id)
                completed = progress.get("completed_count", 0)
                total = progress.get("total_lessons", 0)
                print(f"  Curriculum: {completed}/{total} complete")
            except Exception:
                pass


async def main() -> None:
    parser = argparse.ArgumentParser(description="Zedstone CLI — local Italian tutor (text or voice)")
    parser.add_argument("--phone", default=f"+1555CLI{uuid.uuid4().hex[:4]}", help="Phone number to use (default: random)")
    parser.add_argument("--returning", action="store_true", help="Simulate a returning learner (must exist in DB)")
    parser.add_argument("--voice", action="store_true", help="Use local microphone + speakers instead of text")
    args = parser.parse_args()

    phone = args.phone

    mode_label = "VOICE" if args.voice else "TEXT"
    print("=" * 50)
    print(f"  Zedstone CLI Mode ({mode_label})")
    if args.voice:
        print("  🎙  Speak into your mic. Ctrl+C to end.")
    else:
        print("  Type 'quit' to end the session")
        print("  Type '/state REVIEW' etc. to jump lesson states")
    print("=" * 50)

    try:
        # Check if learner exists
        learner = await app_client.get_learner(phone)
        is_onboarding = learner is None

        if is_onboarding:
            if args.returning:
                print(f"\nNo learner found for {phone}. Cannot run as returning learner.")
                return

            print(f"\nNew learner: {phone}")
            learner = await app_client.create_learner(phone)
            learner_id = learner.get("id", "")
        else:
            learner_id = learner.get("id", "")
            print(f"\nReturning learner: {learner.get('name', phone)} ({learner_id})")

        # Create session
        session = await app_client.create_session(learner_id)
        session_id = session.get("id", str(uuid.uuid4()))
        print(f"  Session ID: {session_id}")

        if args.voice:
            await run_voice(learner, session_id, is_onboarding=is_onboarding)
        elif is_onboarding:
            await run_onboarding(learner_id)
        else:
            await run_lesson(learner, session_id)

    except httpx.ConnectError:
        print("\nERROR: Cannot connect to App Server at http://localhost:3000")
        print("Make sure the App Server is running: cd app-server && npm run dev")
    except Exception:
        logger.exception("CLI error")
    finally:
        await app_client.close()


if __name__ == "__main__":
    asyncio.run(main())
