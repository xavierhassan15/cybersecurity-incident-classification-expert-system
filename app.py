"""Streamlit dashboard for Topic 20.

Run:  streamlit run app.py
If model.pkl is missing (you have not run train_model.py yet),
the app still works — it uses the expert-system rules only and says so.
"""
import joblib
import pandas as pd
import streamlit as st

from expert_system import DEMO_LOGS, classify_by_rules

st.set_page_config(page_title="Incident Classifier — Topic 20", layout="centered")
st.title("Intelligent Cybersecurity Incident Classification")
st.write("Paste a network log, or try a demo. The model classifies it, "
         "the expert system explains it and decides the response.")

try:
    model = joblib.load("model.pkl")
except Exception:
    model = None
    st.info("Model not trained yet — showing rules only. "
            "Run `python train_model.py` once to add the model.")

# Demo buttons fill the form below.
demo = st.selectbox("Try a demo log:", ["— choose —"] + list(DEMO_LOGS))
values = DEMO_LOGS[demo] if demo in DEMO_LOGS else {
    "duration": 0, "src_bytes": 0, "dst_bytes": 0, "num_failed_logins": 0,
    "logged_in": 0, "root_shell": 0, "count": 0, "srv_count": 0,
    "serror_rate": 0.0, "diff_srv_rate": 0.0}

with st.form("log_form"):
    c1, c2 = st.columns(2)
    with c1:
        failed = st.number_input("Failed logins", 0, 100, values["num_failed_logins"])
        count = st.number_input("Connections (count)", 0, 500, values["count"])
        serror = st.slider("Failed-connection rate", 0.0, 1.0, float(values["serror_rate"]))
        logged_in = st.selectbox("Logged in?", [0, 1], index=values["logged_in"])
        root_shell = st.selectbox("Root shell gained?", [0, 1], index=values["root_shell"])
    with c2:
        duration = st.number_input("Duration (seconds)", 0, 100000, values["duration"])
        src_bytes = st.number_input("Bytes sent", 0, 1000000, values["src_bytes"])
        dst_bytes = st.number_input("Bytes received", 0, 1000000, values["dst_bytes"])
        srv_count = st.number_input("Same-service connections", 0, 500, values["srv_count"])
        diff_srv = st.slider("Different-service rate", 0.0, 1.0, float(values["diff_srv_rate"]))
    go = st.form_submit_button("Classify this log")

if go:
    log = {"duration": duration, "src_bytes": src_bytes, "dst_bytes": dst_bytes,
           "num_failed_logins": failed, "logged_in": logged_in,
           "root_shell": root_shell, "count": count, "srv_count": srv_count,
           "serror_rate": serror, "diff_srv_rate": diff_srv}
    incident, severity, action, why = classify_by_rules(log)

    st.subheader(f"Incident: {incident}")
    st.write(f"**Severity:** {severity}")
    st.write(f"**Why:** {why}")
    st.write(f"**Recommended action:** {action}")

    if model is not None:
        # The model needs all 41 features; fill the ones the form
        # does not ask for with 0 / typical values.
        row = {c: 0 for c in
               ["duration", "protocol_type", "service", "flag", "src_bytes",
                "dst_bytes", "land", "wrong_fragment", "urgent", "hot",
                "num_failed_logins", "logged_in", "num_compromised",
                "root_shell", "su_attempted", "num_root",
                "num_file_creations", "num_shells", "num_access_files",
                "num_outbound_cmds", "is_host_login", "is_guest_login",
                "count", "srv_count", "serror_rate", "srv_serror_rate",
                "rerror_rate", "srv_rerror_rate", "same_srv_rate",
                "diff_srv_rate", "srv_diff_host_rate", "dst_host_count",
                "dst_host_srv_count", "dst_host_same_srv_rate",
                "dst_host_diff_srv_rate", "dst_host_same_src_port_rate",
                "dst_host_srv_diff_host_rate", "dst_host_serror_rate",
                "dst_host_srv_serror_rate", "dst_host_rerror_rate",
                "dst_host_srv_rerror_rate"]}
        row.update({"protocol_type": "tcp", "service": "http", "flag": "SF",
                    "duration": duration, "src_bytes": src_bytes,
                    "dst_bytes": dst_bytes, "num_failed_logins": failed,
                    "logged_in": logged_in, "root_shell": root_shell,
                    "count": count, "srv_count": srv_count,
                    "serror_rate": serror, "diff_srv_rate": diff_srv})
        proba = model.predict_proba(pd.DataFrame([row]))[0]
        pred = model.classes_[list(proba).index(max(proba))]
        st.write(f"**Model says:** {pred} "
                 f"(confidence {max(proba):.0%})")
        if pred.lower() not in incident.lower() and incident != "Normal":
            st.write("Model and rules disagree — the rule above decides "
                     "the action, and the disagreement is worth one line "
                     "in your report.")
