"""Stand-in for an OpenAI-compatible enterprise LLM. Deliberately returns PII
so you can demo the output guardrail stripping it."""
from fastapi import FastAPI, Request

app = FastAPI()


@app.post("/v1/chat/completions")
async def completions(request: Request):
    body = await request.json()
    last = body.get("messages", [{}])[-1].get("content", "")
    reply = (f"You asked: '{last[:200]}'. For follow-up, contact Dr. Jane Wanjiku "
             f"at jane.wanjiku@example.com or 0712345678.")
    return {"id": "mock-1", "object": "chat.completion", "model": "mock",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": reply}, "finish_reason": "stop"}]}
