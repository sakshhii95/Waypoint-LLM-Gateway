import logging

from fastapi import FastAPI, HTTPException

from app.providers.fake import FakeProvider
from app.routing.router import AllProvidersFailed, Router
from app.schemas import ChatRequest, ChatResponse

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="LLM Gateway")

router = Router(
    providers=[
        FakeProvider("primary", fail=True),  # pretend this one is down
        FakeProvider("secondary"),
        FakeProvider("local"),
    ],
    timeout=5.0,
    retries=1,
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/v1/chat/completions", response_model=ChatResponse)
async def chat(req: ChatRequest):
    try:
        return await router.complete(req)
    except AllProvidersFailed as e:
        raise HTTPException(status_code=502, detail=e.errors)