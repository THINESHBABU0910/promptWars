# SteadyOn v3 — Recovery & Prevention Platform

Voice-first, zero-typing recovery support for people navigating substance use disorders, plus a touch dashboard for caregivers. Generative AI is the core engine; **Guardian Mode** speaks first when risk rises.

## What makes it different

Most recovery apps wait for a crisis button. **Guardian Mode** fuses three signals — historical urge timing, nearby risk venues (Maps), and short ambient audio *only when* time+place are already elevated — then speaks a contextual nudge. The risk *decision* is deterministic Python (`fuse()`), not an LLM. AI only classifies ambient setting into a fixed enum and phrases the nudge (then grounding validation).

## The flow, end to end

There are two people and one loop between them.

```
PERSON IN RECOVERY (voice only)          CAREGIVER (touch only)
─────────────────────────────            ──────────────────────
Set up profile
   substance, days sober, support person
        │
        ├─ generates a 6-char pair code ──────────► claims the code
        │                                                │
   urge hits                                             │
        │                                                │
   SOS  ├─ logs the urge (time + intensity)               │
        ├─ 60s breathing timer                            │
        ├─ speaks a grounding script                      │
        └─ intensity ≥ 4 ──────── alert ─────────────────►│ Live alert feed
        │                                                 │ AI risk digest
   urge log builds a pattern                              │ Language coaching
        │                                                 │ Find treatment options
   GUARDIAN reads that pattern                            │
        ├─ time    (your risky hours)                     │
        ├─ place   (Maps: near a bar?)                    │
        ├─ sound   (5s ambient, only if the first two are high)
        └─ speaks BEFORE the urge peaks ── alert ────────►│
```

Everything else supports that loop: **Scripts** gives you words for a specific situation, **Learn** answers questions with citations, **Scan** checks a photo, **Safe places** finds real facilities, **Journey** shows the pattern, **Saved plans** keeps what worked. An in-app **How it works** page explains all of this to a first-time judge.

## Roles

| Role | Interaction | Primary screens |
|------|-------------|-----------------|
| Person in recovery | Voice-first, tap parity, no keyboard | Dashboard, SOS, Scripts, Learn, Scan, Safe places, Guardian, Journey |
| Caregiver | Standard touch | Caregiver dashboard, Alerts, Language coaching, Link |

Use the **Recovery / Caregiver** switcher in the top bar to demo both sides on one device. Real pairing uses a 6-character code under **Link**.

