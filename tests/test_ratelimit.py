from app.ratelimit.token_bucket import TokenBucketLimiter


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_blocks_after_capacity():
    limiter = TokenBucketLimiter(capacity=3, refill_per_sec=1, clock=FakeClock())
    results = [limiter.allow("a")[0] for _ in range(4)]
    assert results == [True, True, True, False]


def test_refills_over_time():
    clock = FakeClock()
    limiter = TokenBucketLimiter(capacity=3, refill_per_sec=1, clock=clock)
    for _ in range(3):
        limiter.allow("a")
    clock.t += 2  # two seconds pass -> two tokens back
    results = [limiter.allow("a")[0] for _ in range(3)]
    assert results == [True, True, False]


def test_clients_are_independent():
    limiter = TokenBucketLimiter(capacity=1, refill_per_sec=0.1, clock=FakeClock())
    assert limiter.allow("a")[0] is True
    assert limiter.allow("a")[0] is False
    assert limiter.allow("b")[0] is True