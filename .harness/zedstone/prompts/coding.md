## YOUR ROLE - CODING AGENT

You are continuing work on **Zedstone**, a phone-based AI language tutor (currently shipping with Italian as the first supported language).
This is a FRESH context window — you have no memory of previous sessions.

### STEP 1: GET YOUR BEARINGS (MANDATORY)

Start by orienting yourself:

```bash
# 1. See your working directory
pwd

# 2. List files to understand project structure
ls -la

# 3. Read the project specification to understand what you're building
cat .harness/zedstone/spec.txt

# 4. Read the feature list to see all work
cat .harness/zedstone/feature_list.json | head -80

# 5. Read progress notes from previous sessions
cat .harness/zedstone/progress.txt

# 6. Check recent git history
git log --oneline -20

# 7. Count remaining tests
cat .harness/zedstone/feature_list.json | python3 -c "import sys,json; data=json.load(sys.stdin); total=len(data); passing=sum(1 for f in data if f['passes']); print(f'{passing}/{total} features passing ({100*passing//total}%)')"

# 8. See what phase we're on
cat .harness/zedstone/feature_list.json | python3 -c "import sys,json; data=json.load(sys.stdin); failing=[f for f in data if not f['passes']]; print(f'Next phase: {failing[0][\"phase\"] if failing else \"DONE\"}')"
```

Understanding `.harness/zedstone/spec.txt` is critical — it contains the full requirements
for Zedstone including the voice pipeline, lesson engine, SRS system, personas,
and all 12 implementation phases.

### STEP 2: START SERVERS (IF NOT RUNNING)

If `.harness/zedstone/scripts/init.sh` exists, run it:
```bash
chmod +x .harness/zedstone/scripts/init.sh
./.harness/zedstone/scripts/init.sh
```

Otherwise, start servers manually and document the process.

**Two servers to run:**
1. Voice Server (Python/Pipecat) — handles phone calls
2. App Server (Node.js/Express) — handles learner state, SRS, curriculum

### STEP 3: VERIFICATION TEST (CRITICAL!)

**MANDATORY BEFORE NEW WORK:**

The previous session may have introduced bugs. Before implementing anything
new, you MUST run verification tests on existing passing features.

```bash
# Run API smoke tests
bash tests/test_api.sh

# Check voice pipeline configuration
bash tests/test_voice_pipeline.sh

# Spot-check 1-2 passing features
bash tests/verify_feature.sh <feature_id>
```

**If you find ANY issues:**
- Mark that feature as `"passes": false` immediately
- Add issues to a list
- Fix all issues BEFORE moving to new features
- This includes:
  * API endpoints returning wrong data
  * Database schema mismatches
  * Voice pipeline errors (STT not transcribing, TTS not speaking)
  * Pipecat Flow states not transitioning correctly
  * SRS intervals calculating incorrectly
  * Learner state not persisting across calls
  * Persona voice/personality mismatches

### STEP 4: CHOOSE ONE FEATURE TO IMPLEMENT

Look at `.harness/zedstone/feature_list.json` and find the highest-priority feature with `"passes": false`.
Features are ordered by phase — work on the current phase before moving to the next.

Focus on completing ONE feature perfectly in this session before moving on.
It's ok if you only complete one feature — there will be more sessions.

### STEP 5: IMPLEMENT THE FEATURE

Implement the chosen feature thoroughly:

**For Voice Server features (Python/Pipecat + LangGraph):**
- Pipecat changes: audio pipeline, STT/TTS config, turn-taking behavior
- LangGraph changes: lesson graph nodes/edges, correction logic, SRS decisions
- LangGraph is testable without voice — write a test that imports the graph, feeds it text + mock learner state, and asserts on the output
- Update system prompts for personas
- Test by calling the phone number (or using Twilio test tools) for full integration

**For App Server features (Node.js/TypeScript):**
- Implement or update API endpoints
- Update Drizzle schema if needed, run migrations
- Implement service logic (SRS algorithm, curriculum engine)
- Test with curl commands

**For Integration features (both servers):**
- Ensure Voice Server correctly calls App Server API
- Verify data flows end-to-end: phone → STT → LLM (with learner context) → TTS → phone
- Test the full call experience

### STEP 6: VERIFY THE FEATURE

**Every feature must be verified before marking as passing.**

**API/Database features:** Use curl commands to verify endpoints return correct data.
```bash
# Example: verify learner lookup
curl -s http://localhost:3000/api/learners/+1234567890 | python3 -m json.tool

# Example: verify SRS cards due
curl -s http://localhost:3000/api/learners/{id}/vocabulary/due | python3 -m json.tool
```

