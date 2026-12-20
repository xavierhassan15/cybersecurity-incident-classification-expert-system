"""Dashboard Home tab and shared severity badge helper for Topic 20.

Shows ONLY real statistics loaded from SQLite history (never fake or placeholder
numbers). Uses built-in Streamlit widgets (st.metric, st.badge, st.bar_chart,
st.dataframe) with zero custom CSS.
"""

import pandas as pd
import streamlit as st

from history import DEFAULT_DB_PATH, get_summary_stats

# Number of latest incidents displayed on the Dashboard home tab.
RECENT_INCIDENTS_LIMIT = 5

# Fixed severity display order and built-in Streamlit badge colours.
SEVERITY_ORDER = ["Critical", "High", "Medium", "Low"]
SEVERITY_COLORS = {
    "Critical": "red",
    "High": "orange",
    "Medium": "blue",
    "Low": "green",
}

# Columns shown in the 5-most-recent table on the Dashboard home tab.
RECENT_COLUMNS = [
    "timestamp",
    "source",
    "name",
    "incident",
    "severity",
    "model_label",
    "confidence",
    "disagreement",
]


def render_severity_badge(severity):
    """Show severity with both colour and explicit text (never colour alone)."""
    color = SEVERITY_COLORS.get(severity, "gray")
    st.badge(f"Severity: {severity}", color=color)


def summarize_history(db_path=DEFAULT_DB_PATH, recent_limit=RECENT_INCIDENTS_LIMIT):
    """Return SQL-aggregated dashboard totals plus the newest records only."""
    return get_summary_stats(recent_limit=recent_limit, db_path=db_path)


def render_dashboard_tab(db_path=DEFAULT_DB_PATH):
    """Render the Dashboard home tab from real SQLite history."""
    st.subheader("Security Operations Overview")

    try:
        summary = summarize_history(db_path=db_path)
    except Exception:
        st.warning("Could not load dashboard metrics from local history.")
        return

    # Honest empty state — never show fake numbers or placeholder charts.
    if summary["total"] == 0:
        st.info(
            "No incidents classified yet. Open the **Classify Single Log** tab "
            "and try a demo log (or upload `sample_logs.csv`) to see real metrics here."
        )
        return

    # Top-level summary metrics.
    m1, m2 = st.columns(2)
    m1.metric("Total Incidents Classified", summary["total"])
    m2.metric("Model / Rule Disagreements", summary["disagreement_count"])

    # Severity breakdown with both colour badges and text counts.
    st.subheader("Incidents by Severity")
    severity_cols = st.columns(len(SEVERITY_ORDER))
    for col, level in zip(severity_cols, SEVERITY_ORDER):
        with col:
            st.badge(level, color=SEVERITY_COLORS[level])
            st.metric(
                label=f"{level} incidents",
                value=summary["severity_counts"][level],
                label_visibility="collapsed",
            )

    # Simple built-in bar chart of counts by incident type.
    st.subheader("Incidents by Type")
    sorted_incidents = sorted(
        summary["incident_counts"].items(),
        key=lambda item: item[1],
        reverse=True,
    )
    chart_df = pd.DataFrame(sorted_incidents, columns=["Incident", "Count"]).set_index(
        "Incident"
    )
    st.bar_chart(chart_df)

    # 5 most recent classified incidents (newest first, plain text only).
    st.subheader(f"{RECENT_INCIDENTS_LIMIT} Most Recent Incidents")
    recent_rows = []
    for record in summary["recent"]:
        row = {}
        for col in RECENT_COLUMNS:
            row[col] = record.get(col, "")
        recent_rows.append(row)

    st.dataframe(recent_rows, use_container_width=True, hide_index=True)
