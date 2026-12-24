import os

import httpx

from app.providers.base import Provider
from app.schemas import ChatRequest, ChatResponse, Choice, Message


class GroqProvider(Provider):
    def __init__(self, name: str = "groq", model: str = "openai/gpt-oss-20b"):
        self.name = name
        self.model = model
        self.url = "https://api.groq.com/openai/v1/chat/completions"

    async def complete(self, request: ChatRequest) -> ChatResponse:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY is not set")
        payload = {
            "model": self.model,
            "messages": [m.model_dump() for m in request.messages],
        }
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                self.url,
                headers={"Authorization": f"Bearer {api_key}"},
                json=payload,
            )
        if r.status_code != 200:
            # include Groq's own error message so failures are easy to diagnose
            raise RuntimeError(f"Groq {r.status_code}: {r.text[:200]}")
        content = r.json()["choices"][0]["message"]["content"]
        return ChatResponse(
            model=self.model,
            provider=self.name,
            choices=[Choice(message=Message(role="assistant", content=content))],
        )