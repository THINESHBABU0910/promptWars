---
name: SteadyOn recovery platform
overview: A voice-first, zero-typing recovery and prevention web app ("SteadyOn") built as a FastAPI + vanilla-JS PWA, with Gemini 3.1 Flash-Lite as the core generative engine, designed so all six judging criteria are demonstrably met inside a 3-hour build window.
todos:
  - id: scaffold
    content: "Scaffold FastAPI app: config with Gemini model constants, SQLite schema and repos, Pydantic schemas, security middleware (CSP, rate limiter, PII redaction), requirements.txt, .env.example, ruff config"
    status: completed
  - id: gemini-core
    content: Build services/gemini.py with async client, retry + failover from gemini-3.1-flash-lite to gemini-2.5-flash-lite, SHA-256 prompt cache, and offline fallbacks.json bank; plus services/safety.py deterministic crisis triage gate with Indian helplines
    status: completed
  - id: frontend-shell
    content: "Build the PWA shell: index.html with semantic landmarks and ARIA live regions, styles.css with high-contrast/large-text/reduced-motion support and 56px tap targets, app.js hash router, Web Speech API mic capture, speechSynthesis output, manifest and service worker"
    status: completed
  - id: m0-m1
    content: Ship M0 voice onboarding (Recovery Profile) and M1 SOS panic button with personalized grounding intervention, box-breathing animation, spoken output, and urge event logging
    status: completed
  - id: m2-m3
    content: Ship M2 Emergency Script Studio (four scenarios, TTS read-aloud, practice mode) and M3 Caregiver Mode (overdose checklist, what-to-say scripts, AI risk digest of urge log)
    status: completed
  - id: m4-m5
    content: Ship M4 Learn Hub RAG over curated knowledge.json with gemini-embedding-001 and citation-constrained answers, and M5 multimodal Safety Scan for pill/label/message photos with prompt-injection defense
    status: completed
  - id: a11y-pass
    content: "Accessibility pass: keyboard-only walkthrough, focus management, screen reader announcement verification, contrast check, and confirm every flow is completable with zero typing"
    status: completed
  - id: tests
    content: "Write ~20 pytest tests with Gemini mocked: crisis triage truth table, 429 fallback path, prompt-injection resistance, rate limiter, SQL injection attempt, RAG citation integrity, API smoke tests on all routes"
    status: completed
  - id: polish
    content: Seed demo data, write README with explicit problem-statement-to-module mapping and criteria evidence, verify full offline fallback mode, rehearse the 3-minute demo path
    status: completed
isProject: false
---

# SteadyOn - Recovery and Prevention Platform

## 1. The winning thesis

Most teams will build one chatbot. The pro-tip says evaluators reward **connected workflows**, so the differentiator is a single **Recovery Profile** created in the first 30 seconds by voice, which then personalizes every other module. One artifact, six surfaces, no dead ends.

The second differentiator is **graceful degradation**. The Gemini free tier is roughly 15 requests/minute, and judging happens under load. Every AI call falls back to a pre-written, clinically-phrased intervention bank if the API 429s or times out. The app never shows an error during a panic flow, which is exactly the resilience the pro-tip hints at.

## 2. Stack (locked)

- Backend: Python 3.12 + FastAPI + Uvicorn, `google-genai` SDK
- Frontend: vanilla HTML/CSS/JS PWA, **no build step** (zero webpack/npm risk in a 3-hour window)
- Storage: SQLite via stdlib `sqlite3` with parameterized queries
- Tests: `pytest` + `httpx.AsyncClient`, Gemini fully mocked
- Run: `uvicorn app.main:app` on localhost, FastAPI serves the static frontend

Why not Streamlit: it cannot do Web Speech API voice capture, gives no control over ARIA/focus order, and its widget callbacks are not unit-testable. That would forfeit three of the six criteria (Accessibility, Testing, Code Quality) in exchange for maybe 20 minutes saved.

## 3. Gemini models (all confirmed free tier, July 2026)

- `gemini-3.1-flash-lite` - primary engine for all text and multimodal (image + audio) calls. Free input and output, most cost-efficient, accepts audio so it doubles as a speech-to-text fallback.
- `gemini-2.5-flash-lite` - declared as automatic failover model if the primary returns 429.
- `gemini-embedding-001` - free, text-only, used to embed the educational corpus once at startup for RAG.
- `gemini-3.1-flash-tts-preview` - free, used only for the flagship SOS voice so we do not burn quota. Browser `speechSynthesis` is the default voice everywhere else (instant, offline, no quota).

All model IDs live in `app/config.py` as constants so a single edit swaps them.

## 4. Architecture

```mermaid
flowchart TB
  subgraph client [Browser PWA - zero typing]
    Voice["Web Speech API mic"]
    Tiles["Large tap tiles"]
    Cam["Camera / photo"]
    Speak["speechSynthesis output"]
  end

  subgraph api [FastAPI]
    MW["Middleware: CSP, rate limit, validation"]
    R1["/sos"]
    R2["/scripts"]
    R3["/caregiver"]
    R4["/learn"]
    R5["/scan"]
    R6["/journey"]
  end

  subgraph core [Service layer]
    Safety["safety.py - crisis triage gate"]
    GC["gemini.py - retry, cache, failover"]
    RAG["rag.py - cosine over corpus"]
    Fall["fallbacks.json - offline bank"]
  end

  DB[("SQLite: profile, urge_log, journal")]
  G["Gemini 3.1 Flash-Lite"]

  Voice --> MW
  Tiles --> MW
  Cam --> MW
  MW --> R1 & R2 & R3 & R4 & R5 & R6
  R1 & R2 & R3 & R4 & R5 --> Safety
  Safety --> GC
  R4 --> RAG --> GC
  GC --> G
  GC -.on 429 or timeout.-> Fall
  R1 & R6 --> DB
  GC --> Speak
```

