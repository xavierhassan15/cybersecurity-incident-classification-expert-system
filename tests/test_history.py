"""Unit tests for history.py using temporary SQLite database files."""

import csv
import io
import os
import sys

# Allow importing project modules from the repo root regardless of how pytest is run.
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from history import (
    HISTORY_COLUMNS,
    add_record,
    add_records,
    clear_history,
    count_records,
    export_csv,
    get_summary_stats,
    init_db,
    list_records,
)


def _sample_record(name, source="form", incident="Normal", severity="Low"):
    """Build one complete sample history record dict for tests."""
    return {
        "source": source,
        "name": name,
        "incident": incident,
        "severity": severity,
        "model_label": "Normal",
        "confidence": "88%",
        "disagreement": "No",
        "recommended_action": "No action — just keep the log for records.",
    }


def test_init_db_starts_empty(tmp_path):
    """A freshly initialized database must have zero records."""
    db_path = str(tmp_path / "test_history.db")
    init_db(db_path)

    assert count_records(db_path=db_path) == 0
    assert list_records(db_path=db_path) == []


def test_add_record_and_list_newest_first_with_limit(tmp_path):
    """Records must come back newest first and respect the LIMIT parameter."""
    db_path = str(tmp_path / "test_history.db")
    init_db(db_path)

    add_record(_sample_record("First log", source="form"), db_path=db_path)
    add_record(
        _sample_record("Second log", source="csv", incident="DoS — Denial of Service flood", severity="Critical"),
        db_path=db_path,
    )
    add_record(
        _sample_record("Third log", source="simulation", incident="Probe — Port / service scanning", severity="Medium"),
        db_path=db_path,
    )

    assert count_records(db_path=db_path) == 3

    all_rows = list_records(limit=10, db_path=db_path)
    assert [row["name"] for row in all_rows] == ["Third log", "Second log", "First log"]
    assert all_rows[0]["source"] == "simulation"
    assert all_rows[0]["timestamp"] != ""
    assert list(all_rows[0].keys()) == HISTORY_COLUMNS

    limited_rows = list_records(limit=2, db_path=db_path)
    assert [row["name"] for row in limited_rows] == ["Third log", "Second log"]


def test_add_records_batch_insert(tmp_path):
    """add_records must save multiple rows in a single call."""
    db_path = str(tmp_path / "test_history.db")
    init_db(db_path)

    rows = [
        _sample_record("CSV row 1", source="csv"),
        _sample_record("CSV row 2", source="csv"),
    ]
    inserted = add_records(rows, db_path=db_path)

    assert inserted == 2
    assert count_records(db_path=db_path) == 2
    listed = list_records(db_path=db_path)
    assert [row["name"] for row in listed] == ["CSV row 2", "CSV row 1"]


def test_clear_history_deletes_all_rows(tmp_path):
    """clear_history must remove all stored rows from the database."""
    db_path = str(tmp_path / "test_history.db")
    init_db(db_path)
    add_record(_sample_record("DoS flood", severity="Critical"), db_path=db_path)
    assert count_records(db_path=db_path) == 1

    clear_history(db_path=db_path)

    assert count_records(db_path=db_path) == 0
    assert list_records(db_path=db_path) == []


def test_export_csv_includes_header_and_newest_first_rows(tmp_path):
    """export_csv must output the expected CSV header and rows newest first."""
    db_path = str(tmp_path / "test_history.db")
    init_db(db_path)

    # Empty history still exports a valid header row.
    empty_csv = export_csv(db_path=db_path)
    empty_reader = list(csv.DictReader(io.StringIO(empty_csv)))
    assert empty_reader == []
    assert empty_csv.strip().split("\n")[0].strip() == ",".join(HISTORY_COLUMNS)

    add_record(_sample_record("Older entry", source="form"), db_path=db_path)
    add_record(_sample_record("Newer entry", source="csv"), db_path=db_path)

    exported = export_csv(db_path=db_path)
    parsed_rows = list(csv.DictReader(io.StringIO(exported)))
    assert len(parsed_rows) == 2
    assert [row["name"] for row in parsed_rows] == ["Newer entry", "Older entry"]
    assert list(parsed_rows[0].keys()) == HISTORY_COLUMNS


def test_get_summary_stats_uses_sql_counts_and_limits_recent(tmp_path):
    """get_summary_stats must return exact totals and cap recent rows to recent_limit."""
    db_path = str(tmp_path / "summary.db")
    init_db(db_path)

    for i in range(4):
        rec = _sample_record(
            f"Event {i + 1}",
            incident="DoS — Denial of Service flood" if i % 2 == 0 else "Normal",
            severity="Critical" if i % 2 == 0 else "Low",
        )
        rec["disagreement"] = "Yes — rule decides" if i % 2 == 0 else "No"
        add_record(rec, db_path=db_path)

    stats = get_summary_stats(recent_limit=2, db_path=db_path)
    assert stats["total"] == 4
    assert stats["disagreement_count"] == 2
    assert stats["severity_counts"] == {"Critical": 2, "High": 0, "Medium": 0, "Low": 2}
    assert stats["incident_counts"]["DoS — Denial of Service flood"] == 2
    assert stats["incident_counts"]["Normal"] == 2
    assert [r["name"] for r in stats["recent"]] == ["Event 4", "Event 3"]
