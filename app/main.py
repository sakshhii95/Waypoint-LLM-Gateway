from fastapi import FastAPI, HTTPException

from app.providers.fake import FakeProvider
from app.schemas import ChatRequest, ChatResponse

app = FastAPI(title="LLM Gateway")

provider = FakeProvider()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/v1/chat/completions", response_model=ChatResponse)
async def chat(req: ChatRequest):
    try:
        return await provider.complete(req)
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))