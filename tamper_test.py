import sqlite3
import shutil
from pathlib import Path

db_path = Path(__file__).parent / "smart_pillbox.db"

backup_path = Path(__file__).parent / "smart_pillbox_backup.db"

if not db_path.exists():
    print("Database not found!")
    raise SystemExit

if backup_path.exists():
    print("Backup already exists. Restore or rename it before testing again.")
    raise SystemExit

# Create a safe backup
shutil.copy2(db_path, backup_path)

conn = sqlite3.connect(db_path)

# Deliberately modify the first event
cursor = conn.execute("""
    UPDATE novelty_log
    SET details = details || ' [TAMPERED FOR TEST]'
    WHERE log_id = (
        SELECT MIN(log_id) FROM novelty_log
    )
""")

conn.commit()
conn.close()

if cursor.rowcount == 0:
    print("No events found. Record an event first.")
else:
    print("Tampering simulation completed!")
    print("Backup saved as smart_pillbox_backup.db")
    print("Now run the SHA-256 verification in your app.")