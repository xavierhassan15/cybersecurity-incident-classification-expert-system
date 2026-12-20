"""Unit tests for ui_dashboard.py (real history aggregation for the Dashboard tab)."""

import os
import sys

# Allow importing project modules from the repo root regardless of how pytest is run.
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from history import add_record, init_db
from ui_dashboard import RECENT_INCIDENTS_LIMIT, summarize_history


def _record(name, incident, severity, disagreement="No", source="form"):
    """Build one history record dict for dashboard summary tests."""
    return {
        "source": source,
        "name": name,
        "incident": incident,
        "severity": severity,
        "model_label": "Normal",
        "confidence": "80%",
        "disagreement": disagreement,
        "recommended_action": "Review alert.",
    }


def test_summarize_history_empty_db(tmp_path):
    """An empty history DB must report zero totals and empty recent list (no fake stats)."""
    db_path = str(tmp_path / "empty.db")
    init_db(db_path)

    summary = summarize_history(db_path=db_path)

    assert summary["total"] == 0
    assert summary["disagreement_count"] == 0
    assert summary["severity_counts"] == {
        "Critical": 0,
        "High": 0,
        "Medium": 0,
        "Low": 0,
    }
    assert summary["incident_counts"] == {}
    assert summary["recent"] == []


def test_summarize_history_counts_and_five_most_recent(tmp_path):
    """Dashboard summary must compute exact counts and return only the 5 newest rows."""
    db_path = str(tmp_path / "filled.db")
    init_db(db_path)

    sample_rows = [
        _record("Log 1", "Normal", "Low", disagreement="No"),
        _record("Log 2", "DoS — Denial of Service flood", "Critical", disagreement="Yes — rule decides"),
        _record("Log 3", "R2L — Brute Force login attack", "High", disagreement="Yes — rule decides"),
        _record("Log 4", "Probe — Port / service scanning", "Medium", disagreement="Yes — rule decides"),
        _record("Log 5", "DoS — Denial of Service flood", "Critical", disagreement="No"),
        _record("Log 6", "Normal", "Low", disagreement="No", source="simulation"),
    ]
    for row in sample_rows:
        add_record(row, db_path=db_path)

    summary = summarize_history(db_path=db_path)

    assert summary["total"] == 6
    assert summary["disagreement_count"] == 3
    assert summary["severity_counts"] == {
        "Critical": 2,
        "High": 1,
        "Medium": 1,
        "Low": 2,
    }
    assert summary["incident_counts"]["DoS — Denial of Service flood"] == 2
    assert summary["incident_counts"]["Normal"] == 2
    assert summary["incident_counts"]["R2L — Brute Force login attack"] == 1
    assert summary["incident_counts"]["Probe — Port / service scanning"] == 1

    # Only the 5 newest records should appear in recent, newest first.
    assert len(summary["recent"]) == RECENT_INCIDENTS_LIMIT
    assert [r["name"] for r in summary["recent"]] == [
        "Log 6",
        "Log 5",
        "Log 4",
        "Log 3",
        "Log 2",
    ]
