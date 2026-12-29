import sqlite3
from fastapi import FastAPI, HTTPException, UploadFile
from matcher import fingerprint, distance

app = FastAPI()
THRESHOLD = 10  # starting guess, to be tested

def db():
    con = sqlite3.connect("proofprint.db")
    con.execute("CREATE TABLE IF NOT EXISTS files "
                "(id INTEGER PRIMARY KEY, name TEXT, hash TEXT)")
    return con

def read_hash(file):
    try:
        return fingerprint(file.file)
    except Exception:
        raise HTTPException(400, "Not a readable image")

@app.post("/register")
def register(file: UploadFile):
    h = read_hash(file)
    con = db()
    with con:
        cur = con.execute("INSERT INTO files (name, hash) VALUES (?, ?)",
                          (file.filename, h))
    con.close()
    return {"id": cur.lastrowid, "hash": h}

@app.post("/check")
def check(file: UploadFile):
    h = read_hash(file)
    con = db()
    rows = con.execute("SELECT id, name, hash FROM files").fetchall()
    con.close()
    matches = [{"id": i, "name": n, "distance": distance(h, s)}
               for i, n, s in rows]
    matches = [m for m in matches if m["distance"] <= THRESHOLD]
    return {"matches": sorted(matches, key=lambda m: m["distance"])}