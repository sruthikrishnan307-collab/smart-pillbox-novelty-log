
import sqlite3
from pathlib import Path
import hashlib

DB_PATH = Path(__file__).parent / "smart_pillbox.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_database():
    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS medications (
                compartment INTEGER PRIMARY KEY,
                medication TEXT NOT NULL,
                scheduled TEXT NOT NULL,
                base_weight REAL DEFAULT 0,
                status TEXT DEFAULT 'PENDING'
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS novelty_log (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                event_type TEXT NOT NULL,
                compartment INTEGER NOT NULL,
                weight_delta REAL DEFAULT 0,
                details TEXT,
                prev_hash TEXT NOT NULL,
                curr_hash TEXT NOT NULL
            )
        """)

        # Insert demo medicines only when the table is empty
        count = conn.execute(
            "SELECT COUNT(*) FROM medications"
        ).fetchone()[0]

        if count == 0:
            conn.executemany("""
                INSERT INTO medications
                (compartment, medication, scheduled, base_weight, status)
                VALUES (?, ?, ?, ?, ?)
            """, [
                (1, "Atorvastatin 20mg", "08:00", 2.45, "PENDING"),
                (2, "Metformin 500mg", "13:00", 3.10, "PENDING"),
                (3, "Amlodipine 5mg", "20:00", 1.85, "PENDING")
            ])


def get_medications():
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM medications
            ORDER BY compartment
        """).fetchall()

        return [dict(row) for row in rows]


def update_medication_status(compartment, status):
    with get_connection() as conn:
        conn.execute("""
            UPDATE medications
            SET status = ?
            WHERE compartment = ?
        """, (status, compartment))


def save_medication(compartment, medication, scheduled, base_weight):
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO medications
            (compartment, medication, scheduled, base_weight, status)
            VALUES (?, ?, ?, ?, 'PENDING')
            ON CONFLICT(compartment) DO UPDATE SET
                medication = excluded.medication,
                scheduled = excluded.scheduled,
                base_weight = excluded.base_weight
        """, (compartment, medication, scheduled, base_weight))


def save_event(timestamp, event_type, compartment,
               weight_delta, details, prev_hash, curr_hash):

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO novelty_log
            (timestamp, event_type, compartment,
             weight_delta, details, prev_hash, curr_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            timestamp, event_type, compartment,
            weight_delta, details, prev_hash, curr_hash
        ))


def get_events():
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM novelty_log
            ORDER BY log_id
        """).fetchall()

        return [dict(row) for row in rows]
def verify_event_chain():
    events = get_events()
    expected_prev_hash = "0" * 64

    for event in events:
        if event["prev_hash"] != expected_prev_hash:
            return False, (
                f"Tampering detected at Log #{event['log_id']}: "
                "Previous hash does not match."
            )

        raw_payload = (
            f"{event['prev_hash']}|{event['timestamp']}|"
            f"COMP-{event['compartment']}|{event['event_type']}|"
            f"{event['weight_delta']}|{event['details']}"
        )

        calculated_hash = hashlib.sha256(
            raw_payload.encode("utf-8")
        ).hexdigest()

        if calculated_hash != event["curr_hash"]:
            return False, (
                f"Tampering detected at Log #{event['log_id']}: "
                "Hash mismatch."
            )

        expected_prev_hash = event["curr_hash"]

    return True, f"All {len(events)} event(s) passed SHA-256 verification."