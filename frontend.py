import uuid

import streamlit as st
from graph.runner import (
    stream_planning,
    get_run_state,
    submit_human_decision
)
from streamlit_folium import st_folium
from ui.itinerary_map import build_itinerary_map
from ui.company_metrics import render_metrics
from ui.pdf_export import build_travel_pdf
from config.metrics import usage_tracker
from datetime import datetime
import matplotlib.pyplot as plt
from memory.company_memory import (
    add_trip_memory
)
from memory.trip_store import (
    trip_store
)
from config.logging_config import get_logger

logger = get_logger(__name__)

st.set_page_config(
    page_title="AI Travel Booking System",
    page_icon="✈️",
    layout="wide"
)


def data_confidence_badge(verified, source):
    """Render a Verified/Estimated badge for flight & hotel data quality."""
    if verified:
        st.success(
            "✅ **Verified** — live inventory (Amadeus)",
            icon="✅"
        )
    else:
        st.warning(
            f"≈ **Estimated** — generated from {source or 'LLM'}, "
            "not live booking data.",
            icon="⚠️"
        )


def apply_plan_to_session(state):
    """Populate the display session_state from a plan dict (generate/load)."""
    state = state or {}
    st.session_state.requirements = state.get("extracted_requirements", {})
    st.session_state.company_tasks = state.get("company_tasks", [])
    st.session_state.budget_report = state.get("budget_report", {})
    st.session_state.flight_options = state.get("flight_options", [])
    st.session_state.flight_verified = state.get("flight_verified", False)
    st.session_state.flight_source = state.get("flight_source", "")
    st.session_state.hotel_options = state.get("hotel_options", [])
    st.session_state.hotel_verified = state.get("hotel_verified", False)
    st.session_state.hotel_source = state.get("hotel_source", "")
    st.session_state.visa_report = state.get("visa_report", {})
    st.session_state.weather_report = state.get("weather_report", {})
    st.session_state.deals_report = state.get("deals_report", {})
    st.session_state.itinerary = state.get("itinerary", [])
    st.session_state.critic_report = state.get("critic_report", {})
    st.session_state.supervisor_report = state.get("supervisor_report", {})
    st.session_state.activity_log = state.get("activity_log", [])
    st.session_state.agent_messages = state.get("agent_messages", [])
    st.session_state.events = state.get("events", [])
    st.session_state.completed_agents = state.get("completed_agents", [])
    st.session_state.last_result = state
if "tool_logs" not in st.session_state:

    st.session_state.tool_logs = []
if "revision_complete" not in st.session_state:

    st.session_state.revision_complete = False

if "revision_history" not in st.session_state:

    st.session_state.revision_history = []

if "revision_required" not in st.session_state:

    st.session_state.revision_required = False

if "revision_tasks" not in st.session_state:

    st.session_state.revision_tasks = []

if "run_thread_id" not in st.session_state:

    st.session_state.run_thread_id = ""

if "run_metrics" not in st.session_state:

    st.session_state.run_metrics = {}

if "last_result" not in st.session_state:

    st.session_state.last_result = {}

if "human_comments" not in st.session_state:

    st.session_state.human_comments = ""

if "human_decision" not in st.session_state:

    st.session_state.human_decision = ""


if "activity_log" not in st.session_state:

    st.session_state.activity_log = []

if "agent_messages" not in st.session_state:

    st.session_state.agent_messages = []

if "active_agent" not in st.session_state:

    st.session_state.active_agent = ""

if "completed_agents" not in st.session_state:

    st.session_state.completed_agents = []

if "requirements" not in st.session_state:

    st.session_state.requirements = {}

if "company_tasks" not in st.session_state:

    st.session_state.company_tasks = []

if "budget_report" not in st.session_state:

    st.session_state.budget_report = {}

if "flight_options" not in st.session_state:

    st.session_state.flight_options = []

for _dq_key in (
    "flight_verified",
    "hotel_verified"
):
    if _dq_key not in st.session_state:
        st.session_state[_dq_key] = False

for _src_key in (
    "flight_source",
    "hotel_source"
):
    if _src_key not in st.session_state:
        st.session_state[_src_key] = ""

if "selected_flight" not in st.session_state:

    st.session_state.selected_flight = {}

if "selected_hotel" not in st.session_state:

    st.session_state.selected_hotel = {}

if "itinerary" not in st.session_state:

    st.session_state.itinerary = []

if "events" not in st.session_state:

    st.session_state.events = []

if "hotel_options" not in st.session_state:

    st.session_state.hotel_options = []

if "visa_report" not in st.session_state:

    st.session_state.visa_report = {}


if "critic_feedback" not in st.session_state:

    st.session_state.critic_feedback = []

if "weather_report" not in st.session_state:

    st.session_state.weather_report = {}

if "critic_report" not in st.session_state:

    st.session_state.critic_report = {}

if "critic_score" not in st.session_state:

    st.session_state.critic_score = 0

if "trip_approved" not in st.session_state:

    st.session_state.trip_approved = False

if "corrective_actions" not in st.session_state:

    st.session_state.corrective_actions = []

if "final_plan" not in st.session_state:

    st.session_state.final_plan = ""

if "supervisor_report" not in st.session_state:

    st.session_state.supervisor_report = {}

if "destination_history" not in st.session_state:

    st.session_state.destination_history = []

if (

    "revision_request"

    not in

    st.session_state

):

    st.session_state.revision_request = {}


st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

html, body, .stApp {
    font-family: 'Inter', sans-serif;
    background-color: #080d14;
}

/* ── Hero ── */
.hero-wrapper {
    position: relative;
    border-radius: 20px;
    overflow: hidden;
    margin-bottom: 2rem;
    height: 280px;
}
.hero-bg {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
    filter: brightness(0.35);
    position: absolute;
    top: 0; left: 0;
}
.hero-content {
    position: relative;
    z-index: 2;
    height: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    padding: 2rem;
}
.hero-badge {
    background: rgba(58,123,213,0.25);
    border: 1px solid rgba(58,123,213,0.5);
    color: #7ab8f5 !important;
    font-size: 0.75rem;
    font-weight: 600;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    padding: 0.3rem 0.9rem;
    border-radius: 20px;
    margin-bottom: 0.9rem;
    display: inline-block;
}
.hero-title {
    font-size: 2.6rem;
    font-weight: 700;
    color: #ffffff;
    margin: 0 0 0.6rem;
    line-height: 1.2;
}
.hero-sub {
    color: #94adc8;
    font-size: 1rem;
    max-width: 560px;
}

