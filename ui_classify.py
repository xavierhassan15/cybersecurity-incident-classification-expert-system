"""Streamlit Classify Single Log tab for Topic 20.

Renders the demo-log selector, 10-field manual form with plain-English help
tooltips, validation checks, expert-system + ML classification output,
bidirectional disagreement warning, and guarded SQLite history saving.
"""

import streamlit as st

from classifier import models_disagree, predict_one
from expert_system import DEMO_LOGS, classify_by_rules
from history import DEFAULT_DB_PATH, add_record
from ui_dashboard import render_severity_badge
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

# Shown once beside ML output so users understand why rules take priority.
MODEL_TRUST_NOTE = (
    "The form/CSV supplies 10 of the model's 41 features, so the model sees a "
    "partial picture. The expert-system rule decides the action."
)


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


def _render_classify_result(result):
    """Display the latest single-log classification stored in session_state."""
    if result is None:
        return

    st.subheader("Classification Result")
    st.write(f"**Incident:** {result['incident']}")
    render_severity_badge(result["severity"])
    st.write(f"**Why:** {result['why']}")
    st.write(f"**Recommended action:** {result['recommended_action']}")

    if result["model_used"]:
        if result["model_failed"]:
            st.warning(
                "Model prediction failed for this input — showing rules result only."
            )
        else:
            st.write(
                f"**Model says:** {result['model_label']} "
                f"(confidence {result['confidence']})"
            )
            st.caption(MODEL_TRUST_NOTE)
            if result["disagreement"] == "Yes — rule decides":
                st.warning(
                    "Model and rules disagree — the rule above decides the action, "
                    "and this disagreement is shown here so an analyst can review it."
                )

    if result["history_warning"]:
        st.warning(result["history_warning"])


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
            st.session_state["last_classify_result"] = None
            for error in errors:
                st.error(error)
            return

        incident, severity, action, why = classify_by_rules(log)

        model_text = "Rules only"
        confidence_text = "N/A"
        disagreement_text = "N/A"
        model_failed = False

        if model is not None:
            pred, confidence = predict_one(model, log)
            if pred is not None:
                model_text = pred
                confidence_text = f"{confidence:.0%}"
                # Flag disagreement in BOTH directions (including rules=Normal, model=attack).
                if models_disagree(incident, pred):
                    disagreement_text = "Yes — rule decides"
                else:
                    disagreement_text = "No"
            else:
                model_failed = True

        # Save to SQLite history once; never let a storage error break classification.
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
        history_warning = ""
        try:
            add_record(record, db_path=db_path)
        except Exception:
            history_warning = (
                "Classification succeeded, but could not save this record to history."
            )

        # Store result in session_state and rerun so Dashboard updates immediately.
        st.session_state["last_classify_result"] = {
            "incident": incident,
            "severity": severity,
            "why": why,
            "recommended_action": action,
            "model_used": model is not None,
            "model_failed": model_failed,
            "model_label": model_text,
            "confidence": confidence_text,
            "disagreement": disagreement_text,
            "history_warning": history_warning,
        }
        st.rerun()

    # Render the saved result after rerun (and keep it visible on screen).
    _render_classify_result(st.session_state.get("last_classify_result"))
