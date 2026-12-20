"""Streamlit History tab for Topic 20.

Displays saved SQLite incident history newest first (with a sensible display
cap), offers a bounded CSV export, and requires two-step confirmation before
clearing all saved records.
"""

import streamlit as st

from history import (
    DEFAULT_DB_PATH,
    clear_history,
    count_records,
    export_csv,
    list_records,
)

# Cap rows rendered on screen so the History tab stays fast on every rerun.
HISTORY_DISPLAY_LIMIT = 200

# Cap rows included in one CSV export so huge local histories never stall reruns.
HISTORY_EXPORT_LIMIT = 5000


def render_history_tab(db_path=DEFAULT_DB_PATH):
    """Render saved SQLite history (newest first), CSV download, and confirmed clear."""
    st.subheader("Incident History")
    try:
        total_count = count_records(db_path=db_path)
        records = list_records(limit=HISTORY_DISPLAY_LIMIT, db_path=db_path)
    except Exception:
        st.warning("Could not read saved history from the local database.")
        return

    if total_count == 0:
        st.session_state["confirm_clear_history"] = False
        st.info("No history yet — classify a log or upload a CSV first.")
        return

    st.write(f"**Saved records:** {total_count}")
    if total_count > HISTORY_DISPLAY_LIMIT:
        st.info(
            f"Showing the newest {HISTORY_DISPLAY_LIMIT} of {total_count} records. "
            "Download the CSV below to view more records."
        )

    # Plain-text display, newest first.
    st.dataframe(records, use_container_width=True, hide_index=True)

    b1, b2 = st.columns(2)
    with b1:
        try:
            history_csv = export_csv(
                limit=HISTORY_EXPORT_LIMIT, db_path=db_path
            ).encode("utf-8")
            st.download_button(
                label="Download history as CSV",
                data=history_csv,
                file_name="incident_history.csv",
                mime="text/csv",
            )
        except Exception:
            st.warning("Could not prepare history CSV for download.")

    with b2:
        if st.button("Clear history"):
            st.session_state["confirm_clear_history"] = True

    # Two-step confirmation prevents accidental deletion of saved history.
    if st.session_state.get("confirm_clear_history", False):
        st.warning("Are you sure you want to delete all saved history? This cannot be undone.")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Yes, delete all history"):
                try:
                    clear_history(db_path=db_path)
                    st.session_state["confirm_clear_history"] = False
                    st.rerun()
                except Exception:
                    st.warning("Could not clear history from the local database.")
        with c2:
            if st.button("Cancel"):
                st.session_state["confirm_clear_history"] = False
                st.rerun()
