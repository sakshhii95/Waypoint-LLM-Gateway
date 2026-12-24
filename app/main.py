import logging

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException

from app.providers.fake import FakeProvider
from app.providers.groq_provider import GroqProvider
from app.routing.router import AllProvidersFailed, Router
from app.schemas import ChatRequest, ChatResponse

load_dotenv()  # reads GROQ_API_KEY from .env
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="LLM Gateway")

router = Router(
    providers=[
        GroqProvider(),           # real primary
        FakeProvider("backup"),   # temporary stand-in, replaced by Gemini/Ollama later
    ],
    timeout=15.0,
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