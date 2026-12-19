"""Unit tests for simulation.py (cycling order, record fields, and cap behaviour)."""

import os
import sys
from types import SimpleNamespace

# Allow importing project modules from the repo root regardless of how pytest is run.
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from expert_system import DEMO_LOGS
from simulation import (
    DEMO_LOG_NAMES,
    MAX_SIMULATION_ENTRIES,
    SIMULATION_INTERVAL_SECONDS,
    SIMULATION_SOURCE,
    build_simulation_record,
    generate_simulation_batch,
    get_next_demo_log,
    has_reached_cap,
)


def test_simulation_constants_have_expected_defaults():
    """Interval must default to 3s and session cap to 50 entries."""
    assert SIMULATION_INTERVAL_SECONDS == 3
    assert MAX_SIMULATION_ENTRIES == 50
    assert SIMULATION_SOURCE == "simulation"
    assert DEMO_LOG_NAMES == list(DEMO_LOGS.keys())
    assert len(DEMO_LOG_NAMES) == 4


def test_get_next_demo_log_cycles_in_order():
    """get_next_demo_log must cycle cleanly through the 4 demo logs without mutating them."""
    expected = [
        "Normal office user",
        "Brute force attack",
        "DoS flood",
        "Port scan",
        "Normal office user",
        "Brute force attack",
    ]

    actual_names = []
    for step in range(len(expected)):
        name, log = get_next_demo_log(step)
        actual_names.append(name)
        # Mutating the returned copy must not affect DEMO_LOGS.
        log["count"] = 99999

    assert actual_names == expected
    assert DEMO_LOGS["Normal office user"]["count"] == 2


def test_build_simulation_record_fields_with_model():
    """build_simulation_record must return all required fields and flag disagreements."""
    # Fake model always predicts "Normal" with 80% confidence.
    fake_model = SimpleNamespace(
        classes_=["DoS", "Normal"],
        predict_proba=lambda features_df: [[0.20, 0.80]],
    )

    # Step 0 = Normal office user -> agrees with model ("Normal").
    normal_record = build_simulation_record(0, fake_model, timestamp="2026-12-20 03:30:00")
    assert normal_record["timestamp"] == "2026-12-20 03:30:00"
    assert normal_record["source"] == "simulation"
    assert normal_record["name"] == "Normal office user"
    assert normal_record["incident"] == "Normal"
    assert normal_record["severity"] == "Low"
    assert normal_record["model_label"] == "Normal"
    assert normal_record["confidence"] == "80%"
    assert normal_record["disagreement"] == "No"
    assert normal_record["why"] != ""
    assert normal_record["recommended_action"] != ""

    # Step 2 = DoS flood -> disagrees with model ("Normal").
    dos_record = build_simulation_record(2, fake_model, timestamp="2026-12-20 03:30:06")
    assert dos_record["name"] == "DoS flood"
    assert dos_record["incident"].startswith("DoS")
    assert dos_record["severity"] == "Critical"
    assert dos_record["disagreement"] == "Yes — rule decides"


def test_build_simulation_record_rules_only_mode():
    """When model is None, simulation records must still work cleanly in rules-only mode."""
    record = build_simulation_record(1, None)
    assert record["source"] == "simulation"
    assert record["name"] == "Brute force attack"
    assert record["incident"].startswith("R2L")
    assert record["severity"] == "High"
    assert record["model_label"] == "Rules only"
    assert record["confidence"] == "N/A"
    assert record["disagreement"] == "N/A"
    assert record["timestamp"] != ""


def test_cap_behaviour_stops_at_max_entries():
    """has_reached_cap and generate_simulation_batch must enforce the session cap."""
    assert has_reached_cap(0) is False
    assert has_reached_cap(MAX_SIMULATION_ENTRIES - 1) is False
    assert has_reached_cap(MAX_SIMULATION_ENTRIES) is True
    assert has_reached_cap(MAX_SIMULATION_ENTRIES + 5) is True

    # Asking for more than the cap must stop cleanly at max_entries.
    capped_records = generate_simulation_batch(60, None, max_entries=MAX_SIMULATION_ENTRIES)
    assert len(capped_records) == MAX_SIMULATION_ENTRIES
    assert capped_records[0]["name"] == "Normal office user"
    assert capped_records[4]["name"] == "Normal office user"
