"""Render the LLM usage/cost metrics panel."""

import streamlit as st


def render_metrics(snapshot):
    """Show LLM calls, token usage and estimated cost for the last run.

    `snapshot` is the dict returned by UsageTracker.snapshot().
    """
    if not snapshot:
        return

    st.markdown("### 📊 Run Metrics")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "LLM Calls",
        snapshot.get("llm_calls", 0)
    )
    col2.metric(
        "Input Tokens",
        f"{snapshot.get('input_tokens', 0):,}"
    )
    col3.metric(
        "Output Tokens",
        f"{snapshot.get('output_tokens', 0):,}"
    )
    col4.metric(
        "Est. Cost",
        f"${snapshot.get('estimated_cost_usd', 0):.4f}"
    )

    st.caption(
        f"Total tokens: {snapshot.get('total_tokens', 0):,} "
        "· cost is an estimate based on Groq list pricing."
    )
