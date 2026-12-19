"""Live simulation logic for Topic 20 (pure Python — no Streamlit).

Cycles through the 4 starter DEMO_LOGS in order without inventing new attack
types, builds one classification record using expert_system.py + classifier.py,
and enforces the per-session entry cap.
"""

from datetime import datetime

from classifier import models_disagree, predict_one
from expert_system import DEMO_LOGS, classify_by_rules

# Wait time between simulated log events in the UI (seconds).
SIMULATION_INTERVAL_SECONDS = 3

# Maximum number of simulated entries allowed in one session before auto-stop.
MAX_SIMULATION_ENTRIES = 50

# Source tag stored in SQLite history for simulated events.
SIMULATION_SOURCE = "simulation"

# Fixed order of the 4 demo logs (Normal -> Brute force -> DoS -> Port scan).
DEMO_LOG_NAMES = list(DEMO_LOGS.keys())


def has_reached_cap(step_count, max_entries=MAX_SIMULATION_ENTRIES):
    """Return True when the session has generated at least max_entries logs."""
    return step_count >= max_entries


def get_next_demo_log(step_index):
    """Return (name, log_dict) for step_index by cycling through DEMO_LOGS."""
    # Modulo wraps around cleanly: 0, 1, 2, 3, 0, 1, 2, 3, ...
    index = step_index % len(DEMO_LOG_NAMES)
    name = DEMO_LOG_NAMES[index]
    # Return a shallow copy so callers cannot accidentally modify DEMO_LOGS.
    return name, dict(DEMO_LOGS[name])


def build_simulation_record(step_index, model, timestamp=None):
    """Classify the demo log at step_index and return one complete result dict."""
    name, log = get_next_demo_log(step_index)
    incident, severity, action, why = classify_by_rules(log)

    if model is None:
        model_label = "Rules only"
        confidence_text = "N/A"
        disagreement_text = "N/A"
    else:
        pred, confidence = predict_one(model, log)
        model_label = pred
        confidence_text = f"{confidence:.0%}"
        if models_disagree(incident, pred):
            disagreement_text = "Yes — rule decides"
        else:
            disagreement_text = "No"

    time_text = timestamp
    if not time_text:
        time_text = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    return {
        "timestamp": time_text,
        "source": SIMULATION_SOURCE,
        "name": name,
        "incident": incident,
        "severity": severity,
        "model_label": model_label,
        "confidence": confidence_text,
        "disagreement": disagreement_text,
        "why": why,
        "recommended_action": action,
    }


def generate_simulation_batch(count, model, max_entries=MAX_SIMULATION_ENTRIES):
    """Generate up to min(count, max_entries) simulated records in cycling order."""
    records = []
    limit = min(max(0, int(count)), int(max_entries))

    for step_index in range(limit):
        records.append(build_simulation_record(step_index, model))

    return records
