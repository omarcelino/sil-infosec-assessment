"""Sample API 2 — Appointments.

Contains TWO INTENTIONAL flaws so SAST/DAST have something real to find:
  1. SQL injection in /search (classic — SAST + DAST catch it)
  2. IDOR in /{appt_id} (logic flaw typical of AI-generated code — tools mostly MISS it)
Fixed versions are in the comments. Do not copy into production.
"""
import sqlite3

from fastapi import FastAPI, Header, HTTPException

app = FastAPI(title="Appointments API", openapi_url="/api/appointments/openapi.json", docs_url=None, redoc_url=None)

db = sqlite3.connect(":memory:", check_same_thread=False)
db.execute("CREATE TABLE appts (id INTEGER PRIMARY KEY, owner TEXT, patient TEXT, clinic TEXT, date TEXT)")
db.executemany(
    "INSERT INTO appts (owner, patient, clinic, date) VALUES (?,?,?,?)",
    [
        ("clinician-portal", "p-001", "Cardiology", "2026-12-10"),
        ("dev-tools", "p-002", "Dental", "2026-12-11"),
    ],
)


@app.get("/api/appointments/health")
def health():
    return {"status": "ok"}


@app.get("/api/appointments/search")
def search(clinic: str):
    # INTENTIONAL VULN (demo): string-built SQL -> SQL injection
    rows = db.execute(f"SELECT id, clinic, date FROM appts WHERE clinic = '{clinic}'").fetchall()
    # FIX: db.execute("SELECT id, clinic, date FROM appts WHERE clinic = ?", (clinic,))
    return [{"id": r[0], "clinic": r[1], "date": r[2]} for r in rows]


@app.get("/api/appointments/{appt_id}")
def get_appt(appt_id: int, x_consumer_username: str = Header(default="")):
    # INTENTIONAL LOGIC FLAW (demo): no ownership check -> any consumer reads any record (IDOR)
    row = db.execute("SELECT id, owner, patient, clinic, date FROM appts WHERE id = ?", (appt_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Not found")
    # FIX: if row[1] != x_consumer_username: raise HTTPException(404)
    return {"id": row[0], "patient": row[2], "clinic": row[3], "date": row[4]}
