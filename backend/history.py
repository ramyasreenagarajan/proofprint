import hashlib, json
from datetime import datetime, timezone

def setup(con):
    con.execute("CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY, "
                "at TEXT, person TEXT, choices TEXT, prev TEXT, hash TEXT)")

def entry_hash(prev, at, person, choices):
    data = json.dumps([prev, at, person, choices])
    return hashlib.sha256(data.encode()).hexdigest()

def record(con, person, choices):
    setup(con)
    row = con.execute("SELECT hash FROM history "
                      "ORDER BY id DESC LIMIT 1").fetchone()
    prev = row[0] if row else ""
    at = datetime.now(timezone.utc).isoformat()
    text = json.dumps(choices)
    con.execute("INSERT INTO history (at, person, choices, prev, hash) "
                "VALUES (?, ?, ?, ?, ?)",
                (at, person, text, prev, entry_hash(prev, at, person, text)))

def verify(con):
    setup(con)
    prev, count = "", 0
    for row_id, at, person, choices, saved_prev, saved in con.execute(
            "SELECT id, at, person, choices, prev, hash "
            "FROM history ORDER BY id"):
        if saved_prev != prev or entry_hash(prev, at, person, choices) != saved:
            return {"intact": False, "broken_at": row_id}
        prev, count = saved, count + 1
    return {"intact": True, "entries": count}