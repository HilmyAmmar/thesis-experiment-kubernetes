import argparse
import asyncio
import sys
import time


async def attempt(host, port, timeout_s):
    start = time.time_ns()
    try:
        _, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout_s)
        writer.close()
        result = "ok"
    except (OSError, asyncio.TimeoutError):
        result = "fail"
    elapsed = (time.time_ns() - start) / 1e6
    return start // 1_000_000, elapsed, result


async def main():
    p = argparse.ArgumentParser()
    p.add_argument("host")
    p.add_argument("port", type=int)
    p.add_argument("--interval", type=float, default=20, help="ms antar percobaan")
    p.add_argument("--timeout", type=float, default=200, help="ms batas connect")
    p.add_argument("--duration", type=float, default=8, help="detik total")
    p.add_argument("--count", type=int, default=0, help="jumlah percobaan (0 = pakai duration)")
    a = p.parse_args()

    timeout_s = a.timeout / 1000
    if a.count == 1:
        _, _, result = await attempt(a.host, a.port, timeout_s)
        print(result)
        return 0 if result == "ok" else 1

    n = a.count or int(a.duration * 1000 / a.interval)
    print(f"PROBE_START {time.time_ns() // 1_000_000}", file=sys.stderr, flush=True)
    t0 = time.monotonic()
    tasks = []
    for i in range(n):
        delay = t0 + i * a.interval / 1000 - time.monotonic()
        if delay > 0:
            await asyncio.sleep(delay)
        tasks.append(asyncio.create_task(attempt(a.host, a.port, timeout_s)))
    print("start_ms,elapsed_ms,result")
    for start, elapsed, result in await asyncio.gather(*tasks):
        print(f"{start},{elapsed:.2f},{result}")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
