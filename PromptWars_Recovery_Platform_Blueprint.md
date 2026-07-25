# Recovery & Prevention Platform — PromptWars Chennai Blueprint
### 3-Hour Build Plan | Google Free-Tier Stack | Gemini-Powered

---

## 1. Core Concept (one line)

**"SafeSpace"** — a voice-first, zero-typing companion that gives someone in a craving/panic moment (or their caregiver) an instant, personalized calming script, connects them to real help nearby, and quietly teaches them along the way — all without asking them to type a single word.

Why this framing wins: the problem statement's key phrase is *"when cognitive load is highest."* Every module should answer: **"Would a person mid-craving or mid-panic actually be able to use this?"** If a feature needs typing or multi-step navigation, cut it or voice-ify it.

---

## 2. Architecture (High Level)

```
┌─────────────────────────────────────────────────────────────┐
│                     STREAMLIT WEB APP (frontend)              │
│  Panic Mode | Emergency Script | Caregiver Mode | Ed. Hub |   │
│  Check-in | Nearby Help                                       │
└───────────────┬─────────────────────────────┬─────────────────┘
                 │                             │
        audio blob / tap events        geolocation / map query
                 │                             │
                 ▼                             ▼
┌───────────────────────────────┐   ┌───────────────────────────┐
│   GOOGLE GEMINI API (core AI)   │   │  GOOGLE MAPS / PLACES API  │
│  - gemini-3.1-flash-lite        │   │  (nearby de-addiction      │
│    (fast, high free RPM)        │   │   centers, NA/AA meetings, │
│  - gemini-3.5-flash             │   │   hospitals, helplines)    │
│    (emergency script quality)   │   └───────────────────────────┘
│  - multimodal: accepts audio    │
│    directly (skip separate STT) │
│  - safety_settings ON           │
└───────────────┬─────────────────┘
                 │ text response
                 ▼
┌───────────────────────────────┐   ┌───────────────────────────┐
│   gTTS (free, no key) →         │   │   GOOGLE SHEETS (via        │
│   spoken response back to user  │   │   gspread) as lightweight   │
│   (zero-typing OUT too)         │   │   DB: check-ins, safety     │
└───────────────────────────────┘   │   plans, session logs       │
                                     └───────────────────────────┘
                 │
                 ▼
        Deployed free on Streamlit Community Cloud
```

**Why audio → Gemini directly (no separate Speech-to-Text step):** Gemini 3.x models accept audio input natively. This cuts one whole API hop, reduces latency (matters when someone is mid-crisis), reduces cost, and is a genuine technical differentiator you can call out to judges under "Efficiency."

---

## 3. Full Google Free-Tier Stack

| Layer | Service | Cost | Notes |
|---|---|---|---|
| AI reasoning/generation | Gemini API (AI Studio key) | Free tier | `gemini-3.1-flash-lite` default, `gemini-3.5-flash` for emergency scripts |
| Speech in | Gemini native audio input | Free (part of above) | No separate STT call needed |
| Speech out | `gTTS` (Google Text-to-Speech Python lib) | Free, no API key | Or `st.audio` playback of returned MP3 |
| Maps/locator | Google Maps Embed API + Places API | Free tier (generous embed quota) | Only need embed, not full JS SDK |
| Storage | Google Sheets API (`gspread` + service account) | Free | Fast to wire up, no schema needed |
| Hosting | Streamlit Community Cloud | Free | One-click deploy from GitHub |
| Auth (stretch only) | Firebase Auth | Free tier | Skip unless you finish early |
| Secrets | `.streamlit/secrets.toml` (local) / Streamlit Cloud Secrets Manager | Free | Never hardcode the API key |

---

## 4. Modules — Priority-Tiered for 3 Hours

### 🔴 MUST-HAVE (build first, ~90 min) — these alone satisfy the problem statement
1. **Panic / Zero-Typing Crisis Mode**
   Big single button → user taps and speaks (or stays silent, a pre-set "I'm in crisis" trigger still works) → audio sent to Gemini with a tightly-scoped system prompt → returns a short grounding script + one action step → gTTS reads it aloud automatically. No typing required at any point.
2. **Personalized Emergency Script Generator**
   3–4 large icon buttons (no text entry): *Craving*, *Anxious*, *Relapse just happened*, *Need to talk to someone*. Tap → Gemini generates a short, situation-specific script (for the user to read/hear, or for a caregiver to say to them) → also read aloud via gTTS. This is your "personalized emergency scripts" requirement, literally.
3. **Caregiver Mode toggle**
   One switch changes the system prompt context — same voice/tap interface, but responses are de-escalation guidance for a family member, not the user themselves.

### 🟡 SHOULD-HAVE (next, ~60 min) — strengthens "connected workflow" and educational requirement
4. **Educational Resource Hub**
   A handful of pre-written, reviewed cards (myths vs. facts, warning signs, what recovery looks like) — static content is safer and faster than live-generating medical claims. Add one voice-search box on top: user asks a question aloud, Gemini answers **only from the curated card content** (retrieval-style prompt, not open medical advice) to stay safe and fast.
5. **Nearby Help Locator**
   Google Maps embed with a geolocation button (browser prompts for location, no typing) showing de-addiction centers / NA-AA meetings / hospitals near the user. This is your "contextual safety tool."

### 🟢 NICE-TO-HAVE (only if time remains, last 30 min)
6. **Tap-based Mood/Craving Check-in** — emoji slider, logged to Google Sheets, feeds a simple "your last 5 check-ins" trend view for the caregiver.
7. **Voice-dictated Safety Plan Builder** — speak your triggers/coping steps once, Gemini structures it into a saved plan retrievable later.

