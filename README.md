# Waypoint: LLM Gateway with Fallback Routing

An OpenAI-compatible API gateway built with FastAPI. It sends chat requests to
multiple LLM providers through one endpoint and automatically falls back to the
next provider when one fails, times out, or is rate-limited.

**Status: in progress**

## Why this exists

Apps that depend on a single LLM provider go down when that provider does.
Waypoint sits in front of the providers, so the app talks to one API and the
gateway handles retries and failover.

## How it works

```
Client --> Waypoint gateway --> Groq (primary)
                            --> Google Gemini (secondary)
```

1. The client sends an OpenAI-style request to `POST /v1/chat/completions`.
2. The router tries the first provider with a timeout.
3. On an error or timeout, it retries with exponential backoff.
4. If retries are used up, it falls back to the next provider.
5. If every provider fails, the gateway returns a `502` listing each provider's error.

Each provider implements one interface (`complete(request) -> response`), so a
new backend can be added without changing the API or the router. The Gemini
provider is an adapter that translates between the OpenAI-style request format
and Gemini's different one.

## Features

Done:
- OpenAI-compatible endpoint: `POST /v1/chat/completions`
- Provider interface with Groq and Google Gemini providers
- Fallback router with per-attempt timeouts, retries and exponential backoff
- Failover verified by disabling the primary provider (invalid key) and
  confirming that the secondary answers
- Provider errors are logged with the provider's own error message

Planned:
- Per-key rate limiting (token bucket)
- Prometheus metrics and Grafana dashboard (latency, errors, token usage)
- Local Ollama provider as a last-resort fallback
- Docker Compose setup
- Load test that disables a provider mid-run and records the failover

## Project structure

```
app/
  main.py                    FastAPI app and router setup
  schemas.py                 Request and response models
  providers/
    base.py                  Provider interface
    groq_provider.py         Groq (OpenAI-compatible API)
    gemini_provider.py       Gemini adapter
    fake.py                  Fake provider for simulating failures
  routing/
    router.py                Fallback, retries, backoff and timeouts
```

## Run locally

Requirements: Python 3.10+, and free API keys from
[Groq](https://console.groq.com) and [Google AI Studio](https://aistudio.google.com/apikey).

```
git clone https://github.com/sakshhii95/Waypoint-LLM-Gateway.git
cd Waypoint-LLM-Gateway
python -m venv .venv
.venv\Scripts\activate
pip install fastapi uvicorn httpx pydantic python-dotenv
```

Create a `.env` file in the project root:

```
GROQ_API_KEY=your-groq-key
GEMINI_API_KEY=your-gemini-key
```

Start the server:

```
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs and try `POST /v1/chat/completions` with:

```json
{"messages": [{"role": "user", "content": "Say hello in one sentence"}]}
```

The response includes a `provider` field showing which provider answered.

## Try the failover

1. Set `GROQ_API_KEY=wrong` in `.env` and restart the server.
2. Send the same request.
3. The log shows Groq failing and `Falling back from groq`, and the response
   comes back with `"provider": "gemini"`.

## Notes

- Model names are set in each provider class. Providers retire models often, so
  change the default if you get a `404` (the error text from the provider
  appears in the log).
- `.env` is listed in `.gitignore`. Never commit API keys.