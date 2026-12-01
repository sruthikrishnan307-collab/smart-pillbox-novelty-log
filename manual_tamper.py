import sqlite3
import database

print("Database:", database.DB_PATH)

conn = sqlite3.connect(str(database.DB_PATH))

conn.execute(
    "UPDATE novelty_log SET details = ? WHERE log_id = ?",
    ("Atorvastatin 20mg [TAMPERED FOR TEST]", 1)
)

conn.commit()

result = conn.execute(
    "SELECT log_id, details FROM novelty_log WHERE log_id = 1"
).fetchone()

conn.close()

print("Updated record:", result)