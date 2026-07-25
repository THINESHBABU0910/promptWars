# SteadyOn — Recovery & Prevention Platform

Voice-first, GenAI-powered recovery and prevention web app for people navigating substance use disorders and their caregivers. Built for the **PromptWars Chennai** challenge on a **3-hour hackathon** stack: **FastAPI + vanilla HTML/CSS/JS PWA**, **SQLite**, and **Gemini Flash-Lite** (free tier).

> Educational support only. Not emergency or medical care.  
> India helplines: **112** (Emergency) · **Tele-MANAS 14416** · **KIRAN 1800-599-0019**

---

## Quick start

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
# source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # then paste GEMINI_API_KEY from https://aistudio.google.com/apikey
uvicorn app.main:app --reload --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

The app **boots and demos fully without an API key** using the offline intervention bank. Add `GEMINI_API_KEY` for live Gemini personalization.

```bash
pytest -q
```

---

## Problem statement → module map

| Brief requirement | Module | Where |
| --- | --- | --- |
| Multi-modal GenAI core | Gemini text + image scan | `app/services/gemini.py`, `app/routers/scan.py` |
| Zero-typing interventions | Voice onboarding, mic commands, SOS tap, speech output | `web/app.js`, `#sos` |
| Personalized emergency scripts | Script Studio (4 scenarios + practice) | `app/routers/scripts.py`, `#scripts` |
| Educational resources | Learn Hub RAG with citations | `app/services/rag.py`, `app/data/knowledge.json` |
| Contextual safety tools | Safety Scan + crisis gate + helplines | `app/routers/scan.py`, `app/services/safety.py` |
| Caregivers empowered | Caregiver mode digest + checklist + language | `app/routers/caregiver.py`, `#caregiver` |
| Connected workflows | One Recovery Profile seeds every prompt | `app/routers/onboarding.py` |

---

## Architecture

```
Browser PWA (Web Speech + large tiles + camera)
        │
        ▼
FastAPI ── CSP / rate limit / PII redaction
        │
        ├─ safety.py (deterministic crisis triage → Indian helplines)
        ├─ gemini.py (Flash-Lite → failover → SQLite cache → fallbacks.json)
        ├─ rag.py (knowledge.json + embeddings / lexical retrieve)
        └─ SQLite (profile, urge_log, response_cache)
```

**Models (free tier):**

| Role | Model ID |
| --- | --- |
| Primary text + multimodal | `gemini-3.1-flash-lite` |
| Failover | `gemini-2.5-flash-lite` |
| Embeddings (RAG) | `gemini-embedding-001` |
| Optional SOS TTS | browser `speechSynthesis` (default; no quota) |

---

## Modules

1. **M0 Onboarding** — substance, days sober, support person (tap or voice)
2. **M1 SOS** — global panic button, box breathing, personalized 60s intervention, urge log
3. **M2 Scripts** — refuse party / call sponsor / tell family / brief ER + practice aloud
4. **M3 Caregiver** — overdose checklist, say / never-say, AI risk digest
5. **M4 Learn** — grounded Q&A with citations; refuses to invent outside sources
6. **M5 Scan** — photo of pill / label / message → risk guidance
7. **M6 Journey** — streak + urge summary + weekly reflection

---

## Judging criteria evidence

| Criterion | How SteadyOn earns it |
| --- | --- |
| **Code Quality** | Layered `routers/` / `services/` / `repos.py`; Pydantic schemas; prompts isolated; `ruff.toml` |
| **Security** | API key server-side only; CSP (no inline scripts); PII redaction; rate limit; parameterized SQL; untrusted-content delimiters on scan/learn notes |
| **Efficiency** | Flash-Lite only; async I/O; SHA-256 response cache; breathing UI starts before model returns; offline fallbacks |
| **Testing** | `pytest` suite with Gemini mocked — crisis gate, 429/empty fallback, headers, rate limit, SQL injection attempt, RAG citations, route smoke tests |
| **Accessibility** | Landmarks, skip link, `aria-live` interventions, 56px targets, keyboard nav, high-contrast / large-text / reduced-motion, voice-first zero-typing path |
| **Alignment** | Table above maps every phrase of the brief to a shipped module |

---

## 3-minute demo path

1. Open app → **Load demo profile** (or Onboard with 3 taps).
2. Hit **SOS** → breathing starts instantly → hear personalized intervention.
3. **Scripts** → “Refuse at a party” → **Practice out loud**.
4. Toggle **Caregiver mode** → load digest + checklist.
5. **Learn** → tap “opioid overdose signs” → show citations.
6. **Scan** → upload any pill/label photo → risk guidance.
7. Run `pytest -q` for judges (optional live proof).

---

## Project layout

```
app/                 FastAPI backend
  routers/           Thin HTTP adapters
  services/          Gemini, safety, RAG, prompts
  data/              knowledge.json, fallbacks.json
web/                 PWA shell (no build step)
tests/               pytest suite
```

---

## License

MIT — see [LICENSE](LICENSE).