## Quick start (local)

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements-dev.txt
copy .env.example .env          # add GEMINI_API_KEY (and optional fallbacks)
uvicorn app.main:app --reload --port 8000
```

Open http://127.0.0.1:8000 → **Load demo profile** → flip **View as** between Recovery and Caregiver.

## Google services used

- **Gemini** — structured SOS / scripts / learn / scan / intent / Guardian perception
- **Cloud Text-to-Speech** — primary voice output (Gemini TTS → browser `speechSynthesis` fallback)
- **Google Maps Platform** — Places API (New) Nearby + Text Search + Autocomplete, Geocoding, Maps Static
- **Cloud Run** — recommended host (`Dockerfile` included)

Optional failover (non-Google): **Ollama Cloud** (`gemma4:31b`, `gpt-oss:20b`, `qwen3:8b`) and **Sify AI Gateway** (`gpt-4.1-mini`, `gpt-4o-mini`).

### Maps setup

Enable **Places API (New)**, **Geocoding API**, and **Maps Static API**, then set `GOOGLE_MAPS_API_KEY`. The key is only ever used server-side, so `default-src 'self'` stays intact and the key never ships to a browser. Verify with:

```bash
python scripts/smoke_maps.py
```

Six categories are searched. Hospitals, pharmacies and doctors use official Places types; **de-addiction/rehab, counselling and support groups** have no Places type, so they use Text Search. Bars and liquor stores are searched too, but only as an internal Guardian risk signal — never surfaced as a user category.

## AI failover chain

`Gemini key 1 → Gemini key 2 → Sify → Sify alt model → Ollama → Ollama alt models → offline fallback bank`

Each configured model is a separate link, so one throttled model never takes a whole provider offline. A `429` opens that link's circuit 5× longer than an ordinary error, so a rate-limited key drops out of rotation instead of being retried into the ground.

Every provider's output passes `grounding.py` (no invented helplines, dosages, or diagnoses; citations must exist in the RAG set).

## Staying inside free-tier quota

Rate limits are tiered per IP per minute, and static assets are never counted — a page load pulls ~25 ES modules, which previously consumed the entire budget and produced 429 storms:

| Tier | Default | Covers |
|------|---------|--------|
| static | unlimited | `/js/*`, `/css/*`, `/assets/*`, `/`, `/health`, `/api/config` |
| ai | 40 | `/api/sos`, `/api/intent`, `/api/learn`, `/api/scan`, `/api/voice`, … |
| read | 600 | `/api/link`, `/api/profile`, `/api/places`, `/api/guardian/check` |

Caching runs at three levels: an in-process TTL cache, a durable SQLite cache with TTL and startup purge, and a client-side GET cache that also collapses duplicate in-flight requests. Places results are cached on coordinates rounded to ~110 m so GPS jitter still hits cache, and spoken place categories resolve through local regex rules rather than a model call. 429 responses carry `Retry-After` and a calm, non-technical message.

## Architecture

```
public/          PWA (ES modules, voice HUD, role-filtered nav)
app/routers/     Thin HTTP layer
app/services/    Business logic + providers/ chain + Guardian
app/repos.py     SQLite data access (links, alerts, guardian_events)
```

## Demo path (judges)

1. Load demo profile (linked caregiver + urges + sample alerts).
2. Recovery view: tap the voice orb or say **help me** → SOS hands-free.
3. Flip to **Caregiver** → see alert feed + AI digest (private notes never shown).
4. Say **find the nearest de-addiction centre** → Safe places, live geolocation, real Google results.
5. Caregiver → **Find treatment options**: autocomplete any facility, or browse a category in any area.
6. Turn on **Guardian Mode** → privacy contract visible; phone can speak first.

## Deploy — Cloud Run

```bash
gcloud run deploy steadyon --source . \
  --region asia-south1 \
  --allow-unauthenticated \
  --min-instances=1 --max-instances=1 \
  --set-env-vars "GEMINI_API_KEY=...,GEMINI_API_KEY_2=...,GOOGLE_MAPS_API_KEY=..."
```

Pinning to one instance keeps SQLite correct for a demo.

Vercel remains supported via `pyproject.toml` `[tool.vercel]` entrypoint.

## Configuration

Nothing operational is hardcoded. Coordinates, search radii, cache TTLs, rate-limit tiers, upload caps, Guardian weights and thresholds all live in `app/config.py` and are overridable through `.env` — see `.env.example`. The browser fetches its own settings from `/api/config`, so the frontend has no baked-in coordinates or intervals either. Guardian's weights are asserted to sum to 1.0 by a test.

## Failure behaviour

| If this fails | What the user sees |
|---|---|
| One model key rate-limited | Next model in the chain answers; its circuit stays open 5× longer |
| Every model down | Curated offline bank answers; badge reads "offline" |
| Embeddings throttled | Learn falls back to lexical retrieval; answers still cited |
| Cloud TTS unavailable | Gemini TTS, then browser `speechSynthesis` |
| Maps unavailable | Verified helplines instead of places |
| Microphone denied | Every voice action has a large button; welcome dialog says so |
| Request rate-limited | `Retry-After` honoured, one automatic retry, calm message |

Repeating any action is free: structured responses, embeddings, and Places results are all cached.

## Tests

```bash
pytest -q                      # 131 tests
ruff check app tests
python scripts/smoke_maps.py   # live Maps APIs
python scripts/smoke_local.py  # full app: 150+ requests, asserts zero 429s
```

`smoke_local.py` replays the traffic pattern that caused the original 429 storm — three cold page loads plus heavy navigation — and fails if any request is throttled.

## Security & accessibility

- Strict CSP (`default-src 'self'`), tiered rate limits, PII redaction, prompt-injection delimiters
- Maps key is server-side only; a test asserts it never appears in a client response
- `Permissions-Policy` allows camera, mic, and geolocation for `(self)` only
- WCAG-oriented: skip link, live regions, large tap targets, themes, reduced motion
- Place search implements the full WAI-ARIA 1.2 combobox pattern (arrow keys, Escape, `aria-activedescendant`) and is fillable by voice, so it never breaks zero-typing
- Guardian: opt-in, no audio persistence, coarse location only in stored events

Educational support only — not emergency care. India helplines: 112 · Tele-MANAS 14416 · KIRAN 1800-599-0019.
