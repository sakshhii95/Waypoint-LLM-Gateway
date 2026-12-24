import asyncio
import logging

from app.providers.base import Provider
from app.schemas import ChatRequest, ChatResponse

logger = logging.getLogger("gateway.router")


class AllProvidersFailed(Exception):
    def __init__(self, errors: dict[str, str]):
        self.errors = errors
        super().__init__(f"All providers failed: {errors}")


class Router:
    def __init__(self, providers: list[Provider], timeout: float = 5.0, retries: int = 1):
        self.providers = providers  # tried in order: first = primary
        self.timeout = timeout      # seconds to wait per attempt
        self.retries = retries      # extra attempts per provider

    async def complete(self, request: ChatRequest) -> ChatResponse:
        errors: dict[str, str] = {}
        for provider in self.providers:
            for attempt in range(self.retries + 1):
                try:
                    return await asyncio.wait_for(
                        provider.complete(request), timeout=self.timeout
                    )
                except Exception as e:
                    errors[provider.name] = str(e) or type(e).__name__
                    logger.warning(
                        "%s failed (attempt %d): %s",
                        provider.name, attempt + 1, errors[provider.name],
                    )
                    if attempt < self.retries:
                        await asyncio.sleep(0.2 * 2**attempt)  # backoff: 0.2s, 0.4s...
            logger.warning("Falling back from %s", provider.name)
        raise AllProvidersFailed(errors)