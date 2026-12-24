import os

import httpx

from app.providers.base import Provider
from app.schemas import ChatRequest, ChatResponse, Choice, Message


class GeminiProvider(Provider):
    def __init__(self, name: str = "gemini", model: str = "gemini-3.5-flash-lite"):
        self.name = name
        self.model = model
        self.url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent"
        )

    async def complete(self, request: ChatRequest) -> ChatResponse:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set")

        # Gemini's format differs from OpenAI's: roles are "user"/"model",
        # text lives in "parts", and system prompts go in "systemInstruction".
        contents = []
        system_parts = []
        for m in request.messages:
            if m.role == "system":
                system_parts.append({"text": m.content})
            else:
                role = "model" if m.role == "assistant" else "user"
                contents.append({"role": role, "parts": [{"text": m.content}]})

        payload: dict = {"contents": contents}
        if system_parts:
            payload["systemInstruction"] = {"parts": system_parts}

        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                self.url,
                headers={"x-goog-api-key": api_key},
                json=payload,
            )
        if r.status_code != 200:
            raise RuntimeError(f"Gemini {r.status_code}: {r.text[:200]}")

        data = r.json()
        content = data["candidates"][0]["content"]["parts"][0]["text"]
        return ChatResponse(
            model=self.model,
            provider=self.name,
            choices=[Choice(message=Message(role="assistant", content=content))],
        )