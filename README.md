# Waypoint: LLM Gateway with Fallback Routing

An OpenAI-compatible API gateway built with FastAPI. It routes chat requests
across multiple LLM providers and automatically falls back when one fails.

**Status: in progress**

## Done
- FastAPI endpoint: `POST /v1/chat/completions`
- Provider interface (any LLM backend plugs in without changing the API)

## Planned
- Fallback router with timeouts and retries
- Real providers: Ollama, Groq, Gemini
- Redis rate limiting
- Prometheus metrics and Grafana dashboard
- Docker Compose and a failover load test

## Run locally
    python -m venv .venv
    .venv\Scripts\activate
    pip install fastapi uvicorn pydantic
    python -m uvicorn app.main:app --reload

Then open http://127.0.0.1:8000/docs