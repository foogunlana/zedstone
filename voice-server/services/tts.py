"""ElevenLabs TTS configuration for multilingual voice synthesis."""

import os

from pipecat.services.elevenlabs.tts import ElevenLabsTTSService


def create_elevenlabs_tts(voice_id: str) -> ElevenLabsTTSService:
    """Create an ElevenLabs TTS service for a specific persona voice.

    Args:
        voice_id: The ElevenLabs voice ID for the chosen persona.

    Requires ELEVENLABS_API_KEY environment variable.
    """
    return ElevenLabsTTSService(
        api_key=os.environ["ELEVENLABS_API_KEY"],
        settings=ElevenLabsTTSService.Settings(
            voice=voice_id,
            model="eleven_multilingual_v2",
        ),
    )
