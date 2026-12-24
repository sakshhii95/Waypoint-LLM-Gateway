# Waypoint: LLM Gateway with Fallback Routing

An OpenAI-compatible API gateway built with FastAPI. It sends chat requests to
multiple LLM providers through one endpoint and automatically falls back to the
next provider when one fails, times out, or is rate-limited.

**Status: in progress**

## Why this exists

Apps that depend on a single LLM provider go down when that provider does.
Waypoint sits in front of the providers, so the app talks to one API and the
gateway handles retries, failover, rate limiting and monitoring.

## How it works

```
Client --> Waypoint gateway --> Groq (primary)
            |                --> Google Gemini (secondary)
            |-- rate limiter (token bucket)
            |-- /metrics (Prometheus)
```

1. The client sends an OpenAI-style request to `POST /v1/chat/completions`.
2. The rate limiter checks the client's token bucket. An empty bucket returns
   `429` with a `Retry-After` header.
3. The router tries the first provider with a timeout.
4. On an error or timeout, it retries with exponential backoff.
5. If retries are used up, it falls back to the next provider.
6. If every provider fails, the gateway returns a `502` listing each provider's error.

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
- Per-client rate limiting with a token bucket (in-memory), HTTP 429 with `Retry-After`
- Prometheus metrics at `/metrics`: per-provider request counts by outcome,
  latency histograms, fallback counter, rate-limit counter
- Unit tests for the token bucket (`python -m pytest -v`)
- Provider errors are logged with the provider's own error message

Planned:
- Move rate limiting to Redis so limits are shared across instances and survive restarts
- Docker Compose setup with Prometheus and Grafana dashboard
- Local Ollama provider as a last-resort fallback
- Load test that disables a provider mid-run and records the failover

## Project structure

```
app/
  main.py                    FastAPI app, rate limiting, /metrics
  schemas.py                 Request and response models
  providers/
    base.py                  Provider interface
    groq_provider.py         Groq (OpenAI-compatible API)
    gemini_provider.py       Gemini adapter
    fake.py                  Fake provider for simulating failures
  routing/
    router.py                Fallback, retries, backoff, timeouts, metrics
  ratelimit/
    token_bucket.py          In-memory token bucket
  observability/
    metrics.py               Prometheus counters and histograms
tests/
  test_ratelimit.py          Token bucket tests
```

## Run locally

Requirements: Python 3.10+, and free API keys from
[Groq](https://console.groq.com) and [Google AI Studio](https://aistudio.google.com/apikey).

```
git clone https://github.com/sakshhii95/Waypoint-LLM-Gateway.git
cd Waypoint-LLM-Gateway
python -m venv .venv
.venv\Scripts\activate
pip install fastapi uvicorn httpx pydantic python-dotenv prometheus-client pytest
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
Metrics are at http://127.0.0.1:8000/metrics.

## Try the failover

1. Set `GROQ_API_KEY=wrong` in `.env` and restart the server.
2. Send the same request.
3. The log shows Groq failing and `Falling back from groq`, and the response
   comes back with `"provider": "gemini"`.
4. Open `/metrics`: `gateway_provider_requests_total{outcome="error",provider="groq"}`
   and `gateway_fallbacks_total{provider="groq"}` have increased.

## Try the rate limit

The default limit is a burst of 5 requests, then one request every 5 seconds per
client. Send 6 requests quickly: the sixth returns `429 Rate limit exceeded`.

## Notes

- Model names are set in each provider class. Providers retire models often, so
  change the default if you get a `404` (the error text from the provider
  appears in the log).
- Rate limit buckets and metrics live in memory and reset when the server
  restarts. Redis is planned for the rate limiter.
- `.env` is listed in `.gitignore`. Never commit API keys.