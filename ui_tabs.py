"""Streamlit tab renderers for Topic 20.

Keeps app.py thin by grouping the UI for each tab here:
- render_classify_tab: single-log form + demo dropdown
- render_csv_tab: batch CSV upload, summaries, table, and export
- render_history_tab: newest-first SQLite history, export, and confirmed clear
"""

import streamlit as st

from classifier import classify_csv_rows, models_disagree, predict_one
from expert_system import DEMO_LOGS, classify_by_rules
from history import (
    DEFAULT_DB_PATH,
    add_record,
    add_records,
    clear_history,
    count_records,
    export_csv,
    list_records,
)
from ui_dashboard import render_severity_badge
from validation import (
    MAX_CSV_ROWS,
    REQUIRED_CSV_COLUMNS,
    read_csv_safely,
    validate_csv_dataframe,
    validate_log,
)

# Default zero values used before a demo log is selected.
DEFAULT_LOG = {
    "duration": 0,
    "src_bytes": 0,
    "dst_bytes": 0,
    "num_failed_logins": 0,
    "logged_in": 0,
    "root_shell": 0,
    "count": 0,
    "srv_count": 0,
    "serror_rate": 0.0,
    "diff_srv_rate": 0.0,
}

# Placeholder label shown in the demo dropdown before a demo is chosen.
DEMO_PLACEHOLDER = "— choose —"

# Rate fields use floats (for sliders); all other form fields use integers.
RATE_FIELDS = ("serror_rate", "diff_srv_rate")

# Display caps keep the UI fast while download buttons export all rows.
MAX_DISPLAY_ROWS = 200
HISTORY_DISPLAY_LIMIT = 200

# Fixed severity order for the CSV summary table.
SEVERITY_ORDER = ["Critical", "High", "Medium", "Low"]


def init_form_state():
    """Initialize all 10 form widget keys in session_state on first load."""
    for field, default_value in DEFAULT_LOG.items():
        key = f"form_{field}"
        if key not in st.session_state:
            st.session_state[key] = default_value


def apply_demo_log():
    """Copy the chosen demo log into session_state so every form field updates."""
    chosen = st.session_state["demo_choice"]
    source = DEMO_LOGS[chosen] if chosen in DEMO_LOGS else DEFAULT_LOG

    for field, value in source.items():
        key = f"form_{field}"
        if field in RATE_FIELDS:
            st.session_state[key] = float(value)
        else:
            st.session_state[key] = int(value)


