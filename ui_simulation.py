"""Streamlit Live Simulation tab for Topic 20.

Uses @st.fragment(run_every=SIMULATION_INTERVAL_SECONDS) so one new demo log
is classified every 3 seconds without blocking the app in a sleep loop.
Stop responds immediately, and the simulation stops itself after 50 entries.
"""

import streamlit as st

from history import DEFAULT_DB_PATH, add_record
from simulation import (
    MAX_SIMULATION_ENTRIES,
    SIMULATION_INTERVAL_SECONDS,
    build_simulation_record,
    has_reached_cap,
)
from ui_dashboard import render_severity_badge

# Number of newest simulated events shown in the compact recent-events table.
RECENT_RESULTS_LIMIT = 10

# Columns shown in the compact recent-events table.
RECENT_COLUMNS = [
    "timestamp",
    "name",
    "incident",
    "severity",
    "model_label",
    "confidence",
    "disagreement",
    "recommended_action",
]


def init_simulation_state():
    """Initialize simulation keys in session_state on first load."""
    if "sim_running" not in st.session_state:
        st.session_state["sim_running"] = False
    if "sim_step" not in st.session_state:
        st.session_state["sim_step"] = 0
    if "sim_results" not in st.session_state:
        st.session_state["sim_results"] = []
    if "sim_cap_reached" not in st.session_state:
        st.session_state["sim_cap_reached"] = False


def _render_latest_result(latest):
    """Display the most recent simulated event prominently."""
    st.subheader("Latest Simulated Event")
    st.write(f"**Incident:** {latest['incident']}")
    render_severity_badge(latest["severity"])
    st.write(f"**Time:** {latest['timestamp']}  |  **Log:** {latest['name']}")

    if latest["model_label"] == "Rules only":
        st.write("**Model says:** Rules only (model.pkl not loaded)")
    else:
        st.write(
            f"**Model says:** {latest['model_label']} "
            f"(confidence {latest['confidence']})"
        )

    if latest["disagreement"] == "Yes — rule decides":
        st.warning(
            "Model and rules disagree — the rule above decides the action, "
            "and this disagreement is shown here so an analyst can review it."
        )

    st.write(f"**Why:** {latest['why']}")
    st.write(f"**Recommended action:** {latest['recommended_action']}")


def _render_simulation_output():
    """Render either the empty state or the latest result + recent events list."""
    results = st.session_state["sim_results"]
    if not results:
        st.info(
            "Simulation is stopped — click **Start simulation** to classify one "
            f"demo log every {SIMULATION_INTERVAL_SECONDS} seconds."
        )
        return

    _render_latest_result(results[0])

    st.subheader(f"Recent Simulated Events (newest {min(len(results), RECENT_RESULTS_LIMIT)})")
    recent_rows = []
    for record in results[:RECENT_RESULTS_LIMIT]:
        row = {}
        for col in RECENT_COLUMNS:
            row[col] = record[col]
        recent_rows.append(row)

    st.dataframe(recent_rows, use_container_width=True, hide_index=True)


@st.fragment(run_every=SIMULATION_INTERVAL_SECONDS)
def _run_live_simulation_tick(model, db_path):
    """Run one simulation tick every SIMULATION_INTERVAL_SECONDS while active."""
    if not st.session_state.get("sim_running", False):
        return

    current_step = st.session_state["sim_step"]
    if has_reached_cap(current_step):
        st.session_state["sim_running"] = False
        st.session_state["sim_cap_reached"] = True
        st.rerun(scope="app")
        return

    # Build one simulated record and prepend it so index 0 is always the newest.
    record = build_simulation_record(current_step, model)
    st.session_state["sim_step"] = current_step + 1
    st.session_state["sim_results"].insert(0, record)

    # Save to SQLite history; never let a storage error stop the simulation.
    try:
        add_record(record, db_path=db_path)
    except Exception:
        st.warning("Simulated event classified, but could not save it to history.")

    # Auto-stop immediately after generating the 50th entry.
    if has_reached_cap(st.session_state["sim_step"]):
        st.session_state["sim_running"] = False
        st.session_state["sim_cap_reached"] = True
        st.rerun(scope="app")
        return

    st.caption(
        f"Running — {st.session_state['sim_step']} / {MAX_SIMULATION_ENTRIES} entries "
        f"(updates every {SIMULATION_INTERVAL_SECONDS}s)"
    )
    _render_simulation_output()


def render_simulation_tab(model, db_path=DEFAULT_DB_PATH):
    """Render the Live Simulation tab with Start/Stop controls and live stream."""
    st.subheader("Live Traffic Simulation")
    init_simulation_state()

    st.write(
        "Streams the 4 starter demo logs in order — one new classification every "
        f"{SIMULATION_INTERVAL_SECONDS} seconds (stops automatically after "
        f"{MAX_SIMULATION_ENTRIES} entries)."
    )

    is_running = st.session_state["sim_running"]

    b1, b2 = st.columns(2)
    with b1:
        if st.button("Start simulation", disabled=is_running):
            # If a previous run hit the cap, reset counters for a fresh session run.
            if has_reached_cap(st.session_state["sim_step"]):
                st.session_state["sim_step"] = 0
                st.session_state["sim_results"] = []
                st.session_state["sim_cap_reached"] = False
            st.session_state["sim_running"] = True
            st.rerun()

    with b2:
        if st.button("Stop", disabled=not is_running):
            st.session_state["sim_running"] = False
            st.rerun()

    if st.session_state["sim_running"]:
        # Mount the periodic fragment ONLY while running so stopped mode uses zero ticks.
        _run_live_simulation_tick(model, db_path)
    else:
        if st.session_state["sim_cap_reached"]:
            st.info(
                f"Simulation stopped automatically after reaching the cap of "
                f"{MAX_SIMULATION_ENTRIES} entries. Click **Start simulation** to run again."
            )
        elif st.session_state["sim_step"] > 0:
            st.caption(
                f"Stopped — {st.session_state['sim_step']} / {MAX_SIMULATION_ENTRIES} "
                "entries generated this session."
            )
        _render_simulation_output()
