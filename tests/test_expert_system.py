"""Unit tests for expert_system.py (the 6 IF-THEN rules and 4 demo logs)."""

import os
import sys

# Allow importing project modules from the repo root regardless of how tests are invoked.
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from expert_system import DEMO_LOGS, classify_by_rules

VALID_SEVERITIES = {"Low", "Medium", "High", "Critical"}


def test_demo_normal_office_user():
    """Demo log 'Normal office user' must classify as Normal with Low severity."""
    incident, severity, action, why = classify_by_rules(DEMO_LOGS["Normal office user"])
    assert incident == "Normal"
    assert severity == "Low"
    assert action != ""
    assert why != ""


def test_demo_brute_force_attack():
    """Demo log 'Brute force attack' must classify as R2L with High severity."""
    incident, severity, action, why = classify_by_rules(DEMO_LOGS["Brute force attack"])
    assert incident.startswith("R2L")
    assert severity == "High"
    assert "12" in why
    assert action != ""


def test_demo_dos_flood():
    """Demo log 'DoS flood' must classify as DoS with Critical severity."""
    incident, severity, action, why = classify_by_rules(DEMO_LOGS["DoS flood"])
    assert incident.startswith("DoS")
    assert severity == "Critical"
    assert "250" in why
    assert action != ""


def test_demo_port_scan():
    """Demo log 'Port scan' must classify as Probe with Medium severity."""
    incident, severity, action, why = classify_by_rules(DEMO_LOGS["Port scan"])
    assert incident.startswith("Probe")
    assert severity == "Medium"
    assert action != ""
    assert why != ""


def test_rule_root_shell_has_highest_priority():
    """Root shell gained must trigger U2R Critical even if DoS counts are also high."""
    log = {
        "root_shell": 1,
        "count": 300,
        "serror_rate": 0.9,
        "num_failed_logins": 20,
    }
    incident, severity, action, why = classify_by_rules(log)
    assert incident.startswith("U2R")
    assert severity == "Critical"
    assert action != ""
    assert why != ""


def test_rule_suspicious_remote_login():
    """Logged in after 3+ failed attempts (under 10) must trigger R2L High."""
    log = {
        "logged_in": 1,
        "num_failed_logins": 4,
    }
    incident, severity, action, why = classify_by_rules(log)
    assert incident.startswith("R2L")
    assert severity == "High"
    assert action != ""
    assert why != ""


def test_all_demo_logs_return_valid_severity():
    """Every demo log must return a recognised severity string."""
    for name, log in DEMO_LOGS.items():
        incident, severity, action, why = classify_by_rules(log)
        assert severity in VALID_SEVERITIES, f"Unexpected severity for {name}: {severity}"
        assert isinstance(incident, str) and len(incident) > 0
        assert isinstance(action, str) and len(action) > 0
        assert isinstance(why, str) and len(why) > 0