def render_classify_tab(model, db_path=DEFAULT_DB_PATH):
    """Render the single-log classification form, result view, and history save."""
    st.subheader("Classify a Network Log")
    init_form_state()

    # Demo selectbox refreshes every form field via on_change, even after manual edits.
    st.selectbox(
        "Try a demo log:",
        [DEMO_PLACEHOLDER] + list(DEMO_LOGS),
        key="demo_choice",
        on_change=apply_demo_log,
        help="Pick a preset demo log to fill all 10 fields automatically.",
    )

    with st.form("log_form"):
        c1, c2 = st.columns(2)
        with c1:
            failed = st.number_input(
                "Failed logins",
                min_value=0,
                max_value=100,
                key="form_num_failed_logins",
                help="Failed login attempts in this session (10+ triggers Brute Force rule).",
            )
            count = st.number_input(
                "Connections (count)",
                min_value=0,
                max_value=500,
                key="form_count",
                help="Connections to the same host in the last 2 seconds.",
            )
            serror = st.slider(
                "Failed-connection rate",
                min_value=0.0,
                max_value=1.0,
                key="form_serror_rate",
                help="Share of connections with SYN errors (0.0 = none, 1.0 = all failing).",
            )
            logged_in = st.selectbox(
                "Logged in?",
                [0, 1],
                key="form_logged_in",
                help="1 if login succeeded, 0 if not.",
            )
            root_shell = st.selectbox(
                "Root shell gained?",
                [0, 1],
                key="form_root_shell",
                help="1 if admin/root shell access was gained (Critical U2R rule), 0 otherwise.",
            )
        with c2:
            duration = st.number_input(
                "Duration (seconds)",
                min_value=0,
                max_value=100000,
                key="form_duration",
                help="Length of the connection in seconds.",
            )
            src_bytes = st.number_input(
                "Bytes sent",
                min_value=0,
                max_value=1000000,
                key="form_src_bytes",
                help="Data bytes sent from source to destination (src_bytes).",
            )
            dst_bytes = st.number_input(
                "Bytes received",
                min_value=0,
                max_value=1000000,
                key="form_dst_bytes",
                help="Data bytes returned from destination to source (dst_bytes).",
            )
            srv_count = st.number_input(
                "Same-service connections",
                min_value=0,
                max_value=500,
                key="form_srv_count",
                help="Connections to the same service in the last 2 seconds (srv_count).",
            )
            diff_srv = st.slider(
                "Different-service rate",
                min_value=0.0,
                max_value=1.0,
                key="form_diff_srv_rate",
                help="Share of connections targeting different services (high values indicate scanning).",
            )
        go = st.form_submit_button("Classify this log")

    if not go:
        return

    log = {
        "duration": duration,
        "src_bytes": src_bytes,
        "dst_bytes": dst_bytes,
        "num_failed_logins": failed,
        "logged_in": logged_in,
        "root_shell": root_shell,
        "count": count,
        "srv_count": srv_count,
        "serror_rate": serror,
        "diff_srv_rate": diff_srv,
    }

    is_valid, errors = validate_log(log)
    if not is_valid:
        for error in errors:
            st.error(error)
        return

    incident, severity, action, why = classify_by_rules(log)

    st.subheader("Classification Result")
    st.write(f"**Incident:** {incident}")
    render_severity_badge(severity)
    st.write(f"**Why:** {why}")
    st.write(f"**Recommended action:** {action}")

    model_text = "Rules only"
    confidence_text = "N/A"
    disagreement_text = "N/A"

    if model is not None:
        pred, confidence = predict_one(model, log)
        model_text = pred
        confidence_text = f"{confidence:.0%}"
        st.write(f"**Model says:** {pred} (confidence {confidence_text})")

        # Show disagreement in BOTH directions (including rules=Normal, model=attack).
        if models_disagree(incident, pred):
            disagreement_text = "Yes — rule decides"
            st.warning(
                "Model and rules disagree — the rule above decides the action, "
                "and this disagreement is shown here so an analyst can review it."
            )
        else:
            disagreement_text = "No"

    # Save to SQLite history; never let a storage error break classification.
    chosen_demo = st.session_state.get("demo_choice", DEMO_PLACEHOLDER)
    log_name = chosen_demo if chosen_demo in DEMO_LOGS else "Manual log"
    record = {
        "source": "form",
        "name": log_name,
        "incident": incident,
        "severity": severity,
        "model_label": model_text,
        "confidence": confidence_text,
        "disagreement": disagreement_text,
        "recommended_action": action,
    }
    try:
        add_record(record, db_path=db_path)
    except Exception:
        st.warning("Classification succeeded, but could not save this record to history.")


