"""Regression tests for the appointments API (remediation branch).

Run: pytest services/appointments-api/test_main.py
"""
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)
CLINICIAN = {"x-consumer-username": "clinician-portal"}  # owns appointment 1
DEVTOOLS = {"x-consumer-username": "dev-tools"}          # owns appointment 2


def test_user_a_reading_user_b_record_gets_404():
    # clinician-portal asks for appointment 2, which belongs to dev-tools
    r = client.get("/api/appointments/2", headers=CLINICIAN)
    assert r.status_code == 404


def test_owner_can_read_own_record():
    r = client.get("/api/appointments/1", headers=CLINICIAN)
    assert r.status_code == 200
    assert r.json()["clinic"] == "Cardiology"


def test_other_owner_cannot_read_clinician_record():
    r = client.get("/api/appointments/1", headers=DEVTOOLS)
    assert r.status_code == 404


def test_missing_consumer_header_gets_404():
    r = client.get("/api/appointments/1")
    assert r.status_code == 404


def test_sqli_payload_returns_empty_list_not_500():
    payload = "x' OR '1'='1"
    r = client.get("/api/appointments/search", params={"clinic": payload}, headers=CLINICIAN)
    assert r.status_code == 200
    assert r.json() == []


def test_search_only_returns_callers_own_appointments():
    r = client.get("/api/appointments/search", params={"clinic": "Cardiology"}, headers=CLINICIAN)
    assert [a["id"] for a in r.json()] == [1]
    r = client.get("/api/appointments/search", params={"clinic": "Cardiology"}, headers=DEVTOOLS)
    assert r.json() == []
