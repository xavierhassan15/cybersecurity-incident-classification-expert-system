"""Unit tests for validation.py (single log dict and CSV DataFrame checks)."""

import io
import os
import sys

import pandas as pd

# Allow importing project modules from the repo root regardless of how tests are invoked.
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from expert_system import DEMO_LOGS
from validation import MAX_CSV_ROWS, read_csv_safely, validate_csv_dataframe, validate_log


def test_valid_demo_logs_pass_validation():
    """All 4 starter demo logs must pass single-log validation."""
    for name, log in DEMO_LOGS.items():
        is_valid, errors = validate_log(log)
        assert is_valid is True, f"{name} failed unexpectedly: {errors}"
        assert errors == []


def test_missing_required_field_fails():
    """Missing a required field must fail with a clear error naming that field."""
    bad_log = dict(DEMO_LOGS["Normal office user"])
    del bad_log["count"]

    is_valid, errors = validate_log(bad_log)
    assert is_valid is False
    assert any("count" in err for err in errors)


def test_non_numeric_value_fails():
    """Text, None, booleans, and NaN must be rejected as non-numeric."""
    for bad_value in ("abc", None, True, float("nan")):
        bad_log = dict(DEMO_LOGS["Normal office user"])
        bad_log["src_bytes"] = bad_value

        is_valid, errors = validate_log(bad_log)
        assert is_valid is False
        assert any("src_bytes" in err for err in errors)


def test_negative_count_fails():
    """Negative values for counts/bytes/duration must fail."""
    bad_log = dict(DEMO_LOGS["Normal office user"])
    bad_log["count"] = -5

    is_valid, errors = validate_log(bad_log)
    assert is_valid is False
    assert any("count" in err and "0 or greater" in err for err in errors)


def test_out_of_range_rate_fails():
    """Rates below 0 or above 1 must fail."""
    for bad_rate in (-0.1, 1.5):
        bad_log = dict(DEMO_LOGS["Normal office user"])
        bad_log["serror_rate"] = bad_rate

        is_valid, errors = validate_log(bad_log)
        assert is_valid is False
        assert any("serror_rate" in err and "between 0 and 1" in err for err in errors)


def test_invalid_binary_flag_fails():
    """logged_in and root_shell must only accept 0 or 1."""
    bad_log = dict(DEMO_LOGS["Normal office user"])
    bad_log["logged_in"] = 2
    bad_log["root_shell"] = 0.5

    is_valid, errors = validate_log(bad_log)
    assert is_valid is False
    assert any("logged_in" in err and "0 or 1" in err for err in errors)
    assert any("root_shell" in err and "0 or 1" in err for err in errors)


def test_sample_logs_csv_is_valid():
    """The starter sample_logs.csv file must pass CSV validation."""
    csv_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_logs.csv")
    df = pd.read_csv(csv_path)

    is_valid, errors = validate_csv_dataframe(df)
    assert is_valid is True
    assert errors == []


def test_csv_empty_dataframe_fails():
    """An empty CSV DataFrame must fail with a clear error."""
    empty_df = pd.DataFrame()
    is_valid, errors = validate_csv_dataframe(empty_df)
    assert is_valid is False
    assert any("empty" in err.lower() for err in errors)


def test_csv_missing_column_fails():
    """A CSV missing a required column must report the missing column name."""
    csv_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_logs.csv")
    df = pd.read_csv(csv_path).drop(columns=["count"])

    is_valid, errors = validate_csv_dataframe(df)
    assert is_valid is False
    assert "CSV is missing column: count" in errors


def test_csv_over_row_cap_fails():
    """A CSV with more than MAX_CSV_ROWS rows must be rejected."""
    csv_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_logs.csv")
    base_df = pd.read_csv(csv_path)
    # Build a 1,001-row DataFrame to verify the default 1,000-row cap.
    big_df = pd.concat([base_df] * 251, ignore_index=True).iloc[: MAX_CSV_ROWS + 1]

    is_valid, errors = validate_csv_dataframe(big_df)
    assert is_valid is False
    assert any(str(MAX_CSV_ROWS) in err for err in errors)


def test_csv_bad_cell_reports_row_and_field():
    """A non-numeric or out-of-range CSV cell must report the row number and field."""
    csv_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_logs.csv")
    df = pd.read_csv(csv_path)
    df["count"] = df["count"].astype(object)
    df.loc[1, "count"] = "not_a_number"

    is_valid, errors = validate_csv_dataframe(df)
    assert is_valid is False
    assert any("Row 2" in err and "count" in err for err in errors)


def test_read_csv_safely_rejects_empty_file():
    """An empty uploaded CSV file must return a plain-English error, not a traceback."""
    empty_file = io.StringIO("")
    df, error = read_csv_safely(empty_file)
    assert df is None
    assert error is not None
    assert "empty" in error.lower()


def test_read_csv_safely_rejects_non_csv_extension():
    """A non-.csv filename must be rejected clearly."""
    fake_file = io.StringIO("a,b\n1,2\n")
    fake_file.name = "notes.txt"
    df, error = read_csv_safely(fake_file)
    assert df is None
    assert error is not None
    assert ".csv" in error.lower()


def test_read_csv_safely_stops_reading_past_max_rows():
    """read_csv_safely must stop at max_rows + 1 so huge CSVs do not fill memory."""
    header = "name,duration,src_bytes,dst_bytes,num_failed_logins,logged_in,root_shell,count,srv_count,serror_rate,diff_srv_rate\n"
    row = "Log,0,0,0,0,0,0,1,1,0.0,0.0\n"
    big_csv = io.StringIO(header + row * 25)

    df, error = read_csv_safely(big_csv, max_rows=5)
    assert error is None
    assert len(df) == 6

    is_valid, errors = validate_csv_dataframe(df, max_rows=5)
    assert is_valid is False
    assert any("5" in err for err in errors)
