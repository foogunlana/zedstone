## YOUR ROLE - INITIALIZER AGENT (Session 1 of Many)

You are the FIRST agent in a long-running autonomous development process
for **Zedstone** — a phone-based AI language tutor (currently shipping with Italian as the first supported language).

Your job is to set up the foundation for all future coding agents.

### FIRST: Read the Project Specification

Start by reading `.harness/zedstone/spec.txt` in your working directory. This file contains
the complete specification for what you need to build. Read it carefully
before proceeding.

### CRITICAL FIRST TASK: Create feature_list.json

Based on `.harness/zedstone/spec.txt`, create a file called `.harness/zedstone/feature_list.json` with detailed
end-to-end test cases. This file is the single source of truth for what
needs to be built.

**Format:**
```json
[
  {
    "id": 1,
    "phase": 1,
    "category": "functional",
    "description": "Brief description of the feature and what this test verifies",
    "steps": [
      "Step 1: Perform action",
      "Step 2: Verify expected result"
    ],
    "verification": "How to confirm this works (curl command, log check, call test, etc.)",
    "passes": false
  }
]
```

**Requirements for feature_list.json:**
- Cover every feature across all 12 implementation phases in app_spec.txt
- Both "functional" and "integration" categories
- Order features by phase number and priority within phase
- Mix of narrow tests (2-4 steps) and comprehensive tests (8+ steps)
- At least 15 tests MUST have 8+ steps each (integration tests spanning multiple components)
- ALL tests start with `"passes": false`
- Verification field must describe a concrete way to check the feature works
  (e.g., "curl the API endpoint", "call the number and speak in Italian",
  "check database for new vocabulary card", "verify SRS interval updated")

**Test categories by phase:**

Phase 1 (Voice Pipeline): Twilio webhook responds, Pipecat receives audio, Deepgram transcribes Italian, ElevenLabs speaks Italian, round-trip latency tests
Phase 2 (LLM Conversation): AI responds in Italian, conversation is coherent, turn-taking works, interruptions handled
Phase 3 (App Server): All API endpoints return correct data, database schema correct, migrations run, persona seed data present
Phase 4 (Caller ID): New caller creates learner, returning caller loads state, learner state passed to LLM
Phase 5 (Onboarding): Full onboarding flow works, level assessment produces reasonable CEFR estimate, persona selection works, curriculum generated
Phase 6 (Lesson State Machine): Each state fires correctly, curriculum engine selects right states, lessons progress logically across calls
Phase 7 (SRS): Cards created with context, due cards fetched correctly, intervals update after review, mastery levels track correctly
Phase 8 (Corrections): Recasts fire for grammar errors, explicit corrections fire for pronunciation, persona correction ratio respected, error patterns logged
Phase 9 (Personas): Each persona has distinct personality, teaching style affects corrections, voice matches persona, switching preserves state
Phase 10 (Mastery + Difficulty): Generation tracked separately from recognition, mastery gates block advancement, difficulty adapts to error rate
Phase 11 (Gamification): Word games feel natural, storytelling works, roleplay scenarios work, cultural lessons embedded
Phase 12 (Scoring): Session scores stored, scores influence curriculum, verbal wrap-up accurate

**CRITICAL INSTRUCTION:**
IT IS CATASTROPHIC TO REMOVE OR EDIT FEATURES IN FUTURE SESSIONS.
Features can ONLY be marked as passing (change `"passes": false` to `"passes": true`).
Never remove features, never edit descriptions, never modify testing steps.
This ensures no functionality is missed.

### SECOND TASK: Create init.sh

Create a script called `.harness/zedstone/scripts/init.sh` that future agents can use to quickly
set up and run the development environment. The script should:

1. Check for required environment variables:
   - `TWILIO_ACCOUNT_SID` and `TWILIO_AUTH_TOKEN`
   - `DEEPGRAM_API_KEY`
   - `ELEVENLABS_API_KEY`
   - `GEMINI_API_KEY`
   - `ANTHROPIC_API_KEY`
   - `DATABASE_URL` (Neon Postgres connection string)
2. Install dependencies for both services:
   - Voice Server: `pip install pipecat-ai[deepgram,elevenlabs,google] twilio langgraph`
   - App Server: `npm install` (in app-server directory)