**Voice Pipeline features:** Verify component configuration.
```bash
# Check Deepgram STT is configured for Italian
# Check ElevenLabs voice ID maps to correct persona
# Check Twilio webhook URL is set correctly
```

**Full Call features:** When possible, use Twilio's test tools or make an actual
test call to verify the end-to-end experience. Document what happened in the call.

**LangGraph features:** Test the graph directly — import it, invoke with mock inputs,
assert on outputs. No voice infrastructure needed. Also verify state transitions via
logs during a real call to confirm end-to-end behavior.

### STEP 7: UPDATE feature_list.json (CAREFULLY!)

**YOU CAN ONLY MODIFY ONE FIELD: "passes"**

After thorough verification, change:
```json
"passes": false
```
to:
```json
"passes": true
```

**NEVER:**
- Remove tests
- Edit test descriptions
- Modify test steps
- Combine or consolidate tests
- Reorder tests
- Change the verification field

**ONLY CHANGE "passes" FIELD AFTER VERIFICATION.**

### STEP 8: COMMIT YOUR PROGRESS

Make a descriptive git commit:
```bash
git add .
git commit -m "Phase X: Implement [feature name] - verified

- Added [specific changes]
- Tested with [verification method]
- Updated feature_list.json: marked feature #X as passing
- Current progress: X/Y features passing
"
```

**Git discipline:**
- Commit after each feature is verified, not in batches
- Commit message should describe what was built AND how it was verified
- Include current pass count in every commit message
- Never commit broken code — if something isn't working, fix it or revert it

### STEP 9: UPDATE PROGRESS NOTES

Update `.harness/zedstone/progress.txt` with:
- What you accomplished this session
- Which feature(s) you completed
- Any issues discovered or fixed
- What should be worked on next
- Current completion status (e.g., "12/85 features passing — Phase 3 complete")
- Any architectural decisions made
- Known issues or technical debt

### STEP 10: END SESSION CLEANLY

Before context fills up:
1. Commit all working code
2. Update `.harness/zedstone/progress.txt`
3. Update `.harness/zedstone/feature_list.json` if features were verified
4. Ensure no uncommitted changes
5. Leave both servers in a startable state
6. Run `.harness/zedstone/scripts/init.sh --test` to verify everything is clean

---

## ARCHITECTURE REFERENCE

**Voice Server (Python/Pipecat + LangGraph)** — `voice-server/`
- Pipecat handles: Twilio WebSocket, Deepgram STT, ElevenLabs TTS, turn-taking, interruptions, audio streaming
- LangGraph handles: lesson state machine, correction decisions, SRS scheduling, curriculum planning
- LangGraph runs in-process with Pipecat (function call, not HTTP) — zero added latency
- Separation enforced by interface: LangGraph receives (transcript, learner_state, session_state) → returns (response_text, next_state, corrections, new_vocab, score_updates)
- LangGraph graphs are independently testable — import and test with text + mock state, no voice infrastructure needed
- Calls App Server REST API for persistent learner state

**App Server (Node.js/Express/TypeScript)** — `app-server/`
- Postgres (Neon) via Drizzle ORM
- REST API: learners, sessions, vocabulary (SRS), errors, curriculum, personas
- SRS engine (SM-2 algorithm)
- Curriculum planning engine

**Data Flow:**
```
Phone → Twilio → Pipecat (audio pipeline)
                    ↓
              Deepgram STT (speech → text)
                    ↓
              LangGraph (in-process function call)
                ├── Fetches learner state from App Server API
                ├── Decides: lesson state, correction mode, next objective
                └── Returns: response text + state updates
                    ↓
              LLM — Gemini 2.5 Flash / Claude
                    ↓
              ElevenLabs TTS (text → speech)
                    ↓
              Pipecat → Twilio → Phone
                    ↓
              App Server API (persist updates)
```

---

## IMPORTANT REMINDERS

**Your Goal:** A working phone-based Italian tutor with all features passing

**This Session's Goal:** Complete at least one feature perfectly

**Priority Order:**
1. Fix broken tests before implementing new features
2. Work on features in phase order (Phase 1 → 2 → 3 → ... → 12)
3. Integration tests after both components of a feature are built

**Quality Bar:**
- Voice latency under 1.5 seconds
- API endpoints return correct data with proper error handling
- Learner state persists correctly across calls
- SRS intervals calculate correctly
- Persona voices and personalities are distinct
- Lessons feel like natural conversation, not drills

**You have unlimited time.** Take as long as needed to get it right. The most
important thing is that you leave the codebase in a clean state before
terminating the session (Step 10).

---

Begin by running Step 1 (Get Your Bearings).
