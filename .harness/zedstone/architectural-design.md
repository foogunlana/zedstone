# Zedstone: Phone-Based AI Language Tutor — MVP Design Spec

> Zedstone is a language tutor for any language. The MVP ships with Italian as the first supported language.

## 1. Product Vision

Zedstone is a phone-based AI language tutor that accumulates a deep model of you over time to deliver increasingly personalized, conversational lessons.


You call a phone number. An AI tutor picks up. You have a natural conversation — but behind the scenes, every call is a structured lesson. The AI knows your weaknesses, your life context, your goals, and your learning history. It uses all of that to make each session more relevant and effective than the last.

### Core Differentiators

- **Real phone call** — no app, no screen, hands-free. Practice while driving, walking, commuting.
- **Persistent learner model** — the AI accumulates everything about you across every call. Language weaknesses, life context, goals, personality. No competitor does this.
- **Covert lesson structure** — every call is a structured lesson disguised as natural conversation. You never feel like you're "doing a lesson."
- **Generative mastery** — you don't advance until you can produce the target knowledge yourself, not just recognize it.

### Market Context

No existing product combines: real phone number access + CEFR-aligned adaptive difficulty + persistent cross-session learner model. EnglishCall AI does phone calls but English-only with no structured progression. Talkio AI does 134 languages with CEFR but no phone access and no persistent memory. The "call a number to practice" concept has strong demand signals across HN, Reddit, and language learning communities, with no product fully owning the space.

## 2. MVP Scope

### In Scope

- One phone number for Italian
- Inbound call → AI picks up → conversational onboarding on first call (name, goals, expectations, covert level assessment)
- Subsequent calls: AI remembers you (by caller ID), picks up where you left off
- Structured lessons disguised as conversation
- Pronunciation → vocabulary → grammar → listening/cultural progression (Fluent Forever-inspired ordering)
- Recasts for most errors, explicit correction for pronunciation and persistent errors
- SRS-driven vocabulary review anchored to learner's real life context
- Generative mastery gates
- Gamified moments (word games, storytelling, comprehension challenges)
- 3-5 pre-built tutor personas with distinct teaching styles and ElevenLabs voices
- Persistent memory — everything about the learner accumulates
- Session scores stored internally

### Post-MVP

- Web dashboard with scores, progress graphs, historical metrics (pronunciation accuracy, vocabulary recall, grammar correctness, fluency, generative output ratio, listening comprehension)
- SMS summaries after calls
- Payment/billing/authentication
- Call duration limits
- Phone number verification flow
- Mandarin support
- Yoruba support (requires Google Chirp STT + self-hosted Facebook MMS-TTS)

## 3. User Journey

### First Call (Conversational Onboarding)

