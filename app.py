"""Streamlit dashboard for Topic 20.

Run:  streamlit run app.py
If model.pkl is missing or unreadable, the app still works in rules-only
mode and tells the user clearly.
"""

import streamlit as st

from classifier import load_model, models_disagree, predict_one
from expert_system import DEMO_LOGS, classify_by_rules
from validation import validate_log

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


st.set_page_config(page_title="Incident Classifier — Topic 20", layout="centered")
st.title("Intelligent Cybersecurity Incident Classification")
st.write(
    "Paste a network log, or try a demo. The model classifies it, "
    "the expert system explains it and decides the response."
)

# Load the ML model once; show a clear notice if we are in rules-only mode.
model = get_model()
if model is None:
    st.info(
        "Model not loaded (model.pkl is missing or unreadable) — showing rules only. "
        "Add model.pkl in the project folder to enable ML predictions."
    )

# Make sure all form keys exist before rendering widgets.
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
    else:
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
