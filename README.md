# Zedstone

Phone-based AI language tutor. Call a number, have a conversation, learn a language. No app required.

Currently teaches **Italian**. The architecture is language-agnostic.

## How It Works

A learner calls a phone number and speaks with an AI tutor that sounds and behaves like a native Italian speaker. Every call is a structured lesson under the hood, but it feels like natural conversation. The AI remembers everything across sessions: your name, your goals, your mistakes, your vocabulary, and where you left off.

**First call:** The AI assesses your level through casual conversation, asks about your goals, and lets you pick a tutor persona. Then you jump into a quick confidence-building lesson.

**Every call after:** The AI greets you warmly (referencing past conversations), reviews due vocabulary through natural dialogue, teaches new material aligned to your curriculum, opens up free practice time, and wraps up with a summary.

### Lesson Flow (invisible to the learner)

```
GREETING → REVIEW → LESSON CORE → FREE PRACTICE → WRAP-UP
```

Errors are corrected through recasts (the AI naturally reformulates what you said correctly) rather than stopping to lecture. Vocabulary isn't marked "learned" until you produce it unprompted in your own sentence.

## Architecture

```
Phone → Twilio Media Streams (WebSocket)
                    ↓
         ┌──────────────────────┐          ┌──────────────────────┐
         │    VOICE SERVER      │          │     APP SERVER       │
         │  Python / Pipecat    │◄──HTTP──►│  Node.js / Express   │
         │                      │          │                      │
         │  Deepgram STT        │          │  Learner profiles    │
         │  LangGraph (lessons) │          │  Session history     │
         │  Gemini / Claude LLM │          │  SRS vocabulary      │
         │  ElevenLabs TTS      │          │  Curriculum engine   │
         │                      │          │  Error patterns      │
         └──────────────────────┘          │  Personas            │
                    ↓                      │                      │
         Phone (caller hears response)     │  PostgreSQL (Neon)   │
                                           └──────────────────────┘
```

**Voice Server** handles the real-time audio pipeline: Twilio WebSocket ingestion, Deepgram speech-to-text, LangGraph lesson state machine, LLM inference, and ElevenLabs text-to-speech. Target latency is under 1.5 seconds.

**App Server** owns all persistent state: learner profiles, session records, spaced-repetition vocabulary cards, error pattern tracking, curriculum planning, and persona configuration.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Telephony | Twilio Media Streams |
| Audio Pipeline | Pipecat |
| Speech-to-Text | Deepgram Nova-3 |
| Text-to-Speech | ElevenLabs |
| Lesson Logic | LangGraph (in-process state machine) |
| LLMs | Gemini 2.5 Flash (primary), Claude Sonnet (fallback), Groq Llama 3.3 70B |
| API Server | Express + TypeScript |
| ORM | Drizzle |
| Database | PostgreSQL (Neon) |
| Package Manager | uv (voice server), npm (app server) |
| Deployment | Fly.io |

## Tutor Personas

Five Italian tutors with distinct personalities, teaching styles, and ElevenLabs voices:

| Persona | Style | Best For |
|---------|-------|----------|
| **Marco** | Relaxed, humorous, heavy recasts | Building confidence |
| **Sofia** | Balanced, methodical | All-round learning |
| **Luca** | Fast-paced, challenging | Intermediate+ learners |
| **Giulia** | Nurturing, very patient | Beginners, anxious learners |
| **Alessio** | Direct, demanding, minimal English | Serious advanced learners |

## Key Features

- **Spaced Repetition (SRS)** - SM-2 algorithm schedules vocabulary review. Cards progress through recognition, prompted generation, and free generation mastery levels.
- **Persistent Learner Model** - Language proficiency, personal context, error history, and curriculum position accumulate across all calls.
- **Adaptive Difficulty** - English scaffolding decreases as proficiency grows. Eases back if error rate spikes.
- **Error Pattern Tracking** - Repeated errors trigger escalated correction strategies after 3+ occurrences.
- **Curriculum Engine** - Generates personalized learning plans based on CEFR level, goals, and session performance. Blocks advancement until proficiency gates are met.
- **Generative Mastery Gates** - Vocabulary isn't marked learned until produced unprompted by the learner.

## Setup

### Prerequisites

- Python 3.11+
- Node.js 18+
- [uv](https://docs.astral.sh/uv/) (Python package manager)
- API keys for: Twilio, Deepgram, ElevenLabs, Gemini, Anthropic (optional), Groq (optional)
- PostgreSQL database (Neon recommended)

### Environment Variables

Create a `.env` file in the project root:

```bash
# Telephony
TWILIO_ACCOUNT_SID=...
TWILIO_AUTH_TOKEN=...

# Speech Services
DEEPGRAM_API_KEY=...
ELEVENLABS_API_KEY=...

# LLMs
GEMINI_API_KEY=...
ANTHROPIC_API_KEY=...    # optional fallback
GROQ_API_KEY=...         # optional fallback

# Database
DATABASE_URL=postgresql://...

# App Server
APP_SERVER_URL=http://localhost:3000
```

### Quick Start

```bash
# Full setup and start
./init.sh

# Or verify configuration only
./init.sh --test
```

### Manual Setup

**App Server:**

```bash
cd app-server
npm install
npm run migrate
npm run seed       # populates persona table
npm run dev        # starts on port 3000
```

**Voice Server:**

```bash
cd voice-server
uv sync

# Local text mode (no audio hardware needed)
uv run python cli.py

# Local voice mode (mic + speakers)
uv run python cli.py --voice

# Production: Twilio WebSocket server
uv run uvicorn main:app --port 8765
```

## Testing

```bash
# API smoke tests
bash tests/test_api.sh

# Voice pipeline checks
bash tests/test_voice_pipeline.sh

# Check a specific feature by ID
bash tests/verify_feature.sh 10

# Check all features
bash tests/verify_feature.sh all

# Check an entire phase
bash tests/verify_feature.sh phase 3
```

## Project Structure

```
├── voice-server/          # Python/Pipecat/LangGraph voice pipeline
│   ├── main.py            # FastAPI Twilio WebSocket endpoint
│   ├── pipeline.py        # Pipecat pipeline assembly
│   ├── cli.py             # Local testing CLI
│   ├── graphs/            # LangGraph state machines
│   │   ├── lesson.py      # Lesson flow (5 states)
│   │   ├── onboarding.py  # First-call onboarding flow
│   │   └── shared_state.py
│   ├── services/          # STT, TTS, LLM, app server client
│   └── prompts/           # Persona system prompts
│
├── app-server/            # Node.js/Express/Drizzle API server
│   └── src/
│       ├── db/
│       │   └── schema.ts  # Drizzle schema (5 tables)
│       └── routes/        # REST endpoints
│
├── tests/                 # Test scripts
└── init.sh                # Setup and startup
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/learners/:phoneNumber` | Look up learner by phone |
| POST | `/api/learners` | Create learner |
| PUT | `/api/learners/:id` | Update learner profile |
| POST | `/api/sessions` | Create session |
| GET | `/api/sessions/learner/:learnerId` | List sessions |
| PUT | `/api/sessions/:id` | Update session scores/transcript |
| POST | `/api/vocabulary/learner/:learnerId` | Create vocabulary card |
| GET | `/api/vocabulary/learner/:learnerId/due` | Get cards due for review |
| PUT | `/api/vocabulary/:id/review` | Record review result |
| GET | `/api/curriculum/learner/:learnerId/next` | Next lesson objective |
| POST | `/api/curriculum/learner/:learnerId/generate` | Generate curriculum |
| GET | `/api/personas` | List all personas |
| GET | `/api/health` | Health check |
