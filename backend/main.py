import hashlib, secrets, sqlite3
from fastapi import FastAPI, Form, HTTPException, UploadFile
from matcher import fingerprint, distance

app = FastAPI()
THRESHOLD = 10
PERMS = ("view", "repost", "ai_edit", "ai_training")

def db():
    con = sqlite3.connect("proofprint.db")
    con.execute("CREATE TABLE IF NOT EXISTS files "
                "(id INTEGER PRIMARY KEY, name TEXT, hash TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS people (token TEXT PRIMARY KEY, "
                "file_id INTEGER, view INT DEFAULT 0, repost INT DEFAULT 0, "
                "ai_edit INT DEFAULT 0, ai_training INT DEFAULT 0)")
    return con

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def read_hash(file):
    try:
        return fingerprint(file.file)
    except Exception:
        raise HTTPException(400, "Not a readable image")

def permissions(con, file_id):
    rows = con.execute("SELECT view, repost, ai_edit, ai_training "
                       "FROM people WHERE file_id = ?", (file_id,)).fetchall()
    return {p: bool(rows) and all(r[i] for r in rows)
            for i, p in enumerate(PERMS)}

@app.post("/register")
def register(file: UploadFile, people: int = Form(1, ge=1, le=20)):
    h = read_hash(file)
    tokens = [secrets.token_urlsafe(16) for _ in range(people)]
    con = db()
    with con:
        file_id = con.execute("INSERT INTO files (name, hash) VALUES (?, ?)",
                              (file.filename, h)).lastrowid
        con.executemany("INSERT INTO people (token, file_id) VALUES (?, ?)",
                        [(digest(t), file_id) for t in tokens])
    con.close()
    return {"id": file_id, "tokens": tokens}

@app.post("/consent")
def consent(token: str = Form(), view: bool = Form(False),
            repost: bool = Form(False), ai_edit: bool = Form(False),
            ai_training: bool = Form(False)):
    con = db()
    with con:
        cur = con.execute(
            "UPDATE people SET view=?, repost=?, ai_edit=?, ai_training=? "
            "WHERE token=?",
            (view, repost, ai_edit, ai_training, digest(token)))
    con.close()
    if cur.rowcount == 0:
        raise HTTPException(404, "Unknown token")
    return {"saved": True}

@app.post("/check")
def check(file: UploadFile):
    h = read_hash(file)
    con = db()
    matches = []
    for file_id, name, saved in con.execute("SELECT id, name, hash FROM files"):
        d = distance(h, saved)
        if d <= THRESHOLD:
            matches.append({"id": file_id, "name": name, "distance": d,
                            "allowed": permissions(con, file_id)})
    con.close()
    return {"matches": sorted(matches, key=lambda m: m["distance"])}