import hashlib, secrets, sqlite3
from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from matcher import fingerprint, distance
import history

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
    con = db()
    for (saved,) in con.execute("SELECT hash FROM files WHERE hash IS NOT NULL"):
        if distance(h, saved) <= THRESHOLD:
            con.close()
            raise HTTPException(409, "This image is already registered")
    tokens = [secrets.token_urlsafe(16) for _ in range(people)]
    with con:
        file_id = con.execute("INSERT INTO files (name, hash) VALUES (?, ?)",
                              (file.filename, h)).lastrowid
        con.executemany("INSERT INTO people (token, file_id) VALUES (?, ?)",
                        [(digest(t), file_id) for t in tokens])
    con.close()
    links = [f"http://127.0.0.1:8000/my#{t}" for t in tokens]
    return {"id": file_id, "tokens": tokens, "links": links}

@app.post("/consent")
def consent(token: str = Form(), view: bool = Form(False),
            repost: bool = Form(False), ai_edit: bool = Form(False),
            ai_training: bool = Form(False)):
    person = digest(token)
    con = db()
    with con:
        cur = con.execute(
            "UPDATE people SET view=?, repost=?, ai_edit=?, ai_training=? "
            "WHERE token=?",
            (view, repost, ai_edit, ai_training, person))
        if cur.rowcount:
            history.record(con, person,
                           [view, repost, ai_edit, ai_training])
    con.close()
    if cur.rowcount == 0:
        raise HTTPException(404, "Unknown token")
    return {"saved": True}

@app.get("/history/verify")
def verify_history():
    con = db()
    result = history.verify(con)
    con.close()
    return result

@app.post("/check")
def check(file: UploadFile):
    h = read_hash(file)
    con = db()
    matches = []
    for file_id, name, saved in con.execute("SELECT id, name, hash FROM files WHERE hash IS NOT NULL"):
        d = distance(h, saved)
        if d <= THRESHOLD:
            matches.append({"id": file_id, "name": name, "distance": d,
                            "allowed": permissions(con, file_id)})
    con.close()
    return {"matches": sorted(matches, key=lambda m: m["distance"])}

PAGE = """<!doctype html>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ProofPrint consent</title>
<body style="font-family:sans-serif;max-width:420px;margin:40px auto;padding:0 16px">
<h2>Your consent</h2>
<p id="file"></p>
<form id="form">
<p><label><input type="checkbox" name="view"> View</label></p>
<p><label><input type="checkbox" name="repost"> Repost</label></p>
<p><label><input type="checkbox" name="ai_edit"> AI editing</label></p>
<p><label><input type="checkbox" name="ai_training"> AI training</label></p>
<button>Save my choices</button>
</form>
<p id="msg"></p>
<script>
const form = document.getElementById("form");
const msg = document.getElementById("msg");
const token = location.hash.slice(1);
window.onhashchange = () => location.reload();

function send(url, data) {
  data.append("token", token);
  return fetch(url, {method: "POST", body: data});
}

send("/me", new FormData()).then(async r => {
  if (!r.ok) { form.hidden = true; msg.textContent = "This link is not valid."; return; }
  const me = await r.json();
  document.getElementById("file").textContent = "File: " + me.name;
  for (const [name, on] of Object.entries(me.choices)) form.elements[name].checked = on;
});

form.onsubmit = async e => {
  e.preventDefault();
  const r = await send("/consent", new FormData(form));
  msg.textContent = r.ok ? "Saved." : "Could not save.";
};
</script>"""

@app.get("/my", response_class=HTMLResponse)
def my_page():
    return PAGE

@app.post("/me")
def me(token: str = Form()):
    con = db()
    row = con.execute(
        "SELECT f.name, p.view, p.repost, p.ai_edit, p.ai_training "
        "FROM people p JOIN files f ON f.id = p.file_id WHERE p.token = ?",
        (digest(token),)).fetchone()
    con.close()
    if row is None:
        raise HTTPException(404, "Unknown link")
    return {"name": row[0],
            "choices": {p: bool(v) for p, v in zip(PERMS, row[1:])}}

