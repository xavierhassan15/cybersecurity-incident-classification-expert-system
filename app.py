"""Streamlit dashboard for Topic 20.

Run:  streamlit run app.py
If model.pkl is missing or unreadable, the app still works in rules-only
mode and tells the user clearly.
"""

import streamlit as st

from classifier import classify_csv_rows, load_model, models_disagree, predict_one
from expert_system import DEMO_LOGS, classify_by_rules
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

# Limit how many CSV result rows are rendered on screen at once (download exports all).
MAX_DISPLAY_ROWS = 200

# Fixed severity order for the CSV summary table.
SEVERITY_ORDER = ["Critical", "High", "Medium", "Low"]


@st.cache_resource
def get_model():
    """Load model.pkl once and keep it cached across Streamlit reruns."""
    return load_model()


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


def render_single_log_tab(model):
    """Render the single-log classification form and result view."""
    init_form_state()

    # Demo selectbox refreshes every form field via on_change callback, even after manual edits.
    st.selectbox(
        "Try a demo log:",
        [DEMO_PLACEHOLDER] + list(DEMO_LOGS),
        key="demo_choice",
        on_change=apply_demo_log,
    )

    with st.form("log_form"):
        c1, c2 = st.columns(2)
        with c1:
            failed = st.number_input(
                "Failed logins", min_value=0, max_value=100, key="form_num_failed_logins"
            )
            count = st.number_input(
                "Connections (count)", min_value=0, max_value=500, key="form_count"
            )
            serror = st.slider(
                "Failed-connection rate", min_value=0.0, max_value=1.0, key="form_serror_rate"
            )
            logged_in = st.selectbox("Logged in?", [0, 1], key="form_logged_in")
            root_shell = st.selectbox("Root shell gained?", [0, 1], key="form_root_shell")
        with c2:
            duration = st.number_input(
                "Duration (seconds)", min_value=0, max_value=100000, key="form_duration"
            )
            src_bytes = st.number_input(
                "Bytes sent", min_value=0, max_value=1000000, key="form_src_bytes"
            )
            dst_bytes = st.number_input(
                "Bytes received", min_value=0, max_value=1000000, key="form_dst_bytes"
            )
            srv_count = st.number_input(
                "Same-service connections", min_value=0, max_value=500, key="form_srv_count"
            )
            diff_srv = st.slider(
                "Different-service rate", min_value=0.0, max_value=1.0, key="form_diff_srv_rate"
            )
        go = st.form_submit_button("Classify this log")

    if go:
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

        st.subheader(f"Incident: {incident}")
        st.write(f"**Severity:** {severity}")
        st.write(f"**Why:** {why}")
        st.write(f"**Recommended action:** {action}")

        if model is not None:
            pred, confidence = predict_one(model, log)
            st.write(f"**Model says:** {pred} (confidence {confidence:.0%})")

            # Show disagreement in BOTH directions (including rules=Normal, model=attack).
            if models_disagree(incident, pred):
                st.warning(
                    "Model and rules disagree — the rule above decides the action, "
                    "and this disagreement is shown here so an analyst can review it."
                )


def render_csv_upload_tab(model):
    """Render the CSV upload, batch classification summary, table, and export."""
    st.write(
        f"Upload a `.csv` file (up to {MAX_CSV_ROWS:,} rows) to classify multiple logs at once."
    )
    st.caption("Required columns: " + ", ".join(REQUIRED_CSV_COLUMNS))

    uploaded_file = st.file_uploader("Upload CSV log file", type=["csv"])
    if uploaded_file is None:
        st.info(
            "No file uploaded yet — choose a `.csv` file (for example, `sample_logs.csv`) "
            "to classify logs in batch."
        )
        return

    # Step 1: read the CSV safely without exposing tracebacks.
    raw_df, read_error = read_csv_safely(uploaded_file)
    if read_error is not None:
        st.error(read_error)
        return

    # Step 2: validate columns, numeric types, ranges, and row cap.
    is_valid, errors = validate_csv_dataframe(raw_df)
    if not is_valid:
        for error in errors:
            st.error(error)
        return

    # Step 3: classify every row with rules + one vectorised batch model call.
    results_df = classify_csv_rows(raw_df, model)

    total_rows = len(results_df)
    disagreement_count = int((results_df["disagreement"] == "Yes — rule decides").sum())

    m1, m2 = st.columns(2)
    m1.metric("Logs classified", total_rows)
    m2.metric("Model / rule disagreements", disagreement_count)

    # Step 4: show summary counts by incident and by severity.
    s1, s2 = st.columns(2)
    with s1:
        st.subheader("By Incident")
        incident_counts = results_df["incident"].value_counts().reset_index()
        incident_counts.columns = ["Incident", "Count"]
        st.dataframe(incident_counts, use_container_width=True, hide_index=True)

    with s2:
        st.subheader("By Severity")
        severity_rows = []
        for level in SEVERITY_ORDER:
            level_count = int((results_df["severity"] == level).sum())
            severity_rows.append({"Severity": level, "Count": level_count})
        st.dataframe(severity_rows, use_container_width=True, hide_index=True)

    # Step 5: show plain-text results table (capped on screen for large files).
    st.subheader("Classification Results")
    if total_rows > MAX_DISPLAY_ROWS:
        st.info(
            f"Showing the first {MAX_DISPLAY_ROWS} of {total_rows} rows below. "
            "Use the download button to get all rows."
        )

    # st.dataframe displays all strings (including user-supplied 'name') as plain text.
    st.dataframe(
        results_df.head(MAX_DISPLAY_ROWS),
        use_container_width=True,
        hide_index=True,
    )

    # Step 6: offer full results as a downloadable CSV.
    csv_bytes = results_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download results as CSV",
        data=csv_bytes,
        file_name="classification_results.csv",
        mime="text/csv",
    )


st.set_page_config(page_title="Incident Classifier — Topic 20", layout="centered")
st.title("Intelligent Cybersecurity Incident Classification")
st.write(
    "Paste a network log, try a demo, or upload a CSV file. The model classifies it, "
    "the expert system explains it and decides the response."
)

# Load the ML model once; show a clear notice if we are in rules-only mode.
loaded_model = get_model()
if loaded_model is None:
    st.info(
        "Model not loaded (model.pkl is missing or unreadable) — showing rules only. "
        "Add model.pkl in the project folder to enable ML predictions."
    )

tab_single, tab_csv = st.tabs(["Classify Single Log", "Upload CSV"])
with tab_single:
    render_single_log_tab(loaded_model)
with tab_csv:
    render_csv_upload_tab(loaded_model)
