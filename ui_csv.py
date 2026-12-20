"""Streamlit Upload CSV tab for Topic 20.

Validates uploaded .csv files (size, columns, types, ranges, 1,000-row cap),
runs one vectorised batch ML prediction + rules per upload, caches results in
session_state so reruns do not re-run ML work, and exports results to CSV.
"""

import streamlit as st

from classifier import classify_csv_rows
from history import DEFAULT_DB_PATH, add_records
from validation import (
    MAX_CSV_ROWS,
    REQUIRED_CSV_COLUMNS,
    read_csv_safely,
    validate_csv_dataframe,
)

# Limit rows rendered on screen for large files while Download exports all rows.
MAX_DISPLAY_ROWS = 200

# Fixed severity order for the CSV summary table.
SEVERITY_ORDER = ["Critical", "High", "Medium", "Low"]

# Bundled starter CSV file offered via the "Download sample CSV" button.
SAMPLE_CSV_PATH = "sample_logs.csv"

# Shown once beside ML batch results so users understand why rules take priority.
MODEL_TRUST_NOTE = (
    "The form/CSV supplies 10 of the model's 41 features, so the model sees a "
    "partial picture. The expert-system rule decides the action."
)


def _load_sample_csv_bytes():
    """Read sample_logs.csv bytes safely, or return None if the file is missing."""
    try:
        with open(SAMPLE_CSV_PATH, "rb") as sample_file:
            return sample_file.read()
    except OSError:
        return None


def _clear_cached_csv():
    """Clear cached CSV upload results when no file is selected."""
    st.session_state["last_csv_id"] = None
    st.session_state["last_csv_results"] = None
    st.session_state["last_csv_errors"] = []
    st.session_state["last_csv_warning"] = ""


def render_csv_tab(model, db_path=DEFAULT_DB_PATH):
    """Render the CSV upload, batch classification summary, table, export, and history save."""
    st.subheader("Batch CSV Upload")
    st.write(
        f"Upload a UTF-8 `.csv` file with a header row (up to {MAX_CSV_ROWS:,} rows) "
        "to classify multiple logs at once."
    )
    st.text("Required columns: " + ", ".join(REQUIRED_CSV_COLUMNS))

    # Let first-time users grab the starter CSV template before uploading.
    sample_bytes = _load_sample_csv_bytes()
    if sample_bytes is not None:
        st.download_button(
            label="Download sample CSV",
            data=sample_bytes,
            file_name="sample_logs.csv",
            mime="text/csv",
        )

    uploaded_file = st.file_uploader("Upload CSV log file", type=["csv"])
    if uploaded_file is None:
        _clear_cached_csv()
        st.info(
            "No file uploaded yet — choose a `.csv` file (for example, `sample_logs.csv`) "
            "to classify logs in batch."
        )
        return

    # Process each uploaded file once; reuse cached results across widget reruns.
    upload_id = getattr(uploaded_file, "file_id", f"{uploaded_file.name}:{uploaded_file.size}")
    if st.session_state.get("last_csv_id") != upload_id:
        st.session_state["last_csv_id"] = upload_id
        st.session_state["last_csv_results"] = None
        st.session_state["last_csv_errors"] = []
        st.session_state["last_csv_warning"] = ""

        raw_df, read_error = read_csv_safely(uploaded_file)
        if read_error is not None:
            st.session_state["last_csv_errors"] = [read_error]
        else:
            is_valid, errors = validate_csv_dataframe(raw_df)
            if not is_valid:
                st.session_state["last_csv_errors"] = errors
            else:
                results_df = classify_csv_rows(raw_df, model)
                st.session_state["last_csv_results"] = results_df

                # Save batch rows to SQLite history once without crashing on DB failure.
                history_rows = []
                for row in results_df.to_dict(orient="records"):
                    row["source"] = "csv"
                    history_rows.append(row)
                try:
                    add_records(history_rows, db_path=db_path)
                except Exception:
                    st.session_state["last_csv_warning"] = (
                        "CSV classified successfully, but could not save rows to history."
                    )

                # Rerun once so Dashboard (rendered earlier) includes these new rows immediately.
                st.rerun()

    cached_errors = st.session_state.get("last_csv_errors", [])
    if cached_errors:
        for error in cached_errors:
            st.error(error)
        return

    cached_warning = st.session_state.get("last_csv_warning", "")
    if cached_warning:
        st.warning(cached_warning)

    results_df = st.session_state.get("last_csv_results")
    if results_df is None:
        return

    total_rows = len(results_df)
    disagreement_count = int((results_df["disagreement"] == "Yes — rule decides").sum())

    m1, m2 = st.columns(2)
    m1.metric("Logs classified", total_rows)
    m2.metric("Model / rule disagreements", disagreement_count)

    s1, s2 = st.columns(2)
    with s1:
        st.subheader("By Incident")
        incident_counts = results_df["incident"].value_counts().reset_index()
        incident_counts.columns = ["Incident", "Count"]
        st.dataframe(incident_counts, use_container_width=True, hide_index=True)

    with s2:
        st.subheader("By Severity")
        severity_rows = [
            {"Severity": level, "Count": int((results_df["severity"] == level).sum())}
            for level in SEVERITY_ORDER
        ]
        st.dataframe(severity_rows, use_container_width=True, hide_index=True)

    st.subheader("Classification Results")
    if model is not None:
        st.caption(MODEL_TRUST_NOTE)
    if total_rows > MAX_DISPLAY_ROWS:
        st.info(
            f"Showing the first {MAX_DISPLAY_ROWS} of {total_rows} rows below. "
            "Use the download button to get all rows."
        )

    # st.dataframe renders all strings (including user-supplied 'name') as plain text.
    st.dataframe(results_df.head(MAX_DISPLAY_ROWS), use_container_width=True, hide_index=True)

    csv_bytes = results_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download results as CSV",
        data=csv_bytes,
        file_name="classification_results.csv",
        mime="text/csv",
    )
