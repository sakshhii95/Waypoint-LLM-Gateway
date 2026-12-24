import logging

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.observability.metrics import RATE_LIMITED
from app.providers.gemini_provider import GeminiProvider
from app.providers.groq_provider import GroqProvider
from app.ratelimit.token_bucket import TokenBucketLimiter
from app.routing.router import AllProvidersFailed, Router
from app.schemas import ChatRequest, ChatResponse

load_dotenv()
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="LLM Gateway")

router = Router(
    providers=[
        GroqProvider(),    # primary
        GeminiProvider(),  # secondary
    ],
    timeout=15.0,
    retries=1,
)

# burst of 5 requests, then 1 request every 5 seconds (low for easy testing)
limiter = TokenBucketLimiter(capacity=5, refill_per_sec=0.2)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/v1/chat/completions", response_model=ChatResponse)
async def chat(req: ChatRequest, request: Request):
    # identify the client by API key header, or by IP address if none is sent
    client_id = request.headers.get("x-api-key") or (
        request.client.host if request.client else "unknown"
    )
    allowed, retry_after = limiter.allow(client_id)
    if not allowed:
        RATE_LIMITED.inc()
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(int(retry_after) + 1)},
        )
    try:
        return await router.complete(req)
    except AllProvidersFailed as e:
        raise HTTPException(status_code=502, detail=e.errors)