**Cut ruthlessly if behind schedule** — a fully working Panic Mode + Emergency Script Generator + Caregiver Mode, well-tested and accessible, beats seven half-built features. Judges explicitly reward resilience to isolated breakage — fewer, solid flows are safer than many fragile ones.

---

## 5. Time-Boxed Build Plan (3:00:00)

| Time | Task |
|---|---|
| 0:00–0:15 | Repo init, `requirements.txt`, Streamlit skeleton, Gemini key in `secrets.toml`, quick "hello Gemini" test call |
| 0:15–0:50 | Build Panic Mode: mic capture (`st.audio_input`) → Gemini (audio in, text out) → gTTS → autoplay |
| 0:50–1:25 | Emergency Script Generator: icon buttons → context-specific prompt template → Gemini (text) → gTTS |
| 1:25–1:50 | Caregiver Mode toggle (shared UI, swapped system prompt) |
| 1:50–2:15 | Educational Hub (static cards) + voice Q&A grounded to card content |
| 2:15–2:40 | Nearby Help Locator (Maps embed + geolocation) |
| 2:40–2:55 | Accessibility pass: font-size toggle, high-contrast theme, large tap targets, alt text, keyboard nav check |
| 2:55–3:10 | Security pass: secrets check, Gemini safety_settings, input length limits, error handling with try/except and graceful fallback text |
| 3:10–3:25 | Testing: manual QA checklist + 2–3 smoke tests for prompt-builder functions |
| 3:25–3:00 (buffer) | Deploy to Streamlit Community Cloud, write 60-second demo script |

*(If you have 4 people, parallelize: one on Panic/Script Gen, one on Maps/Sheets, one on Ed Hub/accessibility, one on testing/deploy from minute 60 onward.)*

---

## 6. Prompt Design (the actual "GenAI core engine" part)

Keep every Gemini call scoped, short, and safety-guarded. Example system prompt skeleton for the Panic Mode:

```
You are a calm, non-judgmental recovery support assistant.
The user is in a high-stress moment (craving, panic, or relapse risk).
Rules:
- Never give medical/dosage advice. Never diagnose.
- Keep response under 80 words, spoken-language style, second person, present tense.
- Always include one concrete grounding action (breathing, calling someone, leaving the room).
- If risk sounds severe (mentions self-harm, overdose, medical emergency), your FIRST line
  must be to tell them to call [local emergency number] or a crisis line, before anything else.
- Tone: warm, brief, zero jargon.
Context: {mode: panic|craving|relapse|caregiver}, {optional transcribed audio}
```

Use Gemini's built-in `safety_settings` (block medium+ on self-harm, dangerous content categories set appropriately — you actually want self-harm content to *trigger your hard-coded crisis-line response*, not be silently blocked, so test this carefully and have a hard-coded fallback script that fires if the API errors or is blocked).

**Important for this domain:** hard-code a fallback response (with a real crisis helpline number, e.g. India's KIRAN helpline 1800-599-0019, or Vandrevala Foundation 1860-2662-345) that always displays and speaks immediately if Gemini fails, is slow, or the situation looks acute. Never let the AI be a single point of failure for a genuine emergency — this is also a strong point to mention to judges under Security/Problem Alignment.

---

## 7. Judging Criteria → Where You Score

| Criterion | How this blueprint covers it |
|---|---|
| **Code Quality** | Modular functions (`build_prompt()`, `call_gemini()`, `speak(text)`, `log_checkin()`), type hints, docstrings, pinned `requirements.txt`, no dead code |
| **Security** | No hardcoded keys (Streamlit secrets), Gemini safety settings configured, input length caps, try/except around every external call, no PII stored beyond session unless user opts in, hard-coded crisis fallback |
| **Efficiency** | Flash-Lite for high-frequency calls, direct audio-to-Gemini (skips a full STT round trip), `st.cache_data` for static educational content, short capped prompts |
| **Testing** | Unit tests for prompt-builder and Sheets-logging functions; documented manual QA checklist covering panic flow, caregiver flow, offline/API-fail fallback |
| **Accessibility** | Zero-typing by design, voice in + voice out, large tap targets, high-contrast theme, font-size control, works one-handed on mobile |
| **Problem Statement Alignment** | Map explicitly in your demo: multi-modal ✅ (voice+tap+visual), GenAI as core engine ✅ (not decoration), zero-typing ✅, personalized emergency scripts ✅, educational resources ✅, contextual safety tools ✅ (maps+caregiver mode), empowers under high cognitive load ✅ (panic mode is the centerpiece) |

**To beat other teams:** most competitors will build a generic chatbot with a text box. Your differentiators are (1) genuinely zero-typing input/output via native audio, (2) the hard-coded crisis fallback showing you thought about the actual stakes of this domain, and (3) explicitly naming the caregiver as a first-class user, not an afterthought — that's directly in the problem statement and easy to miss.

---

## 8. Minimal `requirements.txt`

```
streamlit
google-genai
gTTS
gspread
google-auth
```

---

## 9. Demo Script (60 seconds, prep this in the last few minutes)

1. "Someone's mid-craving, can't think straight, can't type." → tap Panic Mode → speak → hear the response instantly.
2. "Their caregiver doesn't know what to say either." → flip Caregiver Mode → same interface, different guidance.
3. "They need real help, not just words." → Nearby Help Locator shows actual centers.
4. "And if our AI ever fails or the moment is critical, they're never left with nothing" → show the hard-coded crisis fallback.
5. Close with the criteria map (slide 1 line): multi-modal, GenAI-core, zero-typing, personalized, educational, contextual safety — all covered.