HOME = """<!doctype html>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ProofPrint</title>
<body style="font-family:sans-serif;max-width:520px;margin:40px auto;padding:0 16px">
<h1>ProofPrint</h1>

<h2>Register a file</h2>
<form id="register">
<p><input type="file" name="file" accept="image/*,.txt,.pdf,.docx" required></p>
<p><label>People in it <input type="number" name="people" value="1" min="1" max="20"></label></p>
<button>Register</button>
</form>
<div id="links"></div>

<h2>Check a file</h2>
<form id="check">
<p><input type="file" name="file" accept="image/*,.txt,.pdf,.docx" required></p>
<button>Check</button>
</form>
<div id="result"></div>

<script>
function line(box, text) {
  const p = document.createElement("p");
  p.textContent = text;
  box.appendChild(p);
  return p;
}
function pick(url, form) {
  const name = form.elements.file.files[0].name.toLowerCase();
  return /[.](txt|pdf|docx)$/.test(name) ? url + "-doc" : url;
}

function handle(id, url, boxId, show) {
  document.getElementById(id).onsubmit = async e => {
    e.preventDefault();
    const box = document.getElementById(boxId);
    box.textContent = "Working...";
    try {
      const r = await fetch(pick(url, e.target), {method: "POST", body: new FormData(e.target)});
      const data = await r.json();
      box.textContent = "";
      if (!r.ok) line(box, typeof data.detail === "string" ? data.detail : "Invalid input");
      else show(box, data);
    } catch (err) {
      box.textContent = "Something went wrong. Is the server running?";
    }
  };
}

handle("register", "/register", "links", (box, data) => {
  line(box, "Send one private link to each person:");
  data.links.forEach((url, i) => {
    const a = document.createElement("a");
    a.href = url;
    a.target = "_blank";
    a.textContent = "Link for person " + (i + 1);
    line(box, "").appendChild(a);
  });
});

handle("check", "/check", "result", (box, data) => {
  if (!data.matches.length) {
    line(box, "No match found. This does not mean you have permission.");
  }
  for (const m of data.matches) {
    line(box, "Match: " + m.name);
    for (const [perm, ok] of Object.entries(m.allowed)) {
      line(box, perm.replace("_", " ") + ": " + (ok ? "allowed" : "not allowed"));
    }
  }
});
</script>"""

@app.get("/", response_class=HTMLResponse)
def home():
    return HOME

import json
from text_matcher import pieces
def extract_text(name, data):
    name = name.lower()
    if name.endswith(".txt"):
        return data.decode("utf-8-sig")
    if name.endswith(".pdf"):
        from io import BytesIO
        from pypdf import PdfReader
        reader = PdfReader(BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if name.endswith(".docx"):
        from io import BytesIO
        from docx import Document
        return "\n".join(p.text for p in Document(BytesIO(data)).paragraphs)
    raise HTTPException(400, "Use a .txt, .pdf or .docx file")

def read_pieces(file):
    data = file.file.read(10_000_001)
    if len(data) > 10_000_000:
        raise HTTPException(413, "File must be under 10 MB")
    try:
        text = extract_text(file.filename, data)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "Could not read this file")
    found = {digest(p) for p in pieces(text)}
    if not found:
        raise HTTPException(400, "No readable text found (scanned PDF?)")
    return found

def docs_db():
    con = db()
    con.execute("CREATE TABLE IF NOT EXISTS documents "
                "(file_id INTEGER PRIMARY KEY, pieces TEXT)")
    return con

@app.post("/register-doc")
def register_doc(file: UploadFile, people: int = Form(1, ge=1, le=20)):
    found = read_pieces(file)
    con = docs_db()
    for (saved,) in con.execute("SELECT pieces FROM documents"):
        if len(found & set(json.loads(saved))) / len(found) >= 0.5:
            con.close()
            raise HTTPException(409, "This text is already registered")
    tokens = [secrets.token_urlsafe(16) for _ in range(people)]
    with con:
        file_id = con.execute("INSERT INTO files (name) VALUES (?)",
                              (file.filename,)).lastrowid
        con.execute("INSERT INTO documents VALUES (?, ?)",
                    (file_id, json.dumps(sorted(found))))
        con.executemany("INSERT INTO people (token, file_id) VALUES (?, ?)",
                        [(digest(t), file_id) for t in tokens])
    con.close()
    links = [f"http://127.0.0.1:8000/my#{t}" for t in tokens]
    return {"id": file_id, "links": links}

@app.post("/check-doc")
def check_doc(file: UploadFile):
    found = read_pieces(file)
    con = docs_db()
    matches = []
    rows = con.execute("SELECT f.id, f.name, d.pieces FROM documents d "
                       "JOIN files f ON f.id = d.file_id").fetchall()
    for file_id, name, saved in rows:
        share = len(found & set(json.loads(saved))) / len(found)
        if share >= 0.2:
            matches.append({"id": file_id, "name": name,
                            "overlap": round(share, 2),
                            "allowed": permissions(con, file_id)})
    con.close()
    return {"matches": matches}