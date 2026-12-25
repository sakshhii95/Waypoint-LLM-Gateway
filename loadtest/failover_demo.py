import asyncio
import os
import sys
import time
from collections import Counter

import httpx

BASE = os.getenv("GATEWAY_URL", "http://127.0.0.1:8000")
INTERVAL = float(os.getenv("INTERVAL", "4"))  # seconds between requests
PHASE = float(os.getenv("PHASE", "40"))       # seconds per phase
BODY = {"messages": [{"role": "user", "content": "Reply with one short sentence."}]}


async def set_outage(client: httpx.AsyncClient, name: str, down: bool) -> None:
    r = await client.post(
        f"{BASE}/admin/outage/{name}", params={"down": str(down).lower()}
    )
    r.raise_for_status()


async def send(client: httpx.AsyncClient, i: int, phase: str, results: list) -> None:
    start = time.perf_counter()
    try:
        r = await client.post(
            f"{BASE}/v1/chat/completions",
            json=BODY,
            headers={"x-api-key": f"loadtest-{i}"},  # separate rate-limit bucket per request
            timeout=60,
        )
        provider = r.json()["provider"] if r.status_code == 200 else f"error {r.status_code}"
    except Exception:
        provider = "error (connection)"
    latency = time.perf_counter() - start
    results.append((phase, provider, latency))
    print(f"[{phase:<9}] request {i:>3} -> {provider:<12} {latency:5.2f}s")


def summarize(results: list) -> None:
    print("\n=== Summary ===")
    total = len(results)
    ok = sum(1 for _, p, _ in results if not p.startswith("error"))
    print(f"Total requests: {total}   Succeeded: {ok}   Success rate: {100 * ok / total:.1f}%")
    for phase in ("healthy", "outage", "recovered"):
        rows = [r for r in results if r[0] == phase]
        if not rows:
            continue
        counts = Counter(p for _, p, _ in rows)
        avg = sum(l for _, _, l in rows) / len(rows)
        print(f"{phase:<10} {dict(counts)}   avg latency {avg:.2f}s")


async def main() -> None:
    results: list = []
    tasks: list = []
    i = 0
    async with httpx.AsyncClient() as client:
        try:
            for phase, groq_down in (("healthy", False), ("outage", True), ("recovered", False)):
                try:
                    await set_outage(client, "groq", groq_down)
                except httpx.HTTPError as e:
                    sys.exit(f"Could not reach the admin switch ({e}). Is ENABLE_ADMIN=1 set and the gateway running?")
                print(f"--- phase: {phase} (groq {'DOWN' if groq_down else 'up'}) ---")
                end = time.monotonic() + PHASE
                while time.monotonic() < end:
                    i += 1
                    tasks.append(asyncio.create_task(send(client, i, phase, results)))
                    await asyncio.sleep(INTERVAL)
            await asyncio.gather(*tasks)
        finally:
            try:
                await set_outage(client, "groq", False)  # always leave groq healthy
            except httpx.HTTPError:
                pass
    summarize(results)


asyncio.run(main())