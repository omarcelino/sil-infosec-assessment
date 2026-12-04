# Architecture — API Gateway, WAF and AI Guardrails

```mermaid
flowchart LR
    U[Users / Clinician portal / Partner systems] -->|HTTPS 443| CDN[Cloud edge: DDoS + TLS termination]
    CDN --> WAF[WAF<br/>ModSecurity + OWASP CRS]
    WAF --> GW[API Gateway - Kong<br/>authN, rate limit, size limit,<br/>correlation ID, security headers]
    IdP[Identity Provider<br/>Keycloak / Entra ID - OIDC] -. JWT validation / JWKS .-> GW

    subgraph INTERNAL[Private subnet - no internet route]
        P[Patients API]
        A[Appointments API]
        AIG[AI Guardrail Proxy<br/>prompt-injection filter<br/>PHI block / PII redact<br/>output PII stripping]
        DB[(PostgreSQL<br/>encrypted at rest, TLS,<br/>least-privilege roles)]
        V[Secrets Vault]
    end

    GW --> P
    GW --> A
    GW --> AIG
    P --> DB
    A --> DB
    P -.-> V
    A -.-> V

    AIG -->|only allowed egress<br/>via NAT + egress firewall allow-list| LLM[Enterprise LLM<br/>Azure OpenAI / Bedrock<br/>zero data retention]

    WAF -- audit log --> SIEM[Wazuh SIEM]
    GW -- access log --> SIEM
    AIG -- guardrail events --> SIEM
    EP[Endpoints - Sysmon DNS / FIM] -- Shadow AI + ransomware --> SIEM
```

## Request flows
1. **Normal API call:** client → WAF (CRS anomaly scoring blocks SQLi/XSS/RCE patterns) → Kong (verifies credential, applies per-consumer rate limit, adds `X-Request-ID`) → service on the private network → DB.
2. **Enterprise AI call:** internal tool → WAF → Kong (stricter rate limit: 10/min) → AI guardrail proxy → (if clean) enterprise LLM → response PII-stripped → caller. Every decision is logged to the SIEM with entity *types* only, never the values.
3. **Direct consumer-LLM access** (Shadow AI): blocked at the egress firewall / DNS filter, and detected in the SIEM from Sysmon DNS events.

## Lab vs production
| Concern | Lab (this repo) | Production |
|---|---|---|
| Auth | Kong key-auth | OIDC JWT from Keycloak/Entra ID; mTLS service-to-service |
| WAF | ModSecurity + CRS container | Same in-cluster, or cloud WAF (AWS WAF / Azure Front Door) with CRS-equivalent managed rules |
| LLM | Mock LLM | Azure OpenAI / AWS Bedrock in-region, private endpoint, no training on data |
| Injection detection | Regex heuristics | Heuristics + classifier (e.g. Prompt Guard / LLM Guard) |
| Network isolation | Docker `internal: true` network | Private subnets, security groups, egress firewall allow-list |
