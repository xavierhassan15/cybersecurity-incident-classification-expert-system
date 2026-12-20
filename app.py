"""Streamlit dashboard entry point for Topic 20.

Run:  streamlit run app.py
Loads the ML model once, initializes SQLite history safely, and displays
the 6 dashboard tabs in order: Dashboard, Classify Single Log, Upload CSV,
Live Simulation, History, and Model Evaluation.
"""

import streamlit as st

from classifier import load_model
from history import init_db
from ui_classify import render_classify_tab
from ui_csv import render_csv_tab
from ui_dashboard import render_dashboard_tab
from ui_evaluation import render_evaluation_tab
from ui_history import render_history_tab
from ui_simulation import render_simulation_tab


@st.cache_resource
def get_model():
    """Load model.pkl once and keep it cached across Streamlit reruns."""
    return load_model()


st.set_page_config(page_title="Incident Classifier — Topic 20", layout="centered")
st.title("Intelligent Cybersecurity Incident Classification")
st.caption(
    "SOC-style dashboard pairing a Random Forest model with explainable IF-THEN "
    "rules that decide severity and recommend an action."
)

# Make sure the local history database exists; never crash the app if storage fails.
try:
    init_db()
except Exception:
    st.warning("Could not initialize local history storage — classification still works.")

# Load the ML model once; show a clear notice if we are in rules-only mode.
loaded_model = get_model()
if loaded_model is None:
    st.info(
        "Model not loaded (model.pkl is missing or unreadable) — showing rules only. "
        "Add model.pkl in the project folder to enable ML predictions."
    )

tab_home, tab_single, tab_csv, tab_sim, tab_history, tab_eval = st.tabs(
    [
        "Dashboard",
        "Classify Single Log",
        "Upload CSV",
        "Live Simulation",
        "History",
        "Model Evaluation",
    ]
)
with tab_home:
    render_dashboard_tab()
with tab_single:
    render_classify_tab(loaded_model)
with tab_csv:
    render_csv_tab(loaded_model)
with tab_sim:
    render_simulation_tab(loaded_model)
with tab_history:
    render_history_tab()
with tab_eval:
    render_evaluation_tab()
