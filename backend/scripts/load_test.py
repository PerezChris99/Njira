"""ConversationRelay load test; run only against a staging/test deployment."""
import asyncio
import json
import os
import statistics
import time
import uuid
import websockets

WS_URL = os.getenv("LOAD_TEST_WS_URL", "")
DRIVER_PHONE = os.getenv("LOAD_TEST_DRIVER_PHONE", "")

async def call_once(index: int):
    call_sid = "CA" + uuid.uuid4().hex[:32]
    started = time.perf_counter()
    async with websockets.connect(WS_URL, open_timeout=10, close_timeout=3, max_size=16384) as socket:
        await socket.send(json.dumps({"type": "setup", "callSid": call_sid, "from": DRIVER_PHONE}))
        await socket.send(json.dumps({
            "type": "prompt", "last": True,
            "voicePrompt": "I am empty in Gulu, heading to Kampala tomorrow, twenty tonnes.",
        }))
        response = json.loads(await asyncio.wait_for(socket.recv(), timeout=8))
        latency_ms = (time.perf_counter() - started) * 1000
        return {"index": index, "latency_ms": latency_ms, "response": response.get("token", "")}

async def main():
    if not WS_URL.startswith("wss://"):
        raise SystemExit("Set LOAD_TEST_WS_URL to a staging WSS URL.")
    if not DRIVER_PHONE:
        raise SystemExit("Set LOAD_TEST_DRIVER_PHONE to a controlled test handset number.")
    results = await asyncio.gather(*(call_once(i) for i in range(20)), return_exceptions=True)
    successes = [result for result in results if isinstance(result, dict)]
    failures = [result for result in results if isinstance(result, BaseException)]
    if successes:
        values = [result["latency_ms"] for result in successes]
        print(json.dumps({
            "concurrency": 20, "successes": len(successes), "failures": len(failures),
            "latency_ms": {
                "min": round(min(values), 1), "mean": round(statistics.mean(values), 1),
                "p95": round(sorted(values)[max(0, int(len(values) * .95) - 1)], 1),
                "max": round(max(values), 1),
            },
            "target_ms": 1500,
            "responses": [result["response"][:180] for result in successes[:3]],
        }, indent=2))
    if failures:
        print("Failure types:", [type(error).__name__ for error in failures])
    if len(successes) != 20 or max((r["latency_ms"] for r in successes), default=0) > 1500:
        raise SystemExit(1)

if __name__ == "__main__":
    asyncio.run(main())
