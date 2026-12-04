"""Sample API 1 — Patients (synthetic data only)."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Patients API", openapi_url="/api/patients/openapi.json", docs_url=None, redoc_url=None)

PATIENTS = {
    "p-001": {"id": "p-001", "name": "Test Patient One", "facility": "Nairobi West"},
    "p-002": {"id": "p-002", "name": "Test Patient Two", "facility": "Kisumu Central"},
}


class PatientIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    facility: str = Field(min_length=1, max_length=100)


@app.get("/api/patients/health")
def health():
    return {"status": "ok"}


@app.get("/api/patients")
def list_patients():
    # Minimal fields only (data minimisation)
    return [{"id": p["id"], "facility": p["facility"]} for p in PATIENTS.values()]


@app.get("/api/patients/{pid}")
def get_patient(pid: str):
    if pid not in PATIENTS:
        raise HTTPException(status_code=404, detail="Not found")
    return PATIENTS[pid]


@app.post("/api/patients", status_code=201)
def create_patient(p: PatientIn):
    pid = f"p-{len(PATIENTS) + 1:03d}"
    PATIENTS[pid] = {"id": pid, **p.model_dump()}
    return PATIENTS[pid]