def render_csv_tab(model, db_path=DEFAULT_DB_PATH):
    """Render the CSV upload, batch classification summary, table, export, and history save."""
    st.subheader("Batch CSV Upload")
    st.write(
        f"Upload a `.csv` file (up to {MAX_CSV_ROWS:,} rows) to classify multiple logs at once."
    )
    st.caption("Required columns: " + ", ".join(REQUIRED_CSV_COLUMNS))

    uploaded_file = st.file_uploader("Upload CSV log file", type=["csv"])
    if uploaded_file is None:
        st.session_state["last_saved_csv_id"] = None
        st.info(
            "No file uploaded yet — choose a `.csv` file (for example, `sample_logs.csv`) "
            "to classify logs in batch."
        )
        return

    raw_df, read_error = read_csv_safely(uploaded_file)
    if read_error is not None:
        st.error(read_error)
        return

    is_valid, errors = validate_csv_dataframe(raw_df)
    if not is_valid:
        for error in errors:
            st.error(error)
        return

    results_df = classify_csv_rows(raw_df, model)

    # Save each uploaded CSV once (avoid duplicate inserts on Streamlit widget reruns).
    upload_id = getattr(uploaded_file, "file_id", f"{uploaded_file.name}:{uploaded_file.size}")
    if st.session_state.get("last_saved_csv_id") != upload_id:
        history_rows = []
        for row in results_df.to_dict(orient="records"):
            row["source"] = "csv"
            history_rows.append(row)
        try:
            add_records(history_rows, db_path=db_path)
            st.session_state["last_saved_csv_id"] = upload_id
        except Exception:
            st.warning("CSV classified successfully, but could not save rows to history.")

    total_rows = len(results_df)
    disagreement_count = int((results_df["disagreement"] == "Yes — rule decides").sum())

    m1, m2 = st.columns(2)
    m1.metric("Logs classified", total_rows)
    m2.metric("Model / rule disagreements", disagreement_count)

    s1, s2 = st.columns(2)
    with s1:
        st.subheader("By Incident")
        incident_counts = results_df["incident"].value_counts().reset_index()
        incident_counts.columns = ["Incident", "Count"]
        st.dataframe(incident_counts, use_container_width=True, hide_index=True)

    with s2:
        st.subheader("By Severity")
        severity_rows = [
            {"Severity": level, "Count": int((results_df["severity"] == level).sum())}
            for level in SEVERITY_ORDER
        ]
        st.dataframe(severity_rows, use_container_width=True, hide_index=True)

    st.subheader("Classification Results")
    if total_rows > MAX_DISPLAY_ROWS:
        st.info(
            f"Showing the first {MAX_DISPLAY_ROWS} of {total_rows} rows below. "
            "Use the download button to get all rows."
        )

    # st.dataframe displays all strings (including user-supplied 'name') as plain text.
    st.dataframe(results_df.head(MAX_DISPLAY_ROWS), use_container_width=True, hide_index=True)

    csv_bytes = results_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download results as CSV",
        data=csv_bytes,
        file_name="classification_results.csv",
        mime="text/csv",
    )


def render_history_tab(db_path=DEFAULT_DB_PATH):
    """Render saved SQLite history (newest first), CSV download, and confirmed clear."""
    st.subheader("Incident History")
    try:
        total_count = count_records(db_path=db_path)
        records = list_records(limit=HISTORY_DISPLAY_LIMIT, db_path=db_path)
    except Exception:
        st.warning("Could not read saved history from the local database.")
        return

    if total_count == 0:
        st.session_state["confirm_clear_history"] = False
        st.info("No history yet — classify a log or upload a CSV first.")
        return

    st.write(f"**Saved records:** {total_count}")
    if total_count > HISTORY_DISPLAY_LIMIT:
        st.info(
            f"Showing the newest {HISTORY_DISPLAY_LIMIT} of {total_count} records. "
            "Download the CSV below to view all records."
        )

    # Plain-text display, newest first.
    st.dataframe(records, use_container_width=True, hide_index=True)

    b1, b2 = st.columns(2)
    with b1:
        try:
            history_csv = export_csv(db_path=db_path).encode("utf-8")
            st.download_button(
                label="Download history as CSV",
                data=history_csv,
                file_name="incident_history.csv",
                mime="text/csv",
            )
        except Exception:
            st.warning("Could not prepare history CSV for download.")

    with b2:
        if st.button("Clear history"):
            st.session_state["confirm_clear_history"] = True

    # Two-step confirmation prevents accidental deletion of saved history.
    if st.session_state.get("confirm_clear_history", False):
        st.warning("Are you sure you want to delete all saved history? This cannot be undone.")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Yes, delete all history"):
                try:
                    clear_history(db_path=db_path)
                    st.session_state["confirm_clear_history"] = False
                    st.rerun()
                except Exception:
                    st.warning("Could not clear history from the local database.")
        with c2:
            if st.button("Cancel"):
                st.session_state["confirm_clear_history"] = False
                st.rerun()
