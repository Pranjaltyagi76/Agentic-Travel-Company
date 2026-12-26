<div align="center">

# ✈️ AI Travel Company

### An autonomous multi-agent system that plans, prices, and revises real trips — like a travel agency staffed entirely by AI.

*12 specialized AI agents collaborate on a LangGraph workflow — researching flights, hotels, visas, weather, deals and itineraries in parallel, then reviewing their own work and pausing for **you** to approve or request changes.*

<br/>

[![Live Demo](https://img.shields.io/badge/▶_Live_Demo-Streamlit_Cloud-FF4B4B?logo=streamlit&logoColor=white)](https://agentic-travel-company-pranjaltyagi.streamlit.app/)

[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.6-1C3C3C?logo=langchain&logoColor=white)](https://langchain-ai.github.io/langgraph/)
[![Groq](https://img.shields.io/badge/Groq-GPT--OSS_120B-F55036?logo=meta&logoColor=white)](https://groq.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.46-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Tests](https://img.shields.io/badge/tests-236_passing-4c1?logo=pytest&logoColor=white)](#-testing--ci)
[![CI](https://img.shields.io/badge/CI-GitHub_Actions-2088FF?logo=githubactions&logoColor=white)](.github/workflows/ci.yml)
[![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)](Dockerfile)
[![License](https://img.shields.io/badge/License-MIT-blue)](LICENSE)

</div>

---

> **🎬 Live demo:** **[agentic-travel-company-pranjaltyagi.streamlit.app](https://agentic-travel-company-pranjaltyagi.streamlit.app/)**
>
> Try a query like *"Trip to Goa for 5 days under 40k"* and watch the agents work.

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

Built, hardened, and covered by **236 automated tests** with CI and a Dockerfile.

---

## ✨ Features

| | |
|---|---|
| 🧭 **Natural-language planning** | "Trip to Paris for 6 days under 3 lakhs" → a complete, costed itinerary |
| ✈️🏨 **Flight & hotel options** | Extracted from live web search, prices normalized to INR |
| 🍽️ **Follows your preferences** | Food preferences reach every meal, and the reviewer checks each day against what you asked for |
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
**Data APIs:** Tavily (search) · OpenWeather · Nominatim/Geopy
**UI:** Streamlit · Folium · Matplotlib
**Persistence:** Postgres / Neon (checkpoints, cache, trips, memory), with SQLite files as the local default
**Validation & Docs:** Pydantic · ReportLab (PDF)
**Quality:** Pytest · GitHub Actions · Docker

---

## 🚀 Getting Started

### 1. Clone & install
```bash
git clone https://github.com/Pranjaltyagi76/Agentic-Travel-Company.git
cd Agentic-Travel-Company
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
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
| `PUBLIC_URL` | The website's address (default `http://localhost:3000`) | For deployment |

### 3. Run
```bash
streamlit run frontend.py
```

### 🗄️ Database (needed for deployment)

Paused runs, the tool cache, saved trips and trip memory go to Postgres when
`DATABASE_URL` is set. Create a free project at [neon.com](https://neon.com),
copy its **pooled** connection string and add it to `.env`:

```bash
DATABASE_URL=postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require
```

Tables are created on first start. Without it, the app uses local SQLite files.

### 🖥️ Website (in development)

The Next.js site that will replace the Streamlit app. It needs Node 20.9 or
newer. Start the backend and the site in two terminals, then open
`http://localhost:3000`:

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

**Google sign-in.** In the [Google Cloud console](https://console.cloud.google.com/auth/clients),
create an OAuth client of type *Web application* with the authorised redirect
URI `PUBLIC_URL/api/auth/callback` (locally,
`http://localhost:3000/api/auth/callback`), and put its id and secret in
`.env` as `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`. Without them the site
works for shared links only and says sign-in isn't available.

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
| `GET /api/me` | Who is signed in and what they can still do today; `DELETE` deletes the account |

Everything under `/api/runs` and listing or deleting trips needs a signed-in
session. A plan is only shown to the person who asked for it; another
person gets a 404. Saved trips are readable by anyone with the link.

The stream sends an `agent` event when each agent starts and completes, with
its results, then one `end` event. Close the `EventSource` on `end`. If the
connection or the server drops before that, reconnecting replays the missed
events and continues from the last finished agent.

**Daily limits.** Each person can start `TRIPS_PER_DAY` new trips (default 3)
and ask for `CHANGES_PER_DAY` changes (default 10) a day. Everyone together
can spend about `DAILY_AI_CALLS` AI calls (default 170, under Groq's free 100
requests a day per model); when that runs low, new trips pause for everyone.
Over a limit, the API answers 429 with `limit` (`trips`, `changes` or
`everyone`) and `resets_at`. Days start at midnight UTC, 5:30 am in India.

### 🐳 Or with Docker
```bash
docker build -t ai-travel-company .
docker run --env-file .env -v travel-data:/data -p 8501:8501 ai-travel-company
```

The image runs as an unprivileged user and ships a healthcheck on Streamlit's
`/_stcore/health`.

> **Set `DATABASE_URL`, or mount the volume.** Without a database, all mutable state — checkpoints, tool cache, saved
> trips, company memory, logs — lives under `DATA_DIR` (`/data` in the image).
> Without a volume it goes to the container's writable layer and every saved
> trip and paused run is discarded on restart. Locally `DATA_DIR` defaults to
> the project root, so nothing changes for development.

---

## 🧪 Testing & CI

```bash
pytest
```

**204 backend tests**, with no external network or API keys, covering state reducers, the parallel graph wiring, HITL interrupt/resume, the revision loop, output guardrails, LLM calls per trip, caching, semantic memory, saved trips, the HTTP API, Google sign-in (with Google faked), private plans, daily limits, deleting an account, resuming cut-off runs, map lookups, offer checks and PDF export. Every push runs them via **GitHub Actions**.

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
├── ui/              # Map, metrics panel, PDF export
├── backend/         # FastAPI: live progress stream, resumable runs, saved trips, map places
├── config/          # LLM (+ fallback), database, settings, paths (DATA_DIR), metrics, logging
├── tests/           # 204 pytest tests
├── web/             # Next.js website (own tests alongside the code)
├── frontend.py      # Streamlit app
├── Dockerfile · .github/workflows/ci.yml
```

---

## 🔑 Accounts & access

**The website** uses Google sign-in (OAuth with PKCE, handled by the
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

**The Streamlit app** still has no login while it's being retired. It mints a
random account key per browser that scopes saved trips, and each saved trip
has a separate share id. Anyone holding a key has full access to it.

---

## 🗺️ Roadmap

- [ ] Live flight & hotel inventory + FX conversion
- [ ] Embedding-based vector memory (drop-in behind `retrieve_similar`)
- [x] Real authentication for accounts on the website (Google sign-in)
- [ ] Modularize the Streamlit UI

---

## 👤 Author

**Pranjal Tyagi** — [GitHub](https://github.com/Pranjaltyagi76) · [LinkedIn](https://www.linkedin.com/in/pranjal-tyagi200508/)

<div align="center">

If this project impressed you, consider giving it a ⭐

</div>

## 📄 License

[MIT](LICENSE) © Pranjal Tyagi
