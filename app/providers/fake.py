import asyncio

from app.providers.base import Provider
from app.schemas import ChatRequest, ChatResponse, Choice, Message


class FakeProvider(Provider):
    def __init__(self, name: str = "fake", fail: bool = False, delay: float = 0.0):
        self.name = name
        self.fail = fail    # set True to simulate a provider outage
        self.delay = delay  # seconds, to simulate a slow provider

    async def complete(self, request: ChatRequest) -> ChatResponse:
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.fail:
            raise RuntimeError(f"{self.name} is down")
        last = request.messages[-1].content
        return ChatResponse(
            model=request.model,
            provider=self.name,
            choices=[Choice(message=Message(role="assistant", content=f"[{self.name}] You said: {last}"))],
        )