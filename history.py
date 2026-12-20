"""SQLite incident history storage for Topic 20 (standard library only).

Stores classified incidents in a local SQLite database (history.db):
- init_db: create table and index if missing
- add_record / add_records: save one or many records safely
- list_records: return newest records first with a LIMIT
- count_records: return total stored rows
- clear_history: delete all stored records
- export_csv: return stored history as a CSV string
"""

import csv
from datetime import datetime
import io
import sqlite3

# Default SQLite database filename in the repo folder (ignored by .gitignore).
DEFAULT_DB_PATH = "history.db"

# Default number of newest rows returned when listing history.
DEFAULT_HISTORY_LIMIT = 100

# SQLite busy timeout so brief concurrent reads/writes do not fail with lock errors.
SQLITE_TIMEOUT_SECONDS = 5.0

# Fixed severity order used by dashboard summary counts.
SEVERITY_LEVELS = ["Critical", "High", "Medium", "Low"]

# Exact column order stored in SQLite and exported to CSV.
HISTORY_COLUMNS = [
    "timestamp",
    "source",
    "name",
    "incident",
    "severity",
    "model_label",
    "confidence",
    "disagreement",
    "recommended_action",
]


def _connect(db_path):
    """Open a SQLite connection to db_path with a short busy timeout."""
    return sqlite3.connect(db_path, timeout=SQLITE_TIMEOUT_SECONDS)


def _record_to_tuple(record):
    """Turn a record dict into a 9-value tuple matching HISTORY_COLUMNS."""
    timestamp = str(record.get("timestamp", "")).strip()
    if timestamp == "":
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    return (
        timestamp,
        str(record.get("source", "form")),
        str(record.get("name", "")),
        str(record.get("incident", "")),
        str(record.get("severity", "")),
        str(record.get("model_label", "Rules only")),
        str(record.get("confidence", "N/A")),
        str(record.get("disagreement", "N/A")),
        str(record.get("recommended_action", "")),
    )


def init_db(db_path=DEFAULT_DB_PATH):
    """Create the incidents table and timestamp index if they do not exist."""
    conn = _connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                source TEXT NOT NULL,
                name TEXT NOT NULL,
                incident TEXT NOT NULL,
                severity TEXT NOT NULL,
                model_label TEXT NOT NULL,
                confidence TEXT NOT NULL,
                disagreement TEXT NOT NULL,
                recommended_action TEXT NOT NULL
            )
            """
        )
        # Index timestamp for fast sorted lookups if queried by time.
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_incidents_timestamp
            ON incidents (timestamp DESC)
            """
        )
        conn.commit()
    finally:
        conn.close()


def add_record(record, db_path=DEFAULT_DB_PATH):
    """Insert one incident record into SQLite and return its new row id."""
    init_db(db_path)
    values = _record_to_tuple(record)

    conn = _connect(db_path)
    try:
        cursor = conn.execute(
            """
            INSERT INTO incidents (
                timestamp, source, name, incident, severity,
                model_label, confidence, disagreement, recommended_action
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            values,
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def add_records(records, db_path=DEFAULT_DB_PATH):
    """Insert multiple incident records in a single SQLite transaction."""
    if not records:
        return 0

    init_db(db_path)
    rows = [_record_to_tuple(record) for record in records]

    conn = _connect(db_path)
    try:
        conn.executemany(
            """
            INSERT INTO incidents (
                timestamp, source, name, incident, severity,
                model_label, confidence, disagreement, recommended_action
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()
        return len(rows)
    finally:
        conn.close()


def list_records(limit=DEFAULT_HISTORY_LIMIT, db_path=DEFAULT_DB_PATH):
    """Return up to `limit` history records as dicts, newest first."""
    init_db(db_path)
    conn = _connect(db_path)
    try:
        # Ordering by id DESC keeps newest inserts first even within the same second.
        if limit is None:
            cursor = conn.execute(
                """
                SELECT timestamp, source, name, incident, severity,
                       model_label, confidence, disagreement, recommended_action
                FROM incidents
                ORDER BY id DESC
                """
            )
        else:
            cursor = conn.execute(
                """
                SELECT timestamp, source, name, incident, severity,
                       model_label, confidence, disagreement, recommended_action
                FROM incidents
                ORDER BY id DESC
                LIMIT ?
                """,
                (int(limit),),
            )
        raw_rows = cursor.fetchall()
    finally:
        conn.close()

    records = []
    for row in raw_rows:
        record = {}
        for index, column in enumerate(HISTORY_COLUMNS):
            record[column] = row[index]
        records.append(record)

    return records


def count_records(db_path=DEFAULT_DB_PATH):
    """Return the total number of saved history rows."""
    init_db(db_path)
    conn = _connect(db_path)
    try:
        cursor = conn.execute("SELECT COUNT(*) FROM incidents")
        row = cursor.fetchone()
        return int(row[0]) if row else 0
    finally:
        conn.close()


def clear_history(db_path=DEFAULT_DB_PATH):
    """Delete all saved incident records from the database."""
    init_db(db_path)
    conn = _connect(db_path)
    try:
        conn.execute("DELETE FROM incidents")
        conn.commit()
    finally:
        conn.close()


def export_csv(limit=None, db_path=DEFAULT_DB_PATH):
    """Export history records (newest first) to a UTF-8 CSV string."""
    records = list_records(limit=limit, db_path=db_path)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=HISTORY_COLUMNS)
    writer.writeheader()
    for record in records:
        writer.writerow(record)
    return buffer.getvalue()


def get_summary_stats(recent_limit=5, db_path=DEFAULT_DB_PATH):
    """Compute dashboard totals via SQL aggregation and fetch only the newest rows."""
    init_db(db_path)
    severity_counts = {level: 0 for level in SEVERITY_LEVELS}
    incident_counts = {}

    conn = _connect(db_path)
    try:
        total = int(conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0])
        disagreements = int(
            conn.execute(
                "SELECT COUNT(*) FROM incidents WHERE disagreement = ?",
                ("Yes — rule decides",),
            ).fetchone()[0]
        )

        for severity, count in conn.execute(
            "SELECT severity, COUNT(*) FROM incidents GROUP BY severity"
        ).fetchall():
            if severity in severity_counts:
                severity_counts[severity] = int(count)

        for incident, count in conn.execute(
            "SELECT incident, COUNT(*) FROM incidents GROUP BY incident"
        ).fetchall():
            incident_counts[str(incident)] = int(count)
    finally:
        conn.close()

    recent = list_records(limit=recent_limit, db_path=db_path)
    return {
        "total": total,
        "severity_counts": severity_counts,
        "incident_counts": incident_counts,
        "disagreement_count": disagreements,
        "recent": recent,
    }
