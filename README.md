# Zedstone

Phone-based AI language tutor. Call a number, have a conversation, learn a language.

Currently supports **Italian**. Architecture is language-agnostic.

## Architecture

```
Phone → Twilio → Pipecat (audio pipeline)
                    ↓
              Deepgram STT (speech → text)
                    ↓
              LangGraph (in-process, lesson logic)
                ├── Lesson state machine
                ├── Correction decisions
                ├── SRS vocabulary scheduling
                └── Curriculum planning
                    ↓
              LLM (Gemini 2.5 Flash / Claude)
                    ↓
              ElevenLabs TTS (text → speech)
                    ↓
              Pipecat → Twilio → Phone
```

**Voice Server** (Python/Pipecat/LangGraph) — handles calls, audio pipeline, lesson logic
**App Server** (Node.js/Express/Drizzle/Postgres) — persistent state, SRS, curriculum, personas

## Setup

```bash
# Set environment variables (see init.sh for full list)
export TWILIO_ACCOUNT_SID=...
export DATABASE_URL=...
# ... etc

# Run setup and start servers
./init.sh

# Run in test mode (verify configuration)
./init.sh --test
```

## Testing

```bash
# API smoke tests
bash tests/test_api.sh

# Voice pipeline checks
bash tests/test_voice_pipeline.sh

# Check specific feature
bash tests/verify_feature.sh 10

# Check all features
bash tests/verify_feature.sh all

# Check a phase
bash tests/verify_feature.sh phase 3
```

## Project Structure

```
├── prompts/           # Harness prompts for autonomous coding
├── voice-server/      # Python/Pipecat/LangGraph voice pipeline
├── app-server/        # Node.js/Express/Drizzle API server
├── tests/             # Test utilities
├── feature_list.json  # Feature tracking (source of truth)
├── init.sh            # Setup and startup script
└── claude-progress.txt # Session progress notes
```