/* ── Input card ── */
.input-card {
    background: #0e1623;
    border: 1px solid #1e2e44;
    border-radius: 16px;
    padding: 1.6rem 1.8rem;
    margin-bottom: 1.5rem;
}
.input-label {
    color: #7ab8f5;
    font-size: 0.8rem;
    font-weight: 600;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    margin-bottom: 0.5rem;
}

/* ── Quick destinations ── */
.dest-row {
    display: flex;
    gap: 0.5rem;
    flex-wrap: wrap;
    margin: 0.8rem 0 1.2rem;
}
.dest-chip {
    background: #111b2b;
    border: 1px solid #1e3050;
    color: #f7fdf4;
    padding: 0.35rem 0.85rem;
    border-radius: 20px;
    font-size: 0.82rem;
    cursor: pointer;
    transition: all 0.2s;
}
.dest-chip:hover { background: #1a2e47; border-color: #3a7bd5; color: #fff; }

/* ── Generate button ── */
div[data-testid="stButton"] > button {
    background: linear-gradient(135deg, #1a6bbf 0%, #0d4a8a 50%, #0a3d75 100%) !important;
    color: #ffffff !important;
    border: none !important;
    border-radius: 12px !important;
    padding: 0.85rem 2.5rem !important;
    font-size: 1.05rem !important;
    font-weight: 700 !important;
    letter-spacing: 0.03em !important;
    width: 100% !important;
    box-shadow: 0 0 24px rgba(26,107,191,0.35), 0 4px 15px rgba(0,0,0,0.4) !important;
    transition: all 0.3s ease !important;
}
div[data-testid="stButton"] > button:hover {
    box-shadow: 0 0 40px rgba(26,107,191,0.6), 0 6px 20px rgba(0,0,0,0.5) !important;
    transform: translateY(-2px) !important;
    background: linear-gradient(135deg, #2278d4 0%, #1057a0 50%, #0d4a8a 100%) !important;
}
div[data-testid="stButton"] > button:active {
    transform: translateY(0px) !important;
}

/* ── Agent status cards ── */
[data-testid="stStatusWidget"] {
    background: #0e1a2e !important;
    border: 1px solid #1e3050 !important;
    border-radius: 12px !important;
}
[data-testid="stStatusWidget"] > div:first-child {
    background: #0e1a2e !important;
    border-radius: 12px 12px 0 0 !important;
}
[data-testid="stStatusWidget"] details,
[data-testid="stStatusWidget"] details > div,
[data-testid="stStatusWidget"] [data-testid="stVerticalBlock"] {
    background: #0a1520 !important;
    color: #ffffff !important;
    padding: 0.25rem 0.5rem !important;
}
[data-testid="stStatusWidget"] * { color: #ffffff !important; }
[data-testid="stStatusWidget"] a { color: #4ea8f0 !important; }
[data-testid="stStatusWidget"] hr { border-color: #1e3050 !important; }

/* ── Section headers ── */
.sec-head {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    margin: 2rem 0 0.75rem;
    padding-bottom: 0.5rem;
    border-bottom: 1px solid #1e2e44;
}
.sec-head span { font-size: 1.15rem; font-weight: 600; color: #e0edf8; }

/* ── Sidebar ── */
section[data-testid="stSidebar"] {
    background: #090e18 !important;
    border-right: 1px solid #141f30 !important;
}
.sidebar-chip {
    background: #0e1a2b;
    border: 1px solid #1a2e44;
    border-radius: 8px;
    padding: 0.45rem 0.75rem;
    margin-bottom: 0.4rem;
    font-size: 0.83rem;
    color: #7aa8cc;
}
.sidebar-title { color: #e0edf8; font-size: 1rem; font-weight: 600; margin: 1rem 0 0.5rem; }

/* Hide branding */
#MainMenu, footer, header { visibility: hidden; }

/* Textarea */
.stTextArea textarea {
    background: #0a1520 !important;
    border: 1px solid #1e2e44 !important;
    border-radius: 10px !important;
    color: #e8f4ff !important;
    font-size: 0.95rem !important;
    resize: none !important;
}
.stTextArea textarea:focus {
    border-color: #3a7bd5 !important;
    box-shadow: 0 0 0 2px rgba(58,123,213,0.2) !important;
}
.stTextArea textarea::placeholder { color: #4a6a85 !important; }

/* Text input (sidebar User ID field) */
input[type="text"], .stTextInput input {
    background: #0e1a2b !important;
    border: 1px solid #1a2e44 !important;
    border-radius: 8px !important;
    color: #e0edf8 !important;
}
input[type="text"]:focus, .stTextInput input:focus {
    border-color: #3a7bd5 !important;
    box-shadow: 0 0 0 2px rgba(58,123,213,0.2) !important;
}
input[type="text"]::placeholder { color: #3a5570 !important; }

/* All Streamlit labels — dark bg → light text */
.stTextInput label, .stTextArea label,
.stSelectbox label, .stNumberInput label {
    color: #7ab8f5 !important;
    font-size: 0.82rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.08em !important;
}

/* General markdown / paragraph text */
.stMarkdown p, .stMarkdown li, .stMarkdown td, .stMarkdown th {
    color: #cce0f5 !important;
}
.stMarkdown h1, .stMarkdown h2, .stMarkdown h3 { color: #e8f4ff !important; }
.stMarkdown code {
    background: #0e1a2b !important;
    color: #7ab8f5 !important;
    padding: 0.15em 0.4em;
    border-radius: 4px;
}

/* Metric labels — was #5a7a96 (too dim on dark bg) */
.metric-lbl { color: #7aa8cc !important; }

/* Streamlit warning / info / success on dark bg */
.stAlert { background: #0e1a2b !important; border-radius: 10px !important; }
.stAlert p, .stAlert div { color: #e0edf8 !important; }

/* Sidebar text & dividers */
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] span,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] .stMarkdown { color: #a0c4e0 !important; }
section[data-testid="stSidebar"] hr { border-color: #1a2e44 !important; }

/* Download button — light bg → dark text  */
div[data-testid="stDownloadButton"] > button {
    background: #1a3a5c !important;
    color: #e8f4ff !important;
    border: 1px solid #2a5080 !important;
    border-radius: 10px !important;
}
</style>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("<div class='sidebar-title'>🌍 AI Travel Planner</div>", unsafe_allow_html=True)
    st.markdown("---")

    # No auth: the account key IS the credential, so it defaults to a random
    # uuid4 rather than a guessable name. Someone can paste a key back in to
    # restore their history, but they can't reach anyone else's by typing a
    # plausible id.
    if "account_id" not in st.session_state:
        st.session_state.account_id = uuid.uuid4().hex

    account_id = st.text_input(
        "🔑 Account key",
        value=st.session_state.account_id,
        type="password",
        help="Save this key to get your trip history back later. "
             "Anyone with it can see your saved trips — treat it like a password.",
    ).strip() or st.session_state.account_id

    st.session_state.account_id = account_id

    with st.expander("Show my account key"):
        st.code(account_id, language=None)
        st.caption("Copy this somewhere safe — it's the only way back to your trips.")

    st.markdown("<div class='sidebar-title'>Powered by</div>", unsafe_allow_html=True)
    for tech in ["🔗 LangGraph", "🧠 Groq · LLaMA 3.3 70B", "🗄️ SQLite", "🔍 Tavily Search", "✈️ Amadeus"]:
        st.markdown(f"<div class='sidebar-chip'>{tech}</div>", unsafe_allow_html=True)

    st.markdown("<div class='sidebar-title'>Agent Pipeline</div>", unsafe_allow_html=True)
    for step in ["① Planner Agent","② Budget Agent","③ Flight Agent","④ Hotel Agent","⑤ Visa Agent","⑥ Weather Agent","⑦ Critic Agent","⑧ Supervisor Agent"]:

        st.markdown(f"<div class='sidebar-chip'>{step}</div>", unsafe_allow_html=True)

    st.markdown("---")

    st.subheader("🏢 Company Status")

    st.markdown(
        f"""
    Current Agent:

    **{st.session_state.active_agent or "Idle"}**
        """
    )


# ── Hero ──────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="hero-wrapper">
    <img class="hero-bg"
         src="https://images.unsplash.com/photo-1436491865332-7a61a109cc05?w=1400&q=80"
         alt="airplane above clouds"/>
    <div class="hero-content">
        <div class="hero-badge">✦ Multi-Agent AI System</div>
        <div class="hero-title">✈️ AI Travel Booking System</div>
        <div class="hero-sub">An AI travel company where specialized agents collaborate, communicate, review decisions, and build travel plans together.</div>
    </div>
</div>
""", unsafe_allow_html=True)

st.markdown(
    """
    <div class='sec-head'>
    <span>🏢 Agent Company Dashboard</span>
    </div>
    """,
    unsafe_allow_html=True
)
col1, col2, col3, col4 = st.columns(4)

with col1:

    st.metric(
        "Active Agent",
        st.session_state.active_agent
        if st.session_state.active_agent
        else "Idle"
    )

with col2:

    st.metric(
        "Events",
        len(
            st.session_state.agent_messages
        )
    )

with col3:

    st.metric(
        "Activities",
        len(
            st.session_state.activity_log
        )
    )

with col4:

    st.metric(

        "Tasks",

        len(
            st.session_state.company_tasks
        )

    )

st.markdown(
    """
    <div class='sec-head'>
    <span>🏢 Agent Society Status</span>
    </div>
    """,
    unsafe_allow_html=True
)

status_col1, status_col2 = st.columns(2)

with status_col1:

    st.write(
        "Current Agent:"
    )

    st.success(
        st.session_state.active_agent
        if st.session_state.active_agent
        else "Idle"
    )

with status_col2:

    st.write(
        "Completed Agents"
    )

    st.info(
        len(
            st.session_state.completed_agents
        )
    )

# ── Destination image strip ───────────────────────────────────────────────────
DESTINATIONS = [
    ("🇯🇵 Tokyo",     "https://images.unsplash.com/photo-1540959733332-eab4deabeeaf?w=300&q=70"),
    ("🇫🇷 Paris",     "https://images.unsplash.com/photo-1502602898657-3e91760cbb34?w=300&q=70"),
    ("🇹🇭 Bangkok",   "https://images.unsplash.com/photo-1508009603885-50cf7c579365?w=300&q=70"),
    ("🇮🇹 Rome",      "https://images.unsplash.com/photo-1552832230-c0197dd311b5?w=300&q=70"),
    ("🇦🇪 Dubai",     "https://images.unsplash.com/photo-1512453979798-5ea266f8880c?w=300&q=70"),
]

cols = st.columns(5)
for col, (name, img_url) in zip(cols, DESTINATIONS):
    with col:
        st.markdown(f"""
        <div style="border-radius:10px;overflow:hidden;position:relative;height:90px;cursor:pointer;">
            <img src="{img_url}" style="width:100%;height:100%;object-fit:cover;filter:brightness(0.55);" />
            <div style="position:absolute;bottom:8px;left:0;right:0;text-align:center;
                        color:#fff;font-size:0.8rem;font-weight:600;">{name}</div>
        </div>
        """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ── Input ─────────────────────────────────────────────────────────────────────
st.markdown("<div class='input-label'>🗺️ Describe your trip</div>", unsafe_allow_html=True)

QUICK = ["7-day Japan under ₹2L", "Paris trip for 5 days", "Dubai weekend trip", "Bali backpacking 10 days"]
qcols = st.columns(len(QUICK))
quick_fill = ""
for qc, label in zip(qcols, QUICK):
    with qc:
        if st.button(label, key=f"q_{label}"):
            quick_fill = label

user_query = st.text_area(
    "",
    value=quick_fill,
    placeholder="e.g. Plan a complete 7-day Japan trip including flights, hotels and sightseeing under ₹2 lakhs",
    height=100,
    label_visibility="collapsed",
)

st.markdown("---")

# =========================
# ROW 1
# =========================

activity_col, message_col, event_col = st.columns(
    3
)

with activity_col:

    st.markdown(
        "### 📋 Activity Feed"
    )

    if st.session_state.activity_log:

        for item in reversed(
            st.session_state.activity_log[-8:]
        ):

            st.info(
                f"""
{item['time']}

{item['agent']}

{item['activity']}
                """
            )

    else:

        st.caption(
            "No activity yet"
        )


with message_col:

    st.markdown(
        "### 💬 Agent Messages"
    )

    if st.session_state.agent_messages:

        for msg in reversed(
            st.session_state.agent_messages[-8:]
        ):

            st.success(
                f"""
{msg['sender']}
→
{msg['receiver']}

{msg['content']}
                """
            )

    else:

        st.caption(
            "No messages yet"
        )


with event_col:

    st.markdown(
        "### ⚡ Live Events"
    )

    if st.session_state.events:

        for event in reversed(
            st.session_state.events[-8:]
        ):

            st.warning(
                f"""
{event['agent']}

{event['content']}
                """
            )

    else:

        st.caption(
            "No events yet"
        )


# =========================
# ROW 2
# =========================

requirement_col, task_col = st.columns(
    [3, 4]
)

with requirement_col:

    st.markdown(
        "### 📋 Requirements"
    )

    if st.session_state.requirements:

        st.json(
            st.session_state.requirements
        )

    else:

        st.caption(
            "No requirements extracted"
        )


with task_col:

    st.markdown(
        "### 📌 Task Board"
    )

    completed_tasks = len(

        [
            task

            for task in
            st.session_state.company_tasks

            if task["status"]
            == "Completed"
        ]

    )

    pending_tasks = len(

        [
            task

            for task in
            st.session_state.company_tasks

            if task["status"]
            == "Assigned"
        ]

    )

    failed_tasks = len(

        [
            task

            for task in
            st.session_state.company_tasks

            if task["status"]
            == "Failed"
        ]

    )

    summary_col1, summary_col2, summary_col3 = st.columns(
        3
    )

    with summary_col1:

        st.metric(
            "Completed",
            completed_tasks
        )

    with summary_col2:

        st.metric(
            "Pending",
            pending_tasks
        )

    with summary_col3:

        st.metric(
            "Failed",
            failed_tasks
        )

    if st.session_state.company_tasks:

        for task in st.session_state.company_tasks:

            status_icon = {

                "Assigned":
                "🟡",

                "In Progress":
                "🔵",

                "Completed":
                "🟢",

                "Failed":
                "🔴"

            }.get(
                task["status"],
                "⚪"
            )

            st.info(
                f"""
Task #{task['task_id']}

{task['assigned_to']}

{task['task']}

{status_icon}
{task['status']}
                """
            )

    else:

        st.caption(
            "No tasks available"
        )


# =========================
# ROW 3
# =========================

budget_col, flight_col, hotel_col, visa_col, weather_col = st.columns(
    5
)

with budget_col:

    st.markdown(
        "### 💰 Budget"
    )

    if st.session_state.budget_report:

        report = (
            st.session_state
            .budget_report
        )

        user_budget = report.get(

            "user_budget",

            0

        )

        estimated_cost = report.get(

            "estimated_trip_cost",

            0

        )

        if user_budget:

            budget_used = (

                estimated_cost

                /

                user_budget

            )

        else:

            budget_used = 0

        st.info(
            f"""
Budget:
₹{user_budget}

Estimated:
₹{estimated_cost}

Remaining:
₹{report.get('remaining_budget')}

Status:
{report.get('budget_status')}

Reason:
{report.get('budget_reason')}
            """
        )

        st.progress(

            min(

                budget_used,

                1.0

            )

        )

        st.caption(

            f"{budget_used * 100:.1f}% of budget used"

        )
        labels = [

            "Flights",

            "Hotels",

            "Food",

            "Transport",

            "Activities"

        ]

        sizes = [

            report.get(

                "flight_cost",

                0

            ),

            report.get(

                "hotel_cost",

                0

            ),

            report.get(

                "food_cost",

                0

            ),

            report.get(

                "transport_cost",

                0

            ),

            report.get(

                "activities_cost",

                0

            )

        ]

        # Coerce to numbers: a fallback/partial budget report can carry None
        # or non-numeric costs, and matplotlib's pie raises "cannot convert
        # float NaN to integer" when the slices sum to zero. That error would
        # halt the whole render — plan and review panel included — so guard it.
        def _num(v):
            try:
                return max(float(v), 0.0)
            except (TypeError, ValueError):
                return 0.0

        sizes = [_num(s) for s in sizes]

        if sum(sizes) > 0:

            fig, ax = plt.subplots(
                figsize=(4, 4)
            )

            ax.pie(
                sizes,
                labels=labels,
                autopct="%1.1f%%",
                startangle=90
            )

            ax.axis(
                "equal"
            )

            st.pyplot(
                fig
            )

        else:

            st.caption(
                "Cost breakdown unavailable for this plan."
            )

        suggestions = report.get(

            "optimization_suggestions",

            []

        )

        if suggestions:

            st.markdown(

                "**Suggestions**"

            )

            for suggestion in suggestions:

                st.write(

                    f"• {suggestion}"

                )


with flight_col:

    st.markdown(
        "### ✈️ Flights"
    )

    if st.session_state.flight_options:

        for flight in (
            st.session_state
            .flight_options
        ):

            st.info(
                f"""
{flight.get(

    "destination",

    st.session_state.requirements.get(

        "destination",

        "Unknown"

    )

)}

{flight.get(

    "airline",

    "Unknown"

)}
{flight.get(

    "arrival",

    "N/A"

)}
{flight.get(

    "departure",

    "N/A"

)}

₹{flight.get(

    "estimated_price",

    "N/A"

)}
                """
            )

#########################
st.markdown(

    "---"

)

st.markdown(

    "## ✈️ Flight Selection"

)

if st.session_state.flight_options:

    data_confidence_badge(
        st.session_state.get("flight_verified"),
        st.session_state.get("flight_source")
    )

    flight_names = []

    for flight in (

        st.session_state.flight_options

    ):

        flight_names.append(

            f"{flight['airline']} | ₹{flight['estimated_price']} | {flight['departure']} → {flight['arrival']}"

        )

    selected_index = st.radio(

        "Choose your preferred flight",

        options=range(

            len(

                flight_names

            )

        ),

        format_func=lambda i:

            flight_names[i]

    )

    st.session_state.selected_flight = (

        st.session_state.flight_options[

            selected_index

        ]

    )

    st.success(

        f"""
Selected Flight

Airline:
{st.session_state.selected_flight['airline']}

Price:
₹{st.session_state.selected_flight['estimated_price']}

Departure:
{st.session_state.selected_flight['departure']}

Arrival:
{st.session_state.selected_flight['arrival']}
        """

    )

with hotel_col:

    st.markdown(
        "### 🏨 Hotels"
    )

    if st.session_state.hotel_options:

        for hotel in (
            st.session_state
            .hotel_options
        ):

            st.info(
                f"""
{hotel['hotel_name']}

{hotel['location']}

₹{hotel['price_per_night']}
                """
            )

st.markdown(

    "---"

)

st.markdown(

    "## 🏨 Hotel Selection"

)

if st.session_state.hotel_options:

    data_confidence_badge(
        st.session_state.get("hotel_verified"),
        st.session_state.get("hotel_source")
    )

    hotel_names = []

    for hotel in (

        st.session_state.hotel_options

    ):

        hotel_names.append(

            f"{hotel['hotel_name']} | ₹{hotel['price_per_night']} | ⭐ {hotel.get('rating','N/A')}"

        )

    selected_index = st.radio(

        "Choose your preferred hotel",

        options=range(

            len(

                hotel_names

            )

        ),

        format_func=lambda i:

            hotel_names[i],

        key="hotel_selector"

    )

    st.session_state.selected_hotel = (

        st.session_state.hotel_options[

            selected_index

        ]

    )

    st.success(

        f"""
Selected Hotel

Hotel:
{st.session_state.selected_hotel.get('hotel_name')}

Location:
{st.session_state.selected_hotel.get('location')}

Price:
₹{st.session_state.selected_hotel.get('price_per_night')}

Rating:
⭐ {st.session_state.selected_hotel.get('rating')}
        """

    )

st.markdown(

    "---"

)

st.markdown(

    "## 🗓️ Smart Itinerary"

)

if st.session_state.get(

    "itinerary",

    []

):

    for day in st.session_state.itinerary:

        st.info(

            f"""
Day {day.get('day')}

🍳 Breakfast
{day.get('breakfast')}

🌅 Morning
{day.get('morning_activity')}

🍽️ Lunch
{day.get('lunch')}

🏛️ Afternoon
{day.get('afternoon_activity')}

🌙 Dinner
{day.get('dinner')}
            """

        )

else:

    st.caption(

        "No itinerary generated."

    )


# ── Interactive itinerary map ─────────────────────────────────────────────
_itinerary = st.session_state.get("itinerary", [])
_destination = st.session_state.get("requirements", {}).get("destination")

if _destination:

    st.markdown("### 🗺️ Trip Map")

    # Geocoding is slow (rate-limited); only rebuild when the trip changes OR
    # when a previous attempt produced no map (so a transient geocode failure
    # doesn't get memoised as permanently unavailable).
    map_key = f"{_destination}|{len(_itinerary)}"

    if (
        st.session_state.get("_map_key") != map_key
        or st.session_state.get("_trip_map") is None
    ):

        with st.spinner("Mapping your itinerary..."):
            _built = build_itinerary_map(
                _destination,
                _itinerary
            )

        st.session_state._trip_map = _built
        if _built is not None:
            st.session_state._map_key = map_key

    trip_map = st.session_state.get("_trip_map")

    if trip_map is not None:
        st_folium(
            trip_map,
            use_container_width=True,
            height=450,
            returned_objects=[]
        )
    else:
        st.caption(
            "Map unavailable (could not locate the destination)."
        )


# ── LLM usage / cost metrics ──────────────────────────────────────────────
render_metrics(st.session_state.get("run_metrics"))


# ── Download the plan as a PDF ────────────────────────────────────────────
_last_result = st.session_state.get("last_result") or {}

if _last_result.get("extracted_requirements"):

    _dest = (
        _last_result["extracted_requirements"].get("destination")
        or "trip"
    )

    st.download_button(
        "📄 Download travel plan (PDF)",
        data=build_travel_pdf(_last_result),
        file_name=f"travel_plan_{_dest}.pdf".replace(" ", "_"),
        mime="application/pdf",
        use_container_width=True
    )


# ── Saved / shareable trips ───────────────────────────────────────────────
with st.expander("💾 Saved Trips", expanded=False):

    save_col, share_col = st.columns(2)

    with save_col:
        if _last_result.get("extracted_requirements"):
            if st.button("💾 Save current trip", use_container_width=True):
                _sid = trip_store.save_trip(account_id, _last_result)
                st.success("Saved to your account.")
                st.caption("Share ID — anyone with this link can view the plan:")
                st.code(_sid, language=None)
        else:
            st.caption("Generate a plan first to save it.")

    with share_col:
        _share_id = st.text_input("Load by Share ID", key="share_id_input")
        if st.button("📂 Load shared trip", use_container_width=True):
            _loaded = trip_store.get_trip((_share_id or "").strip())
            if _loaded:
                apply_plan_to_session(_loaded)
                st.rerun()
            else:
                st.error("No trip found for that Share ID.")

    # Never echo the account key back into the page — it's the credential.
    st.markdown("**Your saved trips**")

    _my_trips = trip_store.list_trips(account_id)

    if not _my_trips:
        st.caption("No saved trips yet.")

    for _t in _my_trips:
        _c1, _c2 = st.columns([4, 1])
        _c1.write(
            f"🧳 **{_t['destination']}** · {_t['created_at']} · "
            f"share id `{_t['trip_id']}`"
        )
        if _c2.button("Load", key=f"load_{_t['trip_id']}"):
            _loaded = trip_store.get_trip(_t["trip_id"])
            if _loaded:
                apply_plan_to_session(_loaded)
                st.rerun()


with visa_col:

    st.markdown(
        "### 📄 Visa"
    )

    if st.session_state.visa_report:

        report = (
            st.session_state
            .visa_report
        )

        st.info(
            f"""
Required:
{report.get('visa_required')}

Processing Days:
{report.get('processing_days')}

Visa Type:
{report.get('visa_type')}

Remarks:
{report.get('remarks')}
            """
        )

st.markdown(

    "---"

)

st.markdown(

    "## 🎟️ Booking Assistant"

)

if (

    st.session_state.get(

        "selected_flight"

    )

    and

    st.session_state.get(

        "selected_hotel"

    )

):

    destination = (

        st.session_state

        .selected_flight

        .get(

            "destination",

            ""

        )

    )

    flight_query = (

        destination

        .replace(

            " ",

            "+"

        )

    )

    hotel_query = (

        destination

        .replace(

            " ",

            "+"

        )

    )

    flight_col1, flight_col2 = st.columns(

        2

    )

    with flight_col1:

        st.link_button(

            "✈️ Google Flights",

            f"https://www.google.com/travel/flights?q={flight_query}"

        )

        st.link_button(

            "✈️ MakeMyTrip Flights",

            f"https://www.makemytrip.com/flights/"

        )

    with flight_col2:

        st.link_button(

            "🏨 Booking.com",

            f"https://www.booking.com/searchresults.html?ss={hotel_query}"

        )

        st.link_button(

            "🏨 Agoda",

            f"https://www.agoda.com/search?city={hotel_query}"

        )

        st.link_button(

            "🏨 Expedia",

            f"https://www.expedia.com/Hotel-Search?destination={hotel_query}"

        )

else:

    st.info(

        "Select both a flight and a hotel to unlock booking links."

    )


with weather_col:

    st.markdown(
        "### 🌦️ Weather"
    )

    if st.session_state.weather_report:

        report = (
            st.session_state
            .weather_report
        )

        st.info(
            f"""
Temperature:
{report.get('temperature')}

Condition:
{report.get('condition')}

Advice:
{report.get('travel_advice')}
            """
        )


st.markdown(
    "### 🎁 Travel Deals"
)

if st.session_state.get(

    "deals_report"

):

    report = st.session_state.deals_report

    offers = report.get(

        "offers",

        []

    )

    for offer in offers:

        st.success(

            f"""
Platform:
{offer.get('platform')}

Offer:
{offer.get('title')}

Coupon:
{offer.get('coupon')}

Expiry:
{offer.get('expiry')}
            """

        )


st.markdown("---")

st.markdown(

    "## 🔧 Tool Execution"

)

if st.session_state.tool_logs:

    for log in reversed(

        st.session_state.tool_logs

    ):

        status = (

            "✅"

            if log["success"]

            else

            "❌"

        )

        st.info(

            f"""
Tool:
{log['tool']}

Source:
{log['source']}

Execution Time:
{log['execution_time']} sec

Status:
{status}
            """

        )

else:

    st.caption(

        "No tool executions yet."

    )


# =========================
# ROW 4
# =========================

st.markdown("---")

st.markdown("---")
st.markdown("---")

st.markdown(
    "## 🏢 Company Operations Center"
)

ops_col1, ops_col2, ops_col3 = st.columns(
    3
)

with ops_col1:

    st.metric(
        "Completed Agents",
        len(
            st.session_state.completed_agents
        )
    )

with ops_col2:

    st.metric(
        "Total Tasks",
        len(
            st.session_state.company_tasks
        )
    )

with ops_col3:

    st.metric(
        "Current Agent",
        st.session_state.active_agent
        if st.session_state.active_agent
        else "Idle"
    )
st.markdown("---")

st.markdown("---")

st.markdown(
    "## 🔍 Critic Review"
)

if st.session_state.critic_report:

    report = (
        st.session_state
        .critic_report
    )

    critic_col1, critic_col2, critic_col3 = st.columns(
        3
    )

    with critic_col1:

        st.metric(
            "Critic Score",
            report.get(
                "critic_score",
                0
            )
        )

    with critic_col2:

        st.metric(
            "Passed Audits",
            f"{report.get('passed_audits',0)}/{report.get('total_audits',0)}"
        )

    with critic_col3:

        st.metric(
            "Verdict",
            report.get(
                "critic_verdict",
                "UNKNOWN"
            )
        )

    audit_col1, audit_col2 = st.columns(
        2
    )

    with audit_col1:

        st.info(
            f"""
Budget Audit

{report['budget_audit']['status']}

{report['budget_audit']['remarks']}
            """
        )

        st.info(
            f"""
Flight Audit

{report['flight_audit']['status']}

{report['flight_audit']['remarks']}
            """
        )

        st.info(
            f"""
Hotel Audit

{report['hotel_audit']['status']}

{report['hotel_audit']['remarks']}
            """
        )

    with audit_col2:

        st.info(
            f"""
Visa Audit

{report['visa_audit']['status']}

{report['visa_audit']['remarks']}
            """
        )

        st.info(
            f"""
Weather Audit

{report['weather_audit']['status']}

{report['weather_audit']['remarks']}
            """
        )

    st.markdown(
        "### 📝 Critic Feedback"
    )

    for feedback in (
        st.session_state
        .critic_feedback
    ):

        st.warning(
            feedback
        )

st.markdown("---")

st.markdown(
    "## 👨 Human Review Panel"
)

decision_col1, decision_col2 = st.columns(
    2
)

with decision_col1:

    human_approve = st.button(
        "✅ Approve Plan"
    )

with decision_col2:

    human_reject = st.button(
        "❌ Reject Plan"
    )

human_comments = st.text_area(
    "Review Comments",
    placeholder=
    "Enter revision requests or approval comments..."
)

if human_approve:

    st.session_state.human_decision = (
        "APPROVED"
    )

    st.session_state.human_comments = (
        human_comments
    )

    # Resume the paused LangGraph run to completion with the human decision.
    if st.session_state.get("run_thread_id"):
        submit_human_decision(
            st.session_state.run_thread_id,
            "APPROVED",
            human_comments
        )

    st.session_state.revision_required = (
        False
    )
    st.session_state.revision_complete = (
        True
    )

    st.session_state.revision_tasks = []
    add_trip_memory(

        st.session_state
        .requirements
        .get(
            "destination"
        ),

        st.session_state
        .requirements
        .get(
            "budget"
        ),

        True,

        human_comments

    )

    # Re-render the whole page so every panel reflects the approved run, not
    # just the sections below this block. The button is False on the rerun,
    # so the decision is not resubmitted.
    st.rerun()

if human_reject:
    st.session_state.tool_logs = []
    st.session_state.human_decision = (
        "REJECTED"
    )

    st.session_state.human_comments = (
        human_comments
    )

    st.session_state.tool_logs = []

    # Graph-native revision: resume the run so human_agent -> revision_agent
    # -> supervisor -> critic re-plans the rejected parts, then it pauses for
    # review again. revision_state is the resulting merged graph state.
    revision_state = {}

    if st.session_state.get("run_thread_id"):

        with st.status(
            "🔄 Revising your plan...",
            expanded=True
        ) as status:

            submit_human_decision(
                st.session_state.run_thread_id,
                "REJECTED",
                human_comments
            )

            status.update(
                label="✅ Revised plan ready for your review",
                state="complete"
            )

        revision_state = get_run_state(
            st.session_state.run_thread_id
        )

    st.session_state.requirements = revision_state.get(
        "extracted_requirements",
        st.session_state.requirements
    )
    st.session_state.flight_verified = revision_state.get("flight_verified", False)
    st.session_state.flight_source = revision_state.get("flight_source", "")
    st.session_state.hotel_verified = revision_state.get("hotel_verified", False)
    st.session_state.hotel_source = revision_state.get("hotel_source", "")
    st.session_state.itinerary = revision_state.get(
        "itinerary", st.session_state.itinerary
    )
    st.session_state.supervisor_report = revision_state.get("supervisor_report", {})
    st.session_state.critic_report = revision_state.get("critic_report", {})
    st.session_state.revision_history = revision_state.get("revision_history", [])
    st.session_state.run_metrics = usage_tracker.snapshot()
    st.session_state.last_result = revision_state


    st.session_state.budget_report = (

        revision_state.get(

            "budget_report",

            {}

        )

    )

    st.session_state.flight_options = (

        revision_state.get(

            "flight_options",

            []

        )

    )

    st.session_state.hotel_options = (

        revision_state.get(

            "hotel_options",

            []

        )

    )

    st.session_state.visa_report = (

        revision_state.get(

            "visa_report",

            {}

        )

    )

    st.session_state.weather_report = (

        revision_state.get(

            "weather_report",

            {}

        )

    )

    st.session_state.activity_log = (

        revision_state.get(

            "activity_log",

            st.session_state.activity_log

        )

    )

    st.session_state.agent_messages = (

        revision_state.get(

            "agent_messages",

            st.session_state.agent_messages

        )

    )

    st.session_state.events = (

        revision_state.get(

            "events",

            st.session_state.events

        )

    )

    st.session_state.completed_agents = (

        revision_state.get(

            "completed_agents",

            st.session_state.completed_agents

        )

    )


    st.session_state.revision_required = (
        True
    )
    st.session_state.revision_complete = (
        False
    )

    st.session_state.revision_tasks = revision_state.get(
        "revision_tasks",
        []
    )
    st.session_state.activity_log = (

        revision_state.get(

            "activity_log",

            st.session_state.activity_log

        )

    )

    st.session_state.agent_messages = (

        revision_state.get(

            "agent_messages",

            st.session_state.agent_messages

        )

    )

    st.session_state.events = (

        revision_state.get(

            "events",

            st.session_state.events

        )

    )

    st.session_state.completed_agents = (

        revision_state.get(

            "completed_agents",

            st.session_state.completed_agents

        )

    )

    st.session_state.active_agent = (

        "Revision Engine"

    )

    st.session_state.revision_complete = (

        True

    )

    st.session_state.revision_required = (

        False

    )

    add_trip_memory(

        st.session_state
        .requirements
        .get(
            "destination"
        ),

        st.session_state
        .requirements
        .get(
            "budget"
        ),

        False,

        human_comments

    )

    # Mirror the remaining display fields the generate path populates. The
    # revision re-runs the supervisor and critic, so the revised state carries
    # a fresh final_plan / critic verdict; without copying these the page would
    # keep showing the pre-revision plan even after the panels above refresh.
    st.session_state.final_plan = revision_state.get(
        "final_plan", st.session_state.final_plan
    )
    st.session_state.critic_feedback = revision_state.get("critic_feedback", [])
    st.session_state.critic_score = revision_state.get("critic_score", 0)
    st.session_state.trip_approved = revision_state.get("trip_approved", False)
    st.session_state.corrective_actions = revision_state.get(
        "corrective_actions", []
    )
    st.session_state.deals_report = revision_state.get("deals_report", {})
    st.session_state.company_tasks = revision_state.get(
        "company_tasks", st.session_state.company_tasks
    )
    st.session_state.tool_logs = revision_state.get("tool_logs", [])
    st.session_state.destination_history = revision_state.get(
        "destination_history", []
    )

    # A revision rewrites budget/flights/hotels/itinerary, which render above
    # this block; without a rerun those panels keep showing the old plan while
    # only the sections below update. The button is False on the rerun, so the
    # revision is not resubmitted.
    st.rerun()


if st.session_state.human_decision:

    st.markdown(
        "### 👤 Human Decision"
    )

    if (

        st.session_state
        .human_decision

        ==

        "APPROVED"

    ):

        st.success(
            "Human Approved Plan"
        )

    else:

        st.error(
            "Human Requested Revisions"
        )

    st.info(
        f"""
Decision:
{st.session_state.human_decision}

Comments:
{st.session_state.human_comments}
        """
    )


###################################

if st.session_state.revision_tasks:

    st.markdown(
        "### 🔄 Revision Tasks"
    )
    st.write(
        st.session_state.budget_report
    )

    for task in (

        st.session_state
        .revision_tasks

    ):

        st.warning(
            f"""
Agent:
{task['agent']}

Task:
{task['task']}
            """
        )


if st.session_state.revision_required:

    st.success(
        "✅ Revision workflow executed"
    )
st.markdown(

    "### 🧩 Parsed Revision Request"

)

st.json(

    st.session_state.revision_request

)
st.markdown(

    "### 📝 Updated Requirements"

)
st.markdown(

    "### 🔁 Agents Executed"

)

st.write(

    st.session_state.completed_agents

)

st.json(

    st.session_state.requirements

)

st.markdown(
    "## 🧠 Company Memory"
)

if (

    st.session_state
    .get(
        "destination_history",
        []
    )

):

    for memory in (

        st.session_state
        .destination_history

    ):

        st.info(
            f"""
Destination:
{memory['destination']}

Budget:
{memory['budget']}

Approved:
{memory['approved']}

Comments:
{memory['comments']}
            """
        )

else:

    st.caption(
        "No previous memory"
    )


st.markdown("---")

st.markdown(
    "## 🧑‍💼 Supervisor Review"
)

review_col1, review_col2, review_col3 = st.columns(
    3
)

with review_col1:

    st.metric(
        "Completed Tasks",
        st.session_state.supervisor_report.get(
            "completed_tasks",
            0
        )
    )

with review_col2:

    st.metric(
        "Total Tasks",
        st.session_state.supervisor_report.get(
            "total_tasks",
            0
        )
    )

with review_col3:

    st.metric(
        "Trip Status",
        (
            "Approved"
            if
            st.session_state.trip_approved
            else
            "Rejected"
        )
    )

if st.session_state.trip_approved:

    st.success(
        "✅ Supervisor Approved Trip"
    )

else:

    st.error(
        "❌ Supervisor Rejected Trip"
    )

if st.session_state.supervisor_report:

    st.json(
        st.session_state.supervisor_report
    )

if st.session_state.final_plan:

    st.markdown(
        "### 🗺️ Final Travel Plan"
    )

    st.info(
        st.session_state.final_plan
    )

st.markdown("---")

st.markdown(
    "## 🛠️ Corrective Actions"
)

if st.session_state.corrective_actions:

    for action in st.session_state.corrective_actions:

        st.warning(
            f"""
Agent:
{action['agent']}

Issue:
{action['issue']}

Action:
{action['action']}
            """
        )

else:

    st.success(
        "No corrective actions required"
    )

st.markdown("---")

st.markdown(
    "## 🕒 Company Timeline"
)

timeline_items = []

timeline_items.extend(
    st.session_state.activity_log
)

timeline_items = list(
    reversed(
        timeline_items
    )
)

if timeline_items:

    for item in timeline_items[:10]:

        st.info(
            f"""
{item['time']}

{item['agent']}

{item['activity']}
            """
        )

else:

    st.caption(
        "No company activity yet"
    )



st.markdown(
    "### 🔄 Workflow Progress"
)

workflow = [
    "Planner",
    "Budget",
    "Flight",
    "Hotel",
    "Visa",
    "Weather",
    "Supervisor",
    "Critic"
]

st.markdown(
    """
Planner
⬇️
Budget
⬇️
Flight
⬇️
Hotel
⬇️
Visa
⬇️
Weather
⬇️
Supervisor
⬇️
Critic
"""
)


generate = st.button("🚀  Generate My Travel Plan", use_container_width=True)

# ── Agent pipeline ────────────────────────────────────────────────────────────
AGENT_META = {
    "planner_agent": ("🧠", "Planner Agent")
}

if generate:
    st.session_state.tool_logs = []
    st.session_state.itinerary = []
    st.session_state.selected_flight = {}
    st.session_state.selected_hotel = {}
    logger.info("New run requested: %r", user_query)

    if not user_query.strip():

        st.warning(
            "Please describe your trip first."
        )

    else:

        # Unique thread per run so the checkpointer keeps this run's paused
        # state isolated and resumable when the human approves/rejects.
        # Deliberately random and NOT derived from the account key: the
        # thread id is what resumes a paused run, so a guessable one would
        # let anyone approve or reject someone else's plan.
        run_thread_id = uuid.uuid4().hex
        st.session_state.run_thread_id = run_thread_id

        # Reset usage counters so metrics reflect just this run.
        usage_tracker.reset()

        AGENT_LABELS = {
            "memory_agent": "🧠 Recalling past trips",
            "planner_agent": "📋 Planning & extracting requirements",
            "budget_agent": "💰 Estimating budget",
            "flight_agent": "✈️ Searching flights",
            "hotel_agent": "🏨 Finding hotels",
            "visa_agent": "🛂 Checking visa rules",
            "weather_agent": "🌤️ Checking weather",
            "deals_agent": "🏷️ Hunting for deals",
            "itinerary_agent": "🗺️ Building itinerary",
            "supervisor_agent": "🧑‍💼 Supervisor review",
            "critic_agent": "🔍 Quality audit",
        }

        # Stream each agent's completion live instead of one blocking call.
        with st.status(
            "🏢 Company agents are working...",
            expanded=True
        ) as status:

            for node in stream_planning(user_query, run_thread_id):

                if node.startswith("__"):
                    continue

                status.write(
                    f"✅ {AGENT_LABELS.get(node, node)}"
                )

            status.update(
                label="✅ Plan ready for your review",
                state="complete"
            )

        # The run is paused before human review; read the merged state.
        result = get_run_state(run_thread_id)

        st.session_state.run_metrics = usage_tracker.snapshot()
        st.session_state.last_result = result
        # st.write(result)
        st.session_state.activity_log = result.get(
            "activity_log",
            []
        )

        st.session_state.agent_messages = result.get(
            "agent_messages",
            []
        )

        st.session_state.active_agent = result.get(
            "active_agent",
            ""
        )

        st.session_state.completed_agents = result.get(
            "completed_agents",
            []
        )
        st.session_state.events = result.get(
            "events",
            []
        )
        st.session_state.tool_logs = result.get(
            "tool_logs",
            []

        )

        st.session_state.requirements = result.get(
            "extracted_requirements",
            {}
        )
        st.session_state.company_tasks = result.get(
            "company_tasks",
            []
        )
        st.session_state.budget_report = result.get(
            "budget_report",
            {}
        )
        st.session_state.flight_options = result.get(
            "flight_options",
            []
        )
        st.session_state.flight_verified = result.get(
            "flight_verified",
            False
        )
        st.session_state.flight_source = result.get(
            "flight_source",
            ""
        )
        st.session_state.hotel_verified = result.get(
            "hotel_verified",
            False
        )
        st.session_state.hotel_source = result.get(
            "hotel_source",
            ""
        )
        st.session_state.hotel_options = result.get(
            "hotel_options",
            []
        )
        st.session_state.visa_report = result.get(
            "visa_report",
            {}
        )

        st.session_state.weather_report = result.get(
            "weather_report",
            {}
        )
        st.session_state.deals_report = result.get(
            "deals_report",
            {}
        )
        st.session_state.itinerary = result.get(

            "itinerary",

            []

        )

        st.session_state.destination_history = result.get(
            "destination_history",
            []
        )
        st.session_state.critic_report = result.get(
            "critic_report",
            {}
        )

        st.session_state.critic_report = result.get(
            "critic_report",
            {}
        )

        st.session_state.critic_feedback = result.get(
            "critic_feedback",
            []
        )

        st.session_state.critic_score = result.get(
            "critic_score",
            0
        )

        st.session_state.supervisor_report = result.get(
            "supervisor_report",
            {}
        )

        st.session_state.trip_approved = result.get(
            "trip_approved",
            False
        )

        st.session_state.final_plan = result.get(
            "final_plan",
            ""
        )
     
        st.session_state.corrective_actions = result.get(
            "corrective_actions",
            []
        )
        logger.info(
            "Run complete | memory_summary=%r budget_sensitive=%r "
            "destination_history=%r",
            result.get("memory_summary"),
            result.get("budget_sensitive"),
            result.get("destination_history"),
        )

        # The plan is downloadable as a PDF further up the page
        # (build_travel_pdf reads the full run state). The old markdown
        # auto-save that lived here only ever emitted empty sections, so it
        # was removed rather than fixed.

        # Re-run top-to-bottom so the plan, itinerary and Human Review Panel
        # (all defined above this block) render with the state we just wrote.
        # Without this the page keeps its empty first-pass render and the run
        # looks stuck after the agents finish. The generate button is False on
        # the rerun, so the workflow does not run again.
        st.rerun()

