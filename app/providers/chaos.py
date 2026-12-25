from app.providers.base import Provider
from app.schemas import ChatRequest, ChatResponse


class ChaosProvider(Provider):
    """Wraps a real provider so an outage can be simulated for failover tests."""

    def __init__(self, inner: Provider):
        self.inner = inner
        self.name = inner.name
        self.down = False

    async def complete(self, request: ChatRequest) -> ChatResponse:
        if self.down:
            raise RuntimeError(f"{self.name} is down (simulated outage)")
        return await self.inner.complete(request)