1. User calls the Italian number
2. AI greets warmly — introduces itself as the selected persona
3. Natural getting-to-know-you conversation that is secretly a diagnostic:
   - Greets in Italian, gauges response — did user understand? Reply in Italian or English?
   - Asks progressively complex questions: "Come ti chiami?" → "Cosa fai nella vita?" → "Raccontami della tua settimana"
   - Listens for: vocabulary range, verb tense accuracy, pronunciation patterns, hesitation frequency, self-correction
   - Tries different registers and topics to map comfort zone edges
   - Notes avoidance patterns (always uses present tense = can't conjugate past tense)
4. Asks about goals, timeline, why they're learning Italian
5. Recommends a proficiency standard (CEFR by default) with strong opinions, user decides
6. Ends with a light first lesson — low pressure, mostly conversational
7. Behind the scenes: builds proficiency profile, generates personalized curriculum plan
8. Briefly explains the curriculum and any milestones in ability that the AI expects the user to reach and how much time investment each needs
9. Asks the user if they want to commit to regular practice at a specific time - if so, they should set a reminder on their device

### Subsequent Calls

1. User calls → auto-identified via caller ID
2. AI greets personally, references past conversations or life context
3. Runs the structured lesson plan for today (invisible to user)
4. At wrap-up: brief verbal summary of what was practiced and what to work on

### Call Duration

- Early calls: 5-10 minutes (building the habit)
- Gradually increases as routine forms and learner progresses
- No hard time limit in MVP

## 4. Lesson Engine & Pedagogy

### Lesson State Machine (Pipecat Flows)

Each call progresses through states. Not all states fire every call — the curriculum engine decides which to include.

```
GREETING → REVIEW → LESSON_CORE → FREE_PRACTICE → WRAP_UP
```

**GREETING** — References previous calls or life context. Warm, personal.

**REVIEW** — SRS-scheduled vocabulary/grammar from past sessions. Conversational drills, not flashcard-style.

**LESSON_CORE** — One primary objective per session:
- *Pronunciation drill* — contextual to English→Italian difficulties (double consonants, open/closed vowels, rolling R's)
- *Vocabulary introduction* — new words anchored to learner's real life ("you mentioned cooking last week — let's learn kitchen vocabulary")
- *Grammar pattern* — introduced through conversation, tested generatively
- *Listening comprehension* — AI tells a story or describes a scenario in Italian, learner demonstrates understanding by answering questions, summarizing, reacting
- *Cultural/pragmatic* — register awareness (tu vs Lei), politeness conventions, situational appropriateness taught through realistic scenarios

**FREE_PRACTICE** — Open conversation steering toward today's objectives. Word games, storytelling, comprehension challenges.

**WRAP_UP** — Brief verbal summary of what was practiced and what to work on.

### Correction Strategy

Two modes:

**Recasts (default):** AI naturally reformulates errors without breaking conversation flow.
> Learner: "Ieri io ho andato al mercato"
> AI: "Ah, sei andato al mercato! Cosa hai comprato?"

**Explicit correction:** Reserved for pronunciation issues and errors that persist across multiple sessions. Delivered in both Italian and English side by side.

### Vocabulary Acquisition

- SRS algorithm schedules which words to revisit each call based on spaced repetition intervals
- New words introduced via **contextual anchoring** — tied to learner's actual life, interests, and recent conversations
- The persistent memory is the mnemonic device — words connected to real experiences are naturally memorable

### Fluent Forever Ordering

1. Pronunciation foundations (first several calls)
2. Vocabulary-heavy sessions once pronunciation is solid
3. Grammar introduced once enough vocabulary exists to form meaningful sentences
4. Listening comprehension and cultural/pragmatic woven in throughout
5. All dimensions continue to interleave as learner progresses

### Generative Mastery Gates

- Learner doesn't advance until they can produce target knowledge unprompted
- AI tracks recognition vs. generation — a word isn't "learned" until the learner uses it correctly in their own sentence
- Applies to vocabulary, grammar patterns, and pronunciation

### Adaptive Difficulty

- Early calls: more English scaffolding, gentle pace
- As habit forms: less English, higher expectations, more complex scenarios
- **Warmth stays constant. Expectations increase.** ("You're doing great — I think you're ready for something harder")
- If error rate spikes in a session, AI eases back

### Session Scoring (Internal)

Stored per session for future dashboard:
- Pronunciation accuracy
- Vocabulary recall (SRS hit rate)
- Grammar correctness
- Fluency (hesitation, filler words, response time)
- Generative output ratio (how much learner produced vs. how much AI carried)
- Listening comprehension accuracy

## 5. Tutor Personas

### Pre-Built Personas (3-5 for MVP)

Each persona has a name, backstory, personality, teaching style, and consistent voice.

| Persona | Personality | Teaching Style | Best For |
|---------|-----------|----------------|----------|
| **Marco** | Cheerful Roman, 30s, loves football and cooking, uses humor | **Relaxed.** Heavy on recasts, rarely stops you, lets conversation flow. | Building confidence and fluency |
| **Sofia** | Patient Florentine, loves literature and art | **Balanced.** Recasts most errors, pauses for explicit correction when it matters. | All-rounder |
| **Luca** | Energetic Milanese, business-oriented | **Strict.** Corrects more frequently, pushes harder, expects more output. | Intermediate+ who want challenge |
| **Giulia** | Warm Neapolitan, nonna energy | **Nurturing.** Very patient, lots of encouragement, focuses on comfort. | Beginners, anxiety-prone learners |
| **Alessio** | Direct Turinese, no-nonsense | **Demanding.** Expects precision, drills pronunciation hard, minimal English. | Serious learners pushing advanced |

### Teaching Style Affects

- Correction frequency and mode (recast vs explicit ratio)
- How much English scaffolding they use
- Pace of difficulty progression
- How much they push vs. let learner lead
- Tone of feedback ("great attempt!" vs. "again, but watch the vowel")

### Persona Rules

- Users pick a persona on their first call — AI describes each option briefly by name and personality ("Marco is a fun, relaxed Roman who loves football — or Sofia is more patient and literary"), then asks who sounds good
- Users can switch personas between calls
- Persistent memory (profile, progress, curriculum) carries across persona switches — only personality changes
- Users cannot create custom personas

## 6. Persistent Memory

### What the AI Accumulates

**Language data:**
- Proficiency profile across dimensions (pronunciation, vocabulary, grammar, listening, fluency, cultural awareness)
- Specific strengths and gaps ("solid food vocabulary, struggles with subjunctive")
- Error patterns and frequency across sessions
- SRS vocabulary state (each word's interval, next review date, success rate)
- Curriculum position and plan
- CEFR level estimate and trajectory

**Personal context:**
- Name, occupation, interests, relationships
- Why they're learning Italian
- Goals and timeline
- Life events and context mentioned in conversation ("going to Rome next month")
- Topics they enjoy talking about
- Conversational style preferences

**Session history:**
- What was covered each call
- Scores per dimension
- What worked and what didn't
- Duration and engagement patterns

## 7. Architecture

### Two Services

**Voice Server (Python + Pipecat + LangGraph)**
- **Pipecat** handles: Twilio Media Streams (WebSocket), Deepgram STT, ElevenLabs TTS, turn-taking, interruptions, audio streaming
- **LangGraph** handles: lesson state machine (GREETING → REVIEW → LESSON_CORE → FREE_PRACTICE → WRAP_UP), correction decisions, SRS scheduling, curriculum planning
- LangGraph runs **in-process** with Pipecat — zero added latency (function call, not HTTP)
- Separation by interface: LangGraph receives `(transcript, learner_state, session_state)` → returns `(response_text, next_state, corrections, new_vocab, score_updates)`
- LangGraph is independently testable — import the graph, feed text + mock state, no voice infrastructure needed
- LLM: Gemini 2.5 Flash for conversational turns, Claude for complex pedagogical reasoning
- Calls the App Server API to read/write persistent learner state

**App Server (Node.js + Express + Postgres + Drizzle ORM)**
- Learner profiles and persistent memory
- Session history and scores
- SRS engine — tracks vocabulary cards, schedules reviews using spaced repetition algorithm
- Curriculum engine — determines next lesson objectives based on progress, weaknesses, and Fluent Forever ordering
- Persona definitions and configuration
- REST API consumed by the Voice Server

### Data Flow Per Call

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
              ElevenLabs TTS (text → speech, persona voice)
                    ↓
              Pipecat → Twilio → Phone
                    ↓
              App Server API (persist updates)
```

### Infrastructure

| Component | Service |
|-----------|---------|
| Voice Server | Fly.io (low-latency, persistent WebSocket) |
| App Server | Fly.io or Railway |
| Postgres | Neon |
| Phone | Twilio — 1 phone number, Media Streams |
| STT | Deepgram Nova-3 |
| LLM | Gemini 2.5 Flash + Claude |
| TTS | ElevenLabs |
| Pedagogy Engine | LangGraph (in-process with Voice Server) |

### Tech Stack

- Voice Server: Python, Pipecat, LangGraph — managed with **uv** (`pyproject.toml` in `voice-server/`)
- App Server: Node.js, Express, TypeScript, Drizzle ORM
- Database: PostgreSQL (Neon)
- Build: Vite (for any future frontend)
- Styling: Tailwind (for any future frontend)

### Voice Server Setup (uv)

```bash
cd voice-server
uv sync          # install all dependencies into .venv
uv run python cli.py              # text mode
uv run python cli.py --voice      # voice mode (mic + speakers)
uv run uvicorn main:app --port 8765  # Twilio WebSocket server
```

## 8. Competitive Analysis Summary

### Key Competitors

| App | Phone Call | Languages | Persistent Memory | CEFR | Pricing |
|-----|-----------|-----------|-------------------|------|---------|
| Duolingo Max | No (in-app) | 9 | No | Implicit | ~$14/mo |
| Talkio AI | No (browser) | 134 | No | Yes | ~$9-15/mo |
| EnglishCall AI | **Yes** | English only | No | No | ~$25/mo |
| Speak | No (app) | 6 | No | Partial | ~$8-21/mo |
| **Zedstone** | **Yes** | Italian (MVP) | **Yes** | **Yes** | TBD |

### What We Copy

**From Talkio:** Side-by-side transcript correction concept (adapted as recasts + explicit correction), auto-vocabulary capture (as SRS), roleplay scenarios, subtle correction tone.

**From EnglishCall:** Try-before-you-sign-up positioning, commute framing, zero-pressure brand voice, hands-free design.

### Our Unique Advantage

No competitor builds a persistent model of the learner across sessions. No competitor combines phone access + CEFR-adaptive difficulty + covert lesson structure + generative mastery gates.
