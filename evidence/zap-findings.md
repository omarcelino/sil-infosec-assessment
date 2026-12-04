# ZAP DAST findings: run 47320241008 (PR-mode quick scan)

Figures are taken from `evidence/zap-report.json` (ZAP 2.17.1). Source: `zap_scan` artifact from the `security-pipeline` run on `main`, ZAP 2.17.1, generated 2026-12-04 10:56 UTC. Full reports are in `zap-report.html`, `zap-report.json` and `zap-report.md`.

The nightly full active scan has not run yet. This summary covers the PR-mode quick scan only.

## Summary

| # | Alert (plugin) | Risk | ZAP confidence | Where | Verdict | Fix |
|---|---|---|---|---|---|---|
| 1 | SQL Injection (40018) | High | Low (1 instance) | `GET /api/appointments/search?clinic=` | **True positive**, confirmed in code | Parameterised query |
| 2 | Server Error 500 (100000) | Low | High (1 instance) | Same endpoint, `clinic=5;URL='...'` | **True positive**, symptom of #1 | Fixed by #1, and return a generic error |
| 3 | Client Error 404 (100000) | Informational | High (24 instances) | Probe paths such as `/`, `/3260318938409950270` | **False positive** for security. Expected 404s from fuzzing | None needed |
| 4 | Non-Storable Content (10049) | Informational | Medium (4 instances) | `/api/appointments/*` responses | **False positive** for this lab. `no-store` is set on purpose by Kong's `response-transformer` | Accepted risk, documented |

## 1. SQL injection (true positive)

- **Evidence:** a single quote in `clinic` produced `HTTP/1.1 500 Internal Server Error`.
- **Code:** `services/appointments-api/main.py`, `search()` builds the query with an f-string: `f"... WHERE clinic = '{clinic}'"`. The code confirms the finding.
- **Why ZAP's confidence is low:** ZAP scored it Low (confidence code 1), but the 500 on a quote and the string-built SQL make it real. Treat ZAP's confidence as a hint, not a verdict.
- **Fix:** `db.execute("SELECT id, clinic, date FROM appts WHERE clinic = ?", (clinic,))`. The fix is already in the code comments.
- **Re-scan:** not done yet. It would show the 500 and the SQLi alert gone after the fix.

## 2. Server error 500 (true positive, same root cause)

The `URL=` payload also returned a 500. It's the SQL error from the same injection point, so it goes away with fix 1.

## 3. Client error 404 (false positive)

ZAP probes paths that don't exist, and FastAPI returns 404 for them. That's correct behaviour and not a vulnerability.

## 4. Non-storable content (false positive for this lab)

`Cache-Control: no-store` is added on purpose by Kong's `response-transformer` for every response. That's a deliberate hardening choice for patient data, so the alert is expected. Documented as accepted risk.

## Missed by ZAP: the IDOR (important for the write-up)

ZAP did **not** report the IDOR in `GET /api/appointments/{appt_id}`. The code has no ownership check, so any consumer can read any record. The README warns that generic DAST tools often miss this. It was caught by Semgrep's `.semgrep/ai-logic-flaws.yml` rule instead (`services/appointments-api/main.py:38`). ZAP's coverage is limited here because it doesn't know which IDs belong to which consumer.

## Not yet checked

- The nightly full active scan (`-a`) has not run yet.
- The pipeline also reported 10 `github-actions-mutable-action-tag` alerts in `.github/workflows/security.yml`. Tags like `@v3` can be moved, so pinning them to commit SHAs would fix these. Those are code-scanning warnings, not job failures.
