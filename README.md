<div align="center">

# ✈️ AI Travel Company

### An autonomous multi-agent system that plans, prices, and revises real trips — like a travel agency staffed entirely by AI.

*12 specialized AI agents collaborate on a LangGraph workflow — researching flights, hotels, visas, weather, deals and itineraries in parallel, then reviewing their own work and pausing for **you** to approve or request changes.*

<br/>

[![Live Demo](https://img.shields.io/badge/▶_Live_Demo-Vercel-000000?logo=vercel&logoColor=white)](https://ai-travel-company-flame.vercel.app)

[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.6-1C3C3C?logo=langchain&logoColor=white)](https://langchain-ai.github.io/langgraph/)
[![Groq](https://img.shields.io/badge/Groq-GPT--OSS_120B-F55036?logo=meta&logoColor=white)](https://groq.com/)
[![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Tests](https://img.shields.io/badge/tests-234_passing-4c1?logo=pytest&logoColor=white)](#-testing--ci)
[![CI](https://img.shields.io/badge/CI-GitHub_Actions-2088FF?logo=githubactions&logoColor=white)](.github/workflows/ci.yml)
[![Neon](https://img.shields.io/badge/Postgres-Neon-00E599?logo=postgresql&logoColor=white)](https://neon.com/)
[![License](https://img.shields.io/badge/License-MIT-blue)](LICENSE)

</div>

---

> **🎬 Live demo:** **[ai-travel-company-flame.vercel.app](https://ai-travel-company-flame.vercel.app)**
>
> Sign in with Google, try a request like *"Trip to Goa for 5 days under 40k"* and watch the agents work. Everyone gets 3 trips a day.

<!-- To add an animated walkthrough: record a short GIF (e.g. with ScreenToGif
     or LICEcap), save it as docs/demo.gif, and restore this block:

> ![demo](docs/demo.gif)
-->
---

## 🌟 Why this project stands out

Most "AI travel planner" demos are a single prompt in a loop. This is a **stateful, multi-agent company** with the engineering to match:

- 🧠 **True multi-agent orchestration** on **LangGraph** — a supervisor/critic hierarchy over 10 worker agents.
- ⚡ **Parallel execution** — the 7 research agents fan out and run concurrently, then join (≈3–5× faster than a serial chain).
- 🙋 **Real human-in-the-loop** — the graph genuinely **pauses** at a review step (`interrupt`), then **resumes** on your decision, all on a **durable Postgres checkpointer** (survives restarts).
- 🔄 **Graph-native revision loop** — reject a plan and the graph re-plans just the affected parts, re-reviews, and pauses again.
- 🛫 **Honest data** — flights & hotels are extracted from live web search and labelled **“Estimated”**, so they never masquerade as bookable fares.
- 🛡️ **Guardrails** — every LLM/tool output is **Pydantic-validated**, with automatic **JSON-retry** and a **model fallback** on rate limits.
- 📊 **Observability** — per-run **token & cost tracking**; optional LangSmith tracing.

Built, hardened, and covered by **234 automated tests** with CI, and runs entirely on free tiers (Vercel, Neon, Groq).

---

## ✨ Features

| | |
|---|---|
| 🧭 **Natural-language planning** | "Trip to Paris for 6 days under 3 lakhs" → a complete, costed itinerary |
| ✈️🏨 **Flight & hotel options** | Extracted from live web search, prices converted at the day’s exchange rates, and guessed ones marked |
| 🔗 **Booking links** | Each flight and hotel opens on Google Flights or Booking.com with your dates and travellers filled in |
| 🧾 **Booking tracker** | Mark what you booked and what you paid, and the trip cost updates; only you can see it |
| ✏️ **Edit it yourself** | Change any day or pick another flight or hotel after approving; no AI, so no limits |
| 👥 **Group trips** | Invite people by link to vote on flights and hotels and split costs, with who owes whom worked out |
| 🚦 **Built to be shared** | Plans wait in line when it is busy, a second free AI provider steps in, and an admin page shows problems, quota and storage |
| 📱 **On the trip** | Install it like an app, open plans without internet, get reminders as notifications and keep trip photos |
| 🧳 **Packing list, calendar & directions** | A checklist started from the plan, an .ics file with each day, and each day's route on Google Maps |
| 🍽️ **Follows your preferences** | Food preferences reach every meal, and the reviewer checks each day against what you asked for |
| 🌦️ **Weather for your dates** | A forecast when the trip is close enough, or what those dates were like in the last five years |
| 🗺️ **Interactive map** | Each day's places on an OpenStreetMap map, looked up with Nominatim and cached |
| 📄 **PDF export** | The whole plan as a download, laid out like the plan page (ReportLab) |
| 🏷️ **Offers with sources** | Only offers traced to a real web page; made-up codes and ended offers are dropped |
| 🔴 **Live agent streaming** | Watch each agent finish in real time instead of a spinner |
| 💾 **Saved & shareable trips** | Saved to your account, with a read-only link to share |
| 🔐 **Google sign-in & fair limits** | Plans are private to you; daily limits share the free AI quota fairly |
| 🧠 **Semantic memory** | TF-IDF retrieval learns from *relevant* past trips, not just exact matches |
| ⚡ **Result caching** | Repeated searches skip the network/LLM round-trip |
| 🛡️ **Data honesty** | Verified/Estimated badges + `success` that means real success |

---

## 🏗️ Architecture

A `StateGraph` where agents share a typed `CompanyState`. Research agents fan out from the planner and join at the supervisor; the run **interrupts** for human review and loops on rejection.

```mermaid
flowchart TD
    U([📝 User Query]) --> M[🧠 Memory Agent]
    M --> P[📋 Planner Agent]

    P --> B[💰 Budget]
    P --> F[✈️ Flight]
    P --> H[🏨 Hotel]
    P --> V[🛂 Visa]
    P --> W[🌤️ Weather]
    P --> D[🏷️ Deals]
    P --> I[🗺️ Itinerary]

    B & F & H & V & W & D & I --> S[🧑‍💼 Supervisor]
    S --> C[🔍 Critic]
    C --> HR{🙋 Human Review}

    HR -->|✅ Approve| DONE([🎉 Final Plan])
    HR -->|❌ Reject| R[🔄 Revision Agent]
    R --> S

    style U fill:#1f4e79,color:#fff
    style DONE fill:#2e7d32,color:#fff
    style HR fill:#b8860b,color:#fff
```

**Design highlights**
- **Merge reducers** on shared state keys make the parallel fan-out collision-free.
- **`interrupt_before` + `PostgresSaver`** give durable, resumable human-in-the-loop.
- **Tool fallback chain:** Tavily+LLM → LLM → placeholder, each validated; only genuine successes are cached.

---

## 🛠️ Tech Stack

**Orchestration:** LangGraph · LangChain
**LLM:** Groq — GPT-OSS 120B for reasoning, GPT-OSS 20B for extraction (each falls back to the other)
**Data APIs:** Tavily (search) · Open-Meteo (forecasts and past weather) · OpenWeather · [ExchangeRate-API](https://www.exchangerate-api.com) · Nominatim/Geopy
**Website:** Next.js · React · Leaflet
**Backend:** FastAPI with server-sent events
**Persistence:** Postgres / Neon (checkpoints, cache, trips, memory), with SQLite files as the local default
**Validation & Docs:** Pydantic · ReportLab (PDF)
**Quality:** Pytest · Vitest · GitHub Actions
**Hosting:** Vercel (website, backend and a daily clean-up job) · Neon Postgres

---

## 🚀 Getting Started

### 1. Clone & install
```bash
git clone https://github.com/Pranjaltyagi76/Agentic-Travel-Company.git
cd Agentic-Travel-Company
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements-dev.txt
```

### 2. Configure keys
```bash
cp .env.example .env
```
Fill in `.env` (free tiers available for all):

| Key | Purpose | Required |
|---|---|---|
| `GROQ_API_KEY` | LLM (Groq) | ✅ |
| `TAVILY_API_KEY` | Web search | ✅ |
| `OPENWEATHER_API_KEY` | Weather | ✅ |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Google sign-in on the website | For the website |
| `DATABASE_URL` | Neon Postgres connection string | For deployment |
| `PUBLIC_URL` | The website's address (default `http://localhost:3000`; on Vercel, the production address) | Optional |
| `CRON_SECRET` | Protects the daily jobs and the one that makes plans | For deployment |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Second AI provider, for when Groq is busy or used up | Optional |
| `ADMIN_EMAILS` | Google addresses that may open `/admin`, separated by commas | Optional |
| `PLANS_AT_ONCE` | How many plans are made at the same time (default 2) | Optional |

Open-Meteo and ExchangeRate-API need no key. Open-Meteo's free service is for
non-commercial sites only, and both ask for the credits in the website's footer.

### 3. Run

Start the backend and the website in two terminals (the website needs Node
20.9 or newer), then open `http://localhost:3000`:

```bash
uvicorn backend.main:app --no-access-log
```

```bash
cd web
npm install
npm run dev
```

Sign in with Google, describe a trip, watch the agents work on it, then
approve the plan or ask for changes. An approved plan can be saved to your
trips, shared as a read-only link, or downloaded as a PDF.

### 🔁 Second AI provider

When Groq fails or its daily quota is used up, the same open models on
[Cloudflare Workers AI](https://developers.cloudflare.com/workers-ai/) take
over. Its free plan gives 10,000 neurons a day, roughly 20 trips, and refuses
requests after that instead of charging. Cloudflare says it neither keeps nor
trains on what it is sent. To add it, in the
[Cloudflare dashboard](https://dash.cloudflare.com/) open *Workers AI*, choose
*Use REST API*, create a Workers AI token, and put the account id and the token
in `.env` as `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`.

### 🎨 Work on the website without keys

To change how the site looks, you don't need the backend, any keys or a
sign-in. This replays a made-up trip in its place and spends no AI quota:

```bash
cd web
npm run replay
```

Run `npm run dev` in a second terminal, then open `http://localhost:8000` for a
list of every state a plan can be in.

### 🗄️ Database (needed for deployment)

Paused runs, the tool cache, saved trips and trip memory go to Postgres when
`DATABASE_URL` is set. Create a free project at [neon.com](https://neon.com),
copy its **pooled** connection string and add it to `.env`:

```bash
DATABASE_URL=postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require
```

Tables are created on first start. Without it, the app uses local SQLite files.

### 🔐 Google sign-in

**Google sign-in.** In the [Google Cloud console](https://console.cloud.google.com/auth/clients),
create an OAuth client of type *Web application* with the authorised redirect
URI `PUBLIC_URL/api/auth/callback` (locally,
`http://localhost:3000/api/auth/callback`), and put its id and secret in
`.env` as `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`. Without them the site
works for shared links only and says sign-in isn't available. To let
anyone sign in, add a privacy policy link (the site has one at `/privacy`) on
the consent screen's Branding page and publish the app.

The site sends `/api` requests to `http://127.0.0.1:8000`. Set `BACKEND_URL`
to use a backend elsewhere.

### 🔌 HTTP API

The FastAPI backend behind the website. Interactive docs are at
`http://localhost:8000/api/docs`.

```bash
uvicorn backend.main:app --no-access-log
```

| Request | Purpose |
|---|---|
| `POST /api/runs` | Submit a trip request: `{"query": "4 days in Goa under 40000"}` |
| `GET /api/runs/{id}/stream` | Run the agents and stream their progress (server-sent events) |
| `GET /api/runs/{id}` | The plan so far, its status and AI usage |
| `POST /api/runs/{id}/decision` | `{"decision": "approve"}`, or `"revise"` with `"comments"` |
| `POST /api/runs/{id}/retry` | Let a failed run continue |
| `GET /api/runs/{id}/pdf` | Download the plan |
| `GET /api/runs/{id}/map` | Places to show on a map; ask again while `complete` is `false` |
| `/api/trips` | Save, list, share and delete trips; `/pdf` and `/map` work for them too |
| `GET /api/auth/login`, `/api/auth/callback` | Sign in with Google; sets an `ait_session` cookie |
| `POST /api/auth/logout` | Sign out |
| `GET /api/admin` | How the site is doing, for `ADMIN_EMAILS`; `PUT /api/admin/planning` with `{"stopped": true}` pauses planning |
| `GET /api/me` | Who is signed in and what they can still do today; `DELETE` deletes the account |

Everything under `/api/runs` and listing or deleting trips needs a signed-in
session. A plan is only shown to the person who asked for it; another
person gets a 404. Saved trips are readable by anyone with the link.

The stream sends an `agent` event when each agent starts and completes, with
the time, its results and where its data came from, then one `end` event. Close the `EventSource` on `end`. If the
connection or the server drops before that, reconnecting replays the missed
events and continues from the last finished agent.

**Waiting in line.** `PLANS_AT_ONCE` plans are made at a time, oldest first,
as they share the AI providers' limits per minute. While a plan waits, its
stream sends `queue` events with how many are `ahead`. Nobody has to keep a
plan open: on Vercel, asking for one also calls `/api/jobs/work`, which works
until the line is empty.

**Daily limits.** Each person can start `TRIPS_PER_DAY` new trips (default 3)
and ask for `CHANGES_PER_DAY` changes (default 10) a day. Everyone together
can spend about `DAILY_AI_CALLS` AI calls (default 170, under Groq's free 100
requests a day per model, or 270 with Cloudflare); when that runs low, new trips pause for everyone.
Over a limit, the API answers 429 with `limit` (`trips`, `changes`,
`everyone`, or `stopped` by an admin) and `resets_at`. Days start at midnight UTC, 5:30 am in India.

### ▲ Deploy to Vercel

The website and the backend deploy together as one Vercel project, using
[Vercel Services](https://vercel.com/docs/services) (`vercel.json`): `/api`
goes to the FastAPI backend, everything else to the Next.js site. Functions
run in `iad1`, next to a Neon database in AWS us-east-1. All of it fits the
free Hobby plan.

1. Create a Neon database and put its **pooled** connection string in `.env`
   as `DATABASE_URL`.
2. Install the [Vercel CLI](https://vercel.com/docs/cli), then link the project
   and set its framework to *Services*:
   ```bash
   npx vercel login
   npx vercel link
   npx vercel project update <project-name> --framework services
   ```
3. Copy the settings from `.env` to Vercel. The script also makes a
   `CRON_SECRET` if you don't have one, and never prints the values:
   ```bash
   python scripts/push_env_to_vercel.py
   ```
4. Add `https://<your-domain>/api/auth/callback` as a redirect URI on your
   Google OAuth client.
5. Deploy:
   ```bash
   npx vercel deploy --prod
   ```
   Or run `npx vercel git connect` once, so every push to `main` deploys.

Once a day, at 3 am India time, Vercel calls `/api/cron/cleanup`, which
deletes plans older than 30 days, expired sign-ins and old usage counts. It
needs `CRON_SECRET` and refuses other callers.

Between 6:30 and 7:30 am India time it calls `/api/cron/reminders`, which sends
that day's trip reminders. The key that signs them is made on first use and kept
in the database, so there is nothing to set up.

Photos are kept in the database too, within limits set in
`memory/photo_store.py`: Neon's free plan pauses the database, and so the whole
site, once 5 GB has been read in a month.

**Monitoring.** `/admin` shows problems from the last 7 days, today's AI calls by
provider, the line, and how full the database is. It holds counts and fixed
wording only, never names or trips. A GitHub Action
(`.github/workflows/uptime.yml`) opens the live site every two hours, and
GitHub emails you if that fails.

On Vercel the backend writes only to `/tmp`, so it needs `DATABASE_URL` and
won't start without it. Locally, without a database, everything lives in
SQLite files under `DATA_DIR` (the project folder by default).

---

## 🧪 Testing & CI

```bash
pytest
```

**202 backend tests**, with no external network or API keys, covering state reducers, the parallel graph wiring, HITL interrupt/resume, the revision loop, output guardrails, LLM calls per trip, caching, semantic memory, saved trips, the HTTP API, Google sign-in (with Google faked), private plans, daily limits, deleting an account, resuming cut-off runs, map lookups, offer checks and PDF export. Every push runs them via **GitHub Actions**.

The website has 32 tests of its own (`npm test` in `web/`) covering live progress, reconnecting, review, saving, sharing, the map, signing in, limits, the account page and error states.

Storage tests run on SQLite by default. To run them on Postgres too, as CI does, set `TEST_DATABASE_URL`; each test uses its own temporary schema. On Neon, use the direct connection string for this, not the pooled one.

---

## 📁 Project Structure

```
ai-travel-company/
├── agents/          # 12 agents: planner, research (flight/hotel/…), supervisor, critic, revision
├── tools/           # Tool wrappers, validation, cache, tool manager
├── graph/           # LangGraph workflow + runner (streaming, interrupt/resume)
├── state/           # Typed CompanyState + merge reducers
├── memory/          # Checkpoints, semantic memory, saved-trip store
├── backend/         # FastAPI: live progress stream, resumable runs, accounts, limits, PDF export
├── config/          # LLM (+ fallback), database, settings, paths (DATA_DIR), metrics, logging
├── tests/           # 202 pytest tests
├── scripts/         # push_env_to_vercel.py
├── web/             # Next.js website (own tests alongside the code)
├── vercel.json · .github/workflows/ci.yml
```

---

## 🔑 Accounts & access

The website uses Google sign-in (OAuth with PKCE, handled by the
backend). The session is an `HttpOnly`, `SameSite=Lax` cookie; the database
keeps only a hash of it, and signing out ends it at once. Requests that
change anything must come from the site's own origin.

- A plan belongs to the person who asked for it. Others get a 404, so they
  can't tell whether it exists.
- Saved trips are the way to share: anyone with a trip's link can read it,
  but only its owner can delete it.
- Trip memory is per person: the agents learn only from your own past trips.
- Deleting your account removes your plans, their saved progress, your saved
  trips and your trip memory.

---

## 🗺️ Roadmap

- [ ] Live flight & hotel inventory + FX conversion
- [ ] Embedding-based vector memory (drop-in behind `retrieve_similar`)
- [x] Real authentication for accounts on the website (Google sign-in)
- [x] Replace the Streamlit app with a Next.js website on Vercel

---

## 👤 Author

**Pranjal Tyagi** — [GitHub](https://github.com/Pranjaltyagi76) · [LinkedIn](https://www.linkedin.com/in/pranjal-tyagi200508/)

<div align="center">

If this project impressed you, consider giving it a ⭐

</div>

## 📄 License

[MIT](LICENSE) © Pranjal Tyagi