Every user input passes `safety.py` **before** reaching Gemini. If it detects overdose, suicidality, or acute withdrawal language, the AI call is bypassed entirely and a deterministic crisis card is returned (India: Tele-MANAS **14416**, KIRAN **1800-599-0019**, emergency **112**). Deterministic, not generated, because a hallucinated helpline number would be a fatal safety flaw and judges look for exactly this.

## 5. Modules

**P0 - must ship (these alone satisfy the problem statement)**

- **M0 Voice Onboarding** - three spoken or tapped answers (substance, days sober, who is my person). Writes the Recovery Profile that seeds every prompt. Under 30 seconds.
- **M1 SOS Panic Button** - one full-width button on every screen. Zero typing. Gemini generates a personalized 60-second grounding intervention, spoken aloud, paired with an animated box-breathing timer. Logs an urge event with intensity captured by tapping a 1-5 scale.
- **M2 Emergency Script Studio** - generates and speaks personalized scripts for four high-cognitive-load moments: refusing a drink at a party, calling your sponsor at 2am, telling family you relapsed, briefing an ER doctor. Includes a "practice out loud" mode with a rehearsal prompt.
- **M3 Caregiver Mode** - a mode toggle, not a separate app. Gives an overdose-response checklist, "what to say / what never to say" scripts, and an AI digest of the loved one's recent urge log so the caregiver knows when risk is rising.

**P1 - the differentiators**

- **M4 Learn Hub (RAG)** - grounded Q&A over a curated ~20-entry educational corpus with citations. The prompt hard-constrains answers to retrieved passages and returns "I don't have that in my sources" otherwise. This is our anti-hallucination story.
- **M5 Multimodal Safety Scan** - photograph a pill, a medication label, or a triggering text message. Gemini returns a risk read plus safety guidance. This is the visual "wow" moment in the demo and it is the clearest proof of *multi-modal*.

**P2 - only if time remains**

- **M6 Journey Insights** - sobriety streak, urge-time heatmap, AI weekly reflection.

## 6. How each judging criterion is earned

- **Code Quality** - strict layering (`routers/` thin, `services/` logic, `repos/` SQL), Pydantic schemas on every boundary, all prompts isolated in `app/services/prompts.py`, type hints throughout, `ruff` config committed. No file over ~150 lines.
- **Security** - API key server-side only and never in JS; PII redaction before any outbound Gemini call; per-IP token-bucket rate limiter; strict CSP with zero inline scripts; parameterized SQL only; `httpOnly`/`SameSite=Strict` session cookie; prompt-injection defense on scanned images and pasted text (untrusted content wrapped in delimiters with an explicit ignore-instructions directive); request size caps; no raw user content in logs.
- **Efficiency** - Flash-Lite everywhere, async I/O, SHA-256 prompt-hash response cache in SQLite, corpus embeddings computed once at startup, streamed responses, sub-second perceived latency on SOS because the breathing animation starts before the text arrives.
- **Testing** - ~20 `pytest` tests with Gemini mocked: crisis-triage truth table, fallback-on-429 path, prompt-injection resistance, rate limiter, SQL injection attempt, RAG citation integrity, plus API smoke tests on every route. `pytest -q` runs in seconds and can be shown live to judges.
- **Accessibility** - WCAG 2.2 AA target: semantic landmarks, `aria-live="assertive"` on AI output so screen readers announce interventions, visible focus rings, 56px minimum tap targets, full keyboard-only path, `prefers-reduced-motion` honored on the breathing animation, high-contrast and large-text toggles persisted locally, colorblind-safe palette. Voice-first design *is* the accessibility story: the app is fully operable without typing a single character.
- **Problem Statement Alignment** - README carries an explicit mapping from each phrase of the brief ("zero-typing interventions", "personalized emergency scripts", "educational resources", "contextual safety tools", "caregivers") to the module and file that implements it.

## 7. Repository layout

```
app/
  main.py            # app factory, static mount, middleware wiring
  config.py          # model IDs, limits, env loading
  db.py  repos.py    # sqlite3 schema + parameterized queries
  schemas.py         # Pydantic request/response models
  security.py        # CSP headers, rate limiter, PII redaction
  routers/           # onboarding sos scripts caregiver learn scan journey
  services/
    gemini.py        # single client: retry, failover, cache, fallback
    safety.py        # crisis triage gate
    rag.py           # embed + cosine retrieve
    prompts.py       # every prompt template
  data/
    knowledge.json   # curated corpus with citations
    fallbacks.json   # offline intervention + script bank
web/
  index.html app.js styles.css sw.js manifest.json
tests/
  conftest.py test_safety.py test_security.py test_rag.py test_api.py
requirements.txt  .env.example  README.md  ruff.toml
```

## 8. Three-hour timeline

- **0-20 min** - scaffold, config, DB, security middleware, Gemini client with fallback, first passing test
- **20-50 min** - M0 onboarding + M1 SOS end to end with voice in and voice out
- **50-85 min** - M2 scripts + M3 caregiver mode
- **85-115 min** - M4 RAG hub + M5 safety scan
- **115-140 min** - accessibility pass, offline fallback verification, service worker
- **140-165 min** - full test suite, security hardening review, seed demo data
- **165-180 min** - README with criteria mapping, rehearse the 3-minute demo path

Hard rule: at every checkpoint the app must still run. We build vertically (one working module at a time), never horizontally.

## 9. What I need from you before coding starts

A Gemini API key from Google AI Studio (`aistudio.google.com/apikey`, no credit card required). It goes in a gitignored `.env` as `GEMINI_API_KEY`. The app is coded to boot and run in full fallback mode without it, so I can start immediately and you can paste it in whenever it is ready.