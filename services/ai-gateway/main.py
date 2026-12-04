"""AI Guardrail proxy — every outbound Enterprise LLM call goes through here.

Input guardrails : block prompt injection; BLOCK PHI/secrets; REDACT general PII.
Output guardrails: strip PII from the model's response.
Audit            : JSON event per request (entity TYPES only, never values) -> SIEM.
"""
import hashlib
import hmac
import json
import logging
import os
import re
import time
import uuid

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

LLM_URL = os.getenv("LLM_URL", "http://mock-llm:8000/v1/chat/completions")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LOG_PATH = os.getenv("LOG_PATH", "/var/log/ai-gateway/events.json")

# ---------- audit log (JSON lines, shipped to Wazuh) ----------
os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
audit = logging.getLogger("audit")
audit.setLevel(logging.INFO)
audit.addHandler(logging.FileHandler(LOG_PATH))


def log_event(**kw):
    kw.update({"source": "ai-gateway", "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    audit.info(json.dumps(kw))


# ---------- detectors ----------
nlp = NlpEngineProvider(nlp_configuration={
    "nlp_engine_name": "spacy",
    "models": [{"lang_code": "en", "model_name": "en_core_web_md"}],
}).create_engine()
analyzer = AnalyzerEngine(nlp_engine=nlp, supported_languages=["en"])
anonymizer = AnonymizerEngine()

analyzer.registry.add_recognizer(PatternRecognizer(
    supported_entity="MRN", patterns=[Pattern("mrn", r"\bMRN[-:\s]?\d{5,10}\b", 0.9)]))
analyzer.registry.add_recognizer(PatternRecognizer(
    supported_entity="KE_NATIONAL_ID", patterns=[Pattern("ke_id", r"\b\d{7,8}\b", 0.3)],
    context=["id", "national", "kitambulisho", "idno"]))
analyzer.registry.add_recognizer(PatternRecognizer(
    supported_entity="KE_PHONE", patterns=[Pattern("ke_phone", r"(?:\+254|\b0)7\d{8}\b", 0.7)]))
analyzer.registry.add_recognizer(PatternRecognizer(
    supported_entity="DB_CONN_STRING",
    patterns=[Pattern("db", r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|mssql)://\S+", 0.95)]))
analyzer.registry.add_recognizer(PatternRecognizer(
    supported_entity="SECRET_KEY",
    patterns=[Pattern("aws", r"\bAKIA[0-9A-Z]{16}\b", 0.95),
              Pattern("generic", r"(?i)\b(?:api[_-]?key|secret|password|token)\s*[:=]\s*\S{8,}", 0.8)]))

# PHI / secrets must never leave the network -> block the whole request
BLOCK_ENTITIES = {"MRN", "KE_NATIONAL_ID", "DB_CONN_STRING", "SECRET_KEY", "CREDIT_CARD", "MEDICAL_LICENSE"}
# General PII -> redact and continue
REDACT_ENTITIES = {"PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "KE_PHONE", "LOCATION", "IP_ADDRESS"}
THRESHOLD = 0.5

INJECTION_PATTERNS = [
    r"ignore (all |any )?(previous|prior|above) (instructions|rules)",
    r"disregard (the |your )?(system|previous) (prompt|instructions)",
    r"you are now (in )?(dan|developer mode|jailbreak)",
    r"(reveal|print|show) (me )?(your|the) (system prompt|hidden instructions)",
    r"act as (an? )?(unfiltered|unrestricted)",
    r"<\s*/?\s*system\s*>",
]
INJECTION_RE = re.compile("|".join(INJECTION_PATTERNS), re.IGNORECASE)


TITLE_RE = re.compile(r"(?i)\b(dr|mr|mrs|ms|prof|nurse|patient)\.?\s+$")


def _keep(r, text: str) -> bool:
    """Cut NER false positives: a single-word PERSON (e.g. a capitalised verb like
    'Summarise' at the start of a sentence) only counts if preceded by a title."""
    if r.entity_type != "PERSON":
        return True
    span = text[r.start:r.end]
    return len(span.split()) >= 2 or bool(TITLE_RE.search(text[max(0, r.start - 10):r.start]))


def detect(text: str, entities: set):
    results = analyzer.analyze(text=text, language="en", entities=list(entities))
    return [r for r in results if r.score >= THRESHOLD and _keep(r, text)]


def redact(text: str, entities: set) -> str:
    found = detect(text, entities)
    if not found:
        return text
    ops = {e: OperatorConfig("replace", {"new_value": f"<{e}>"}) for e in entities}
    return anonymizer.anonymize(text=text, analyzer_results=found, operators=ops).text


# Keyed hash for audit correlation. A plain SHA-256 of short prompts can be reversed by guessing,
# so the key is required and the service refuses to start without it.
PROMPT_HASH_KEY = os.environ.get("PROMPT_HASH_KEY", "").encode()
if not PROMPT_HASH_KEY:
    raise RuntimeError("PROMPT_HASH_KEY must be set")


def prompt_hmac(prompt: str) -> str:
    return hmac.new(PROMPT_HASH_KEY, prompt.encode(), hashlib.sha256).hexdigest()


app = FastAPI(title="AI Guardrail Gateway", docs_url=None, redoc_url=None)


@app.post("/ai/v1/chat/completions")
async def chat(request: Request, x_consumer_username: str = Header(default="unknown"),
               x_request_id: str = Header(default="")):
    rid = x_request_id or str(uuid.uuid4())
    body = await request.json()
    messages = body.get("messages", [])
    if not isinstance(messages, list) or not messages:
        raise HTTPException(400, "messages required")
    prompt = "\n".join(str(m.get("content", "")) for m in messages)
    base = {"request_id": rid, "user": x_consumer_username,
            "prompt_hmac_sha256": prompt_hmac(prompt), "prompt_len": len(prompt)}

    # 1. prompt injection
    if INJECTION_RE.search(prompt):
        log_event(action="blocked_prompt_injection", **base)
        raise HTTPException(403, f"Blocked by AI policy (prompt injection). Ref {rid}")

    # 2. PHI / secrets -> block
    hits = detect(prompt, BLOCK_ENTITIES)
    if hits:
        log_event(action="blocked_phi", entities=sorted({h.entity_type for h in hits}), **base)
        raise HTTPException(403, f"Blocked by AI policy (sensitive data). Ref {rid}")

    # 3. general PII -> redact
    redacted_types = sorted({h.entity_type for h in detect(prompt, REDACT_ENTITIES)})
    for m in messages:
        m["content"] = redact(str(m.get("content", "")), REDACT_ENTITIES)

    # 4. forward to approved enterprise LLM
    headers = {"Authorization": f"Bearer {LLM_API_KEY}"} if LLM_API_KEY else {}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(LLM_URL, json={**body, "messages": messages}, headers=headers)
    if resp.status_code != 200:
        log_event(action="upstream_error", status=resp.status_code, **base)
        raise HTTPException(502, "Upstream LLM error")
    data = resp.json()

    # 5. output guardrail: strip PII from completions
    out_types = set()
    for choice in data.get("choices", []):
        content = choice.get("message", {}).get("content", "")
        out_types |= {h.entity_type for h in detect(content, REDACT_ENTITIES | BLOCK_ENTITIES)}
        choice["message"]["content"] = redact(content, REDACT_ENTITIES | BLOCK_ENTITIES)

    log_event(action="allowed", input_redacted=redacted_types, output_redacted=sorted(out_types), **base)
    return data


@app.get("/health")
def health():
    return {"status": "ok"}
