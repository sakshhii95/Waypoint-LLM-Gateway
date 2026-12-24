from prometheus_client import Counter, Histogram

# one count per provider attempt, labelled by outcome
PROVIDER_REQUESTS = Counter(
    "gateway_provider_requests_total",
    "Provider attempts by outcome",
    ["provider", "outcome"],  # outcome: success | error
)

# how long each provider attempt took
PROVIDER_LATENCY = Histogram(
    "gateway_provider_latency_seconds",
    "Latency of provider attempts",
    ["provider"],
)

# how often the gateway gave up on a provider and moved to the next one
FALLBACKS = Counter(
    "gateway_fallbacks_total",
    "Times the router fell back from a provider",
    ["provider"],
)

# requests rejected by the rate limiter
RATE_LIMITED = Counter(
    "gateway_rate_limited_total",
    "Requests rejected with HTTP 429",
)