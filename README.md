# Waypoint: LLM Gateway with Fallback Routing

An OpenAI-compatible API gateway built with FastAPI. It sends chat requests to
multiple LLM providers through one endpoint and automatically falls back to the
next provider when one fails, times out, or is rate-limited. It ships with
rate limiting, Prometheus metrics, Docker Compose (with Grafana) and a failover
load test.

## Why this exists

Apps that depend on a single LLM provider go down when that provider does.
Waypoint sits in front of the providers, so the app talks to one API and the
gateway handles retries, failover, rate limiting and monitoring.

## How it works

```
```mermaid
flowchart LR
    C[Client] --> API[FastAPI gateway<br/>main.py]
    API --> RL{Rate limiter<br/>token bucket}
    RL -- empty bucket --> R429[429 Too Many Requests]
    RL -- allowed --> RT[Fallback router<br/>timeouts, retries, backoff]
    RT --> G[Groq provider]
    RT -. fallback .-> M[Gemini provider]
    G --> GA[(Groq API)]
    M --> MA[(Gemini API)]
    RT -. records attempts .-> MET[Prometheus metrics<br/>/metrics]
    MET --> P[Prometheus] --> GR[Grafana dashboard]
```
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

- OpenAI-compatible endpoint: `POST /v1/chat/completions`
- Provider interface with Groq and Google Gemini providers
- Fallback router with per-attempt timeouts, retries and exponential backoff
- Per-client rate limiting with a token bucket (in-memory), HTTP 429 with `Retry-After`
- Prometheus metrics at `/metrics`: per-provider request counts by outcome,
  latency histograms, fallback counter, rate-limit counter
- Docker Compose setup: gateway, Prometheus and Grafana
- Failover load test with a simulated provider outage
- Unit tests for the token bucket

Planned:
- Move rate limiting to Redis so limits are shared across instances and survive restarts
- Circuit breaker, so a provider that is known to be down is skipped instead of retried on every request
- Unit tests for the router
- Local Ollama provider as a last-resort fallback

## Failover load test

`loadtest/failover_demo.py` sends one request every 4 seconds for 2 minutes in
three phases of 40 seconds: Groq healthy, Groq down (simulated outage), and
Groq recovered. The outage is triggered through a demo-only admin endpoint
(`ENABLE_ADMIN=1`), which makes the Groq provider raise an error.

Result of one run (30 requests):

| Phase | Provider that answered | Avg latency |
|---|---|---|
| Healthy | Groq 9, Gemini 1 (in flight when the outage began) | 2.03s |
| Outage | Gemini 10 | 6.24s |
| Recovered | Groq 10 | 1.28s |

All 30 requests succeeded. Latency rises during failover because Gemini's free
tier is slower than Groq and because each request first retries Groq. The test
is small (30 requests at a low rate) and the outage is simulated, so it shows
that failover works, not how much traffic the gateway can handle.

## Project structure

```
app/
  main.py                    FastAPI app, rate limiting, /metrics, demo admin switch
  schemas.py                 Request and response models
  providers/
    base.py                  Provider interface
    groq_provider.py         Groq (OpenAI-compatible API)
    gemini_provider.py       Gemini adapter
    chaos.py                 Wrapper that simulates a provider outage
    fake.py                  Fake provider for simulating failures
  routing/
    router.py                Fallback, retries, backoff, timeouts, metrics
  ratelimit/
    token_bucket.py          In-memory token bucket
  observability/
    metrics.py               Prometheus counters and histograms
loadtest/
  failover_demo.py           Failover load test
tests/
  test_ratelimit.py          Token bucket tests
Dockerfile
docker-compose.yml           Gateway, Prometheus, Grafana
prometheus.yml               Prometheus scrape config
requirements.txt
```

## Run with Docker (gateway, Prometheus, Grafana)

Requirements: Docker Desktop, and free API keys from
[Groq](https://console.groq.com) and [Google AI Studio](https://aistudio.google.com/apikey).

```
git clone https://github.com/sakshhii95/Waypoint-LLM-Gateway.git
cd Waypoint-LLM-Gateway
```

Create a `.env` file in the project root:

```
GROQ_API_KEY=your-groq-key
GEMINI_API_KEY=your-gemini-key
```

Start everything:

```
docker compose up --build
```

| Service | URL |
|---|---|
| Gateway (Swagger UI) | http://127.0.0.1:8000/docs |
| Metrics | http://127.0.0.1:8000/metrics |
| Prometheus | http://127.0.0.1:9090 |
| Grafana (login `admin` / `admin`) | http://127.0.0.1:3000 |

Try it in the Swagger UI with:

```json
{"messages": [{"role": "user", "content": "Say hello in one sentence"}]}
```

The response includes a `provider` field showing which provider answered.

### Grafana dashboard
![Grafana dashboard during a simulated Groq outage](docs/dashboard.png)

1. Add a Prometheus data source with the URL `http://prometheus:9090`.
2. Add panels with these queries:

| Panel | Query |
|---|---|
| Requests per second by provider | `sum by (provider, outcome) (rate(gateway_provider_requests_total[1m]))` |
| Fallbacks | `sum by (provider) (rate(gateway_fallbacks_total[1m]))` |
| Average latency | `sum by (provider) (rate(gateway_provider_latency_seconds_sum[1m])) / sum by (provider) (rate(gateway_provider_latency_seconds_count[1m]))` |
| Rate-limited requests | `sum(rate(gateway_rate_limited_total[1m]))` |


## Run without Docker

Requirements: Python 3.10+.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

## Try the failover

Option 1, with a wrong key: set `GROQ_API_KEY=wrong` in `.env` and restart the
gateway. The log shows Groq failing and `Falling back from groq`, and the
response comes back with `"provider": "gemini"`.

Option 2, with the load test: add `ENABLE_ADMIN=1` to `.env`, restart the
gateway, then run:

```
pip install httpx
python loadtest\failover_demo.py
```

## Try the rate limit

The default limit is a burst of 5 requests, then one request every 5 seconds per
client (identified by the `x-api-key` header, or the IP address). Send 6 requests
quickly: the sixth returns `429 Rate limit exceeded`.

## Tests

```
pip install pytest
python -m pytest -v
```

## Notes

- Model names are set in each provider class. Providers retire models often, so
  change the default if you get a `404` (the error text from the provider
  appears in the log).
- Rate limit buckets and metrics live in memory and reset when the gateway
  restarts. Redis is planned for the rate limiter.
- The admin outage endpoint is for demos only. Keep `ENABLE_ADMIN` unset
  anywhere the gateway is reachable by others.
- `.env` is listed in `.gitignore` and `.dockerignore`. Never commit API keys.