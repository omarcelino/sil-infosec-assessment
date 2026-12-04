# README steps 2 and 3, re-run on branch remediation @ 5e5c618, 2026-12-04
# Keys are read from the shell and not printed. Status lines and response bodies shown.

## Step 2
no key:      401  (expect 401)
with key:    200  (expect 200)
SQLi:        403  (expect 403, WAF)
rate limit:  200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 200 429 429 429 429 429 429 
             200s: 59  429s: 6  (expect 200s then 429s)

## Step 3
# allowed
{"id":"mock-1","object":"chat.completion","model":"mock","choices":[{"index":0,"message":{"role":"assistant","content":"You asked: 'Summarise our triage SOP'. For follow-up, contact Dr. <PERSON> at <EMAIL_ADDRESS> or <KE
# prompt injection (expect 403)
{"detail":"Blocked by AI policy (prompt injection). Ref afc91a2e-0288-4424-b36b-78940fbde22b"} [HTTP 403]
# secret (expect 403)
{"detail":"Blocked by AI policy (sensitive data). Ref a604866d-0e76-4243-9325-49ca4df25443"} [HTTP 403]
# PHI (expect 403)
{"detail":"Blocked by AI policy (sensitive data). Ref 592b7548-cdc4-409a-8a85-1d840d42f2c5"} [HTTP 403]
# PII redacted (expect 200, output redacted)
{"id":"mock-1","object":"chat.completion","model":"mock","choices":[{"index":0,"message":{"role":"assistant","content":"You asked: 'Email <PERSON> at <EMAIL_ADDRESS> about his booking'. For follow-up, contact Dr. <PERSON> at <EMAIL_ADDRESS> or <KE_PHONE>."},"f
