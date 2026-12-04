# Semgrep findings: verdicts (evidence/semgrep-results.txt, main @ 0458f05)

| # | Rule | Location | Verdict | Reason | Remediation (branch `remediation`) |
|---|---|---|---|---|---|
| 1 | semgrep.sql-fstring-execute | services/appointments-api/main.py:33 (`/search`) | **True positive, intentional demo flaw** | The clinic parameter is put into SQL with an f-string. | Parameterised query; `owner` filter added. Test: SQLi payload returns `[]`, not 500. |
| 2 | semgrep.fastapi-path-id-without-ownership-check | services/appointments-api/main.py:38 (`/{appt_id}`) | **True positive, intentional demo flaw (IDOR)** | Any consumer can read any appointment by ID. | Owner check; another owner's ID returns 404. |
| 3 | semgrep.fastapi-path-id-without-ownership-check | services/patients-api/main.py:29 (`/{pid}`) | **True positive, NOT an intentional demo flaw** | The API has no ownership model: consumers are not tied to patients, and any consumer could read any patient record (name and facility). The rule is right that the endpoint never checks who is asking. | Each consumer is mapped to one facility (`CONSUMER_FACILITY`). Reads outside that facility return 404, and so do unknown IDs, so IDs cannot be enumerated. |

Caveats:
- The consumer-to-facility mapping is a lab stand-in. A real system needs a proper authorisation model (for example, per-user roles from an identity provider).
- `GET /api/patients` (list) still returns all patients' IDs and facilities. It was left as is, and it is an open gap.
- Semgrep flagged finding 3 only in the appointments/patients code. Other endpoints were not reviewed beyond these rules.
