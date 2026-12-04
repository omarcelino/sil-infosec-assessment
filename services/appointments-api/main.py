"""Sample API 2 — Appointments.

Contains TWO INTENTIONAL flaws so SAST/DAST have something real to find:
Remediation branch: both flaws are fixed (parameterised SQL, owner checks).
The demo version of this file is on main.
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
def search(clinic: str, x_consumer_username: str = Header(default="")):
    # Parameterised: the payload is treated as data, so injection strings match nothing.
    # Scoped to the caller's own appointments.
    rows = db.execute(
        "SELECT id, clinic, date FROM appts WHERE clinic = ? AND owner = ?",
        (clinic, x_consumer_username),
    ).fetchall()
    return [{"id": r[0], "clinic": r[1], "date": r[2]} for r in rows]


@app.get("/api/appointments/{appt_id}")
def get_appt(appt_id: int, x_consumer_username: str = Header(default="")):
    row = db.execute("SELECT id, owner, patient, clinic, date FROM appts WHERE id = ?", (appt_id,)).fetchone()
    # Object-level check: another consumer's record is reported as not found (404), not 403,
    # so a caller cannot tell whether the ID exists.
    if not row or not x_consumer_username or row[1] != x_consumer_username:
        raise HTTPException(status_code=404, detail="Not found")
    return {"id": row[0], "patient": row[2], "clinic": row[3], "date": row[4]}
