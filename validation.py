"""Input validation for Topic 20 (pure Python — no Streamlit).

Checks single log dictionaries and uploaded CSV DataFrames for:
- required fields / columns
- numeric types (rejecting text, booleans, NaN, and infinity)
- allowed ranges (rates 0-1, counts >= 0, binary flags 0 or 1)
- CSV row cap (MAX_CSV_ROWS = 1000)

Returns plain-English error messages instead of raising tracebacks.
"""

import math

import pandas as pd

# Maximum rows accepted in a single CSV upload.
MAX_CSV_ROWS = 1000

# Stop collecting per-row CSV errors after this many so the screen stays readable.
MAX_ERRORS_TO_SHOW = 10

# The 10 numeric fields required for every log.
REQUIRED_LOG_FIELDS = [
    "duration",
    "src_bytes",
    "dst_bytes",
    "num_failed_logins",
    "logged_in",
    "root_shell",
    "count",
    "srv_count",
    "serror_rate",
    "diff_srv_rate",
]

# Required CSV columns (matches sample_logs.csv).
REQUIRED_CSV_COLUMNS = ["name"] + REQUIRED_LOG_FIELDS

# Fields grouped by allowed numeric range.
BINARY_FIELDS = ["logged_in", "root_shell"]
RATE_FIELDS = ["serror_rate", "diff_srv_rate"]
NON_NEGATIVE_FIELDS = [
    "duration",
    "src_bytes",
    "dst_bytes",
    "num_failed_logins",
    "count",
    "srv_count",
]


def _parse_number(value):
    """Convert value to float, or return None if it is not a valid real number."""
    # Reject None and booleans (in Python, isinstance(True, int) is True).
    if value is None or isinstance(value, bool):
        return None
    if type(value).__name__ == "bool_":
        return None

    try:
        number = float(value)
    except (TypeError, ValueError):
        return None

    # Reject NaN and infinity values that can appear in CSV files.
    if math.isnan(number) or math.isinf(number):
        return None

    return number


def _check_field_value(field, value):
    """Validate one field value and return an error message, or None if valid."""
    number = _parse_number(value)
    if number is None:
        return f"Field '{field}' must be a number."

    if field in BINARY_FIELDS:
        if number != 0.0 and number != 1.0:
            return f"Field '{field}' must be 0 or 1 (got {value})."

    elif field in RATE_FIELDS:
        if number < 0.0 or number > 1.0:
            return f"Field '{field}' must be between 0 and 1 (got {value})."

    elif field in NON_NEGATIVE_FIELDS:
        if number < 0.0:
            return f"Field '{field}' must be 0 or greater (got {value})."

    return None


def validate_log(log):
    """Validate one log dict and return (is_valid, list_of_error_messages)."""
    errors = []

    if not isinstance(log, dict):
        return False, ["Log input must be a dictionary of field values."]

    for field in REQUIRED_LOG_FIELDS:
        if field not in log:
            errors.append(f"Missing required field: {field}")
            continue

        error = _check_field_value(field, log[field])
        if error is not None:
            errors.append(error)

    return len(errors) == 0, errors


def validate_csv_dataframe(df, max_rows=MAX_CSV_ROWS):
    """Validate a CSV DataFrame and return (is_valid, list_of_error_messages)."""
    errors = []

    if not isinstance(df, pd.DataFrame):
        return False, ["CSV input could not be read as a table."]

    # Reject empty files (no columns or no rows).
    if len(df.columns) == 0 or len(df) == 0:
        return False, ["CSV file is empty. Add at least one log row."]

    # Enforce the row cap before inspecting every row.
    if len(df) > max_rows:
        return False, [
            f"CSV has {len(df)} rows, which exceeds the limit of {max_rows} rows. "
            "Upload a smaller file."
        ]

    # Check that all required columns are present.
    for column in REQUIRED_CSV_COLUMNS:
        if column not in df.columns:
            errors.append(f"CSV is missing column: {column}")

    if len(errors) > 0:
        return False, errors

    # Check every row's 10 numeric fields.
    for row_number, (_, row) in enumerate(df.iterrows(), start=1):
        for field in REQUIRED_LOG_FIELDS:
            error = _check_field_value(field, row[field])
            if error is not None:
                errors.append(f"Row {row_number}: {error}")

            if len(errors) >= MAX_ERRORS_TO_SHOW:
                errors.append(
                    f"Stopped after {MAX_ERRORS_TO_SHOW} errors. "
                    "Fix these rows and try again."
                )
                return False, errors

    return len(errors) == 0, errors