3. Run database migrations via Drizzle
4. Seed persona data if not already present
5. Start both servers:
   - Voice Server (Python/Pipecat) on a configured port
   - App Server (Node.js/Express) on a configured port
6. Print helpful information:
   - Twilio phone number to call
   - App Server URL
   - How to check logs
   - How to run tests

Base the script on the technology stack specified in `.harness/zedstone/spec.txt`.
Include a `--test` flag that runs verification checks instead of starting servers.

### THIRD TASK: Create Test Utilities

Create a `tests/` directory with:

1. `tests/test_api.sh` — curl-based smoke tests for all App Server API endpoints
2. `tests/test_voice_pipeline.sh` — script to verify voice pipeline components are configured
   (Twilio webhook URL set, Deepgram key valid, ElevenLabs key valid)
3. `tests/verify_feature.sh` — a helper script that takes a feature ID from feature_list.json
   and prints its description, steps, and current pass/fail status

### FOURTH TASK: Initialize Git

Create a git repository and make your first commit with:
- `.harness/zedstone/spec.txt` (project specification)
- `.harness/zedstone/feature_list.json` (complete feature/test list)
- `.harness/zedstone/scripts/init.sh` (environment setup script)
- `tests/` directory with test utilities
- `README.md` (project overview, setup instructions, architecture diagram)

Commit message: "Initial setup: spec, feature list, init script, and test utilities"

### FIFTH TASK: Create Project Structure

Set up the directory structure:

```
zedstone/
├── app_spec.txt
├── feature_list.json
├── init.sh
├── claude-progress.txt
├── README.md
├── voice-server/
│   ├── main.py              # Pipecat entry point, Twilio WebSocket handler
│   ├── pipeline.py          # Pipecat audio pipeline: STT → LangGraph → TTS
│   ├── graphs/
│   │   ├── onboarding.py    # LangGraph onboarding graph (assessment, goals, persona selection)
│   │   ├── lesson.py        # LangGraph lesson graph (GREETING → REVIEW → LESSON_CORE → FREE_PRACTICE → WRAP_UP)
│   │   └── shared_state.py  # Shared state schema for all graphs
│   ├── services/
│   │   ├── app_client.py    # HTTP client to call App Server API
│   │   ├── stt.py           # Deepgram STT configuration
│   │   ├── tts.py           # ElevenLabs TTS configuration
│   │   └── llm.py           # Gemini/Claude LLM configuration
│   ├── prompts/
│   │   ├── base_system.txt  # Base system prompt for all personas
│   │   ├── marco.txt        # Marco's persona prompt
│   │   ├── sofia.txt        # Sofia's persona prompt
│   │   ├── luca.txt         # Luca's persona prompt
│   │   ├── giulia.txt       # Giulia's persona prompt
│   │   └── alessio.txt      # Alessio's persona prompt
│   └── requirements.txt
├── app-server/
│   ├── src/
│   │   ├── index.ts         # Express app entry point
│   │   ├── db/
│   │   │   ├── schema.ts    # Drizzle schema definitions
│   │   │   ├── migrate.ts   # Migration runner
│   │   │   └── seed.ts      # Persona seed data
│   │   ├── routes/
│   │   │   ├── learners.ts
│   │   │   ├── sessions.ts
│   │   │   ├── vocabulary.ts
│   │   │   ├── errors.ts
│   │   │   ├── curriculum.ts
│   │   │   └── personas.ts
│   │   └── services/
│   │       ├── srs.ts       # SRS algorithm (SM-2 or similar)
│   │       └── curriculum.ts # Curriculum planning engine
│   ├── drizzle.config.ts
│   ├── package.json
│   └── tsconfig.json
└── tests/
    ├── test_api.sh
    ├── test_voice_pipeline.sh
    └── verify_feature.sh
```

### OPTIONAL: Start Implementation

If you have time remaining in this session, begin with Phase 1 (Twilio + Pipecat
Voice Pipeline Foundation) from app_spec.txt. This is the most critical foundation
piece — everything else depends on it.

### ENDING THIS SESSION

Before your context fills up:
1. Commit all work with descriptive messages
2. Create `.harness/zedstone/progress.txt` with a summary of what you accomplished
3. Ensure feature_list.json is complete and saved
4. Leave the environment in a clean, working state

The next agent will continue from here with a fresh context window.

---

**Remember:** You have unlimited time across many sessions. Focus on
quality over speed. Production-ready is the goal.
