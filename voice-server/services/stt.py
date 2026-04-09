"""Deepgram STT configuration for Italian speech recognition."""

import os

from pipecat.services.deepgram.stt import DeepgramSTTService


def create_deepgram_stt() -> DeepgramSTTService:
    """Create a Deepgram STT service configured for Italian with Nova-3.

    Requires DEEPGRAM_API_KEY environment variable.
    """
    return DeepgramSTTService(
        api_key=os.environ["DEEPGRAM_API_KEY"],
        settings=DeepgramSTTService.Settings(
            model="nova-3",
            language="it",
            smart_format=True,
            interim_results=True,
            utterance_end_ms=1000,
        ),
    )
