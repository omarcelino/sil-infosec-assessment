"""Regression tests for the patients API (remediation branch).

Run: pytest services/patients-api/test_main.py
"""
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)
NAIROBI = {"x-consumer-username": "clinician-portal"}  # facility Nairobi West
KISUMU = {"x-consumer-username": "dev-tools"}          # facility Kisumu Central


def test_consumer_reads_patient_at_own_facility():
    r = client.get("/api/patients/p-001", headers=NAIROBI)
    assert r.status_code == 200
    assert r.json()["facility"] == "Nairobi West"


def test_consumer_cannot_read_patient_at_other_facility():
    r = client.get("/api/patients/p-002", headers=NAIROBI)
    assert r.status_code == 404


def test_other_facility_consumer_gets_404_for_nairobi_patient():
    r = client.get("/api/patients/p-001", headers=KISUMU)
    assert r.status_code == 404


def test_missing_consumer_header_gets_404():
    r = client.get("/api/patients/p-001")
    assert r.status_code == 404


def test_unknown_patient_and_out_of_scope_look_identical():
    unknown = client.get("/api/patients/p-999", headers=NAIROBI)
    out_of_scope = client.get("/api/patients/p-002", headers=NAIROBI)
    assert unknown.status_code == out_of_scope.status_code == 404
    assert unknown.json() == out_of_scope.json()
