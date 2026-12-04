# Evidence: pre-commit guards (README step 4)

## 1. Gitleaks blocks a fake database connection string

Commands run:

```bash
echo 'DB="postgres://admin:hunter2@db:5432/prod"' > leak.py
git add leak.py
git commit -m test
rm -f leak.py        # cleanup (file was unstaged and deleted afterwards)
```

Expected: commit blocked by the Gitleaks hook, with the custom `db-connection-string` rule matching.
Actual: commit rejected (exit code 1). The hook output is below.

```
Detect hardcoded secrets......................................................................Failed
- hook id: gitleaks
- exit code: 1

○
    │╲
    │ ○
    ○ ░
    ░    gitleaks

Finding:     DB="REDACTED://admin:hunter2@db:5432/prod
Secret:      REDACTED
RuleID:      db-connection-string
Entropy:     2.750000
Tags:        [db credentials]
File:        leak.py
Line:        1
Fingerprint: leak.py:db-connection-string:1

12:51PM INF 1 commits scanned.
12:51PM INF scan completed in 2.99ms
12:51PM WRN leaks found: 1

detect private key............................................................................Passed
check for added large files...................................................................Passed
check yaml................................................................(no files to check)Skipped
Check dependencies exist and are not brand-new (AI hallucination guard)...(no files to check)Skipped
```

Clean-up: `leak.py` was removed and unstaged. `git status` no longer lists it.

## 2. Dependency guard fails on a made-up package

Commands run:

```bash
cp services/patients-api/requirements.txt <scratch>/requirements.orig.txt   # backup, kept outside the repo
echo "fastapi-secure-auth-helperz==1.0" >> services/patients-api/requirements.txt
python scripts/check_hallucinated_deps.py services/*/requirements.txt
cp <backup> services/patients-api/requirements.txt                    # restored
```

Expected: `[FAIL]` for the made-up package ("not on PyPI"), exit code 1. The real packages should show `[OK]`.
Actual: exit code 1. The made-up package failed with "not on PyPI (possible hallucination)". The real packages passed.

```
[OK] services/ai-gateway/requirements.txt: fastapi - 2918 days old, 372 releases
[OK] services/ai-gateway/requirements.txt: uvicorn - 3468 days old, 205 releases
[OK] services/ai-gateway/requirements.txt: httpx - 2694 days old, 78 releases
[OK] services/ai-gateway/requirements.txt: presidio-analyzer - 2459 days old, 110 releases
[OK] services/ai-gateway/requirements.txt: presidio-anonymizer - 2125 days old, 46 releases
[OK] services/appointments-api/requirements.txt: fastapi - 2918 days old, 372 releases
[OK] services/appointments-api/requirements.txt: uvicorn - 3468 days old, 205 releases
[OK] services/mock-llm/requirements.txt: fastapi - 2918 days old, 372 releases
[OK] services/mock-llm/requirements.txt: uvicorn - 3468 days old, 205 releases
[OK] services/patients-api/requirements.txt: fastapi - 2918 days old, 372 releases
[OK] services/patients-api/requirements.txt: uvicorn - 3468 days old, 205 releases
[FAIL] services/patients-api/requirements.txt: fastapi-secure-auth-helperz - not on PyPI (possible hallucination)
```

Clean-up: `services/patients-api/requirements.txt` was restored byte-for-byte from the backup and contains only its original two lines.
