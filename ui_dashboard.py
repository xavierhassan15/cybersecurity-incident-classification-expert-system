"""Dashboard Home tab and shared severity badge helper for Topic 20.

Shows ONLY real statistics loaded from SQLite history (never fake or placeholder
numbers). Uses built-in Streamlit widgets (st.metric, st.badge, st.bar_chart,
st.dataframe) with zero custom CSS.
"""

import pandas as pd
import streamlit as st

from history import DEFAULT_DB_PATH, list_records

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
    """Aggregate real counts from SQLite history for the Dashboard home tab."""
    records = list_records(limit=None, db_path=db_path)

    severity_counts = {}
    for level in SEVERITY_ORDER:
        severity_counts[level] = 0

    incident_counts = {}
    disagreement_count = 0

    for record in records:
        severity = record.get("severity", "")
        if severity in severity_counts:
            severity_counts[severity] += 1

        incident = record.get("incident", "Unknown")
        incident_counts[incident] = incident_counts.get(incident, 0) + 1

        if record.get("disagreement") == "Yes — rule decides":
            disagreement_count += 1

    return {
        "total": len(records),
        "severity_counts": severity_counts,
        "incident_counts": incident_counts,
        "disagreement_count": disagreement_count,
        "recent": records[:recent_limit],
    }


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
