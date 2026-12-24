from pydantic import BaseModel


class Message(BaseModel):
    role: str  # "user", "assistant" or "system"
    content: str


class ChatRequest(BaseModel):
    model: str = "fake-model"
    messages: list[Message]


class Choice(BaseModel):
    index: int = 0
    message: Message
    finish_reason: str = "stop"


class ChatResponse(BaseModel):
    model: str
    provider: str
    choices: list[Choice]