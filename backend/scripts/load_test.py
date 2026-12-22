"""Authenticated ConversationRelay WebSocket load test for controlled staging environments."""
import asyncio
import json
import os
import re
import statistics
import time
import uuid

from twilio.request_validator import RequestValidator
import websockets

WS_URL = os.getenv("LOAD_TEST_WS_URL", "").strip()
DRIVER_PHONE = os.getenv("LOAD_TEST_DRIVER_PHONE", "").strip()
TWILIO_AUTH_TOKEN = os.getenv("LOAD_TEST_TWILIO_AUTH_TOKEN", "")


async def call_once(index: int):
    call_sid = "CA" + uuid.uuid4().hex
    signature = RequestValidator(TWILIO_AUTH_TOKEN).compute_signature(WS_URL, {})
    headers = {"X-Twilio-Signature": signature}
    async with websockets.connect(
        WS_URL,
        additional_headers=headers,
        open_timeout=10,
        close_timeout=3,
        max_size=16384,
    ) as socket:
        await socket.send(json.dumps({
            "type": "setup",
            "callSid": call_sid,
            "from": DRIVER_PHONE,
        }))
        started = time.perf_counter()
        await socket.send(json.dumps({
            "type": "prompt",
            "last": True,
            "voicePrompt": "I am empty in Gulu, heading to Kampala tomorrow, twenty tonnes.",
        }))
        response = json.loads(await asyncio.wait_for(socket.recv(), timeout=8))
        latency_ms = (time.perf_counter() - started) * 1000
        token = str(response.get("token", ""))
        unavailable = any(marker in token.lower() for marker in (
            "temporarily unavailable",
            "trouble checking loads",
            "cannot safely reserve",
        ))
        return {
            "index": index,
            "latency_ms": latency_ms,
            "response": token,
            "valid": response.get("type") == "text" and bool(token) and not unavailable,
        }


async def main():
    if not WS_URL.startswith("wss://"):
        raise SystemExit("Set LOAD_TEST_WS_URL to the exact staging WSS URL.")
    if not re.fullmatch(r"\+[1-9]\d{7,14}", DRIVER_PHONE):
        raise SystemExit("Set LOAD_TEST_DRIVER_PHONE to a controlled E.164 test handset.")
    if not TWILIO_AUTH_TOKEN:
        raise SystemExit("Set LOAD_TEST_TWILIO_AUTH_TOKEN; the test signs its WSS handshakes.")

    results = await asyncio.gather(*(call_once(i) for i in range(20)), return_exceptions=True)
    successes = [result for result in results if isinstance(result, dict) and result["valid"]]
    invalid = [result for result in results if isinstance(result, dict) and not result["valid"]]
    failures = [result for result in results if isinstance(result, BaseException)]
    if successes:
        values = [result["latency_ms"] for result in successes]
        print(json.dumps({
            "concurrency": 20,
            "valid_responses": len(successes),
            "invalid_responses": len(invalid),
            "connection_or_protocol_failures": len(failures),
            "latency_ms": {
                "min": round(min(values), 1),
                "mean": round(statistics.mean(values), 1),
                "p50": round(statistics.median(values), 1),
                "p95": round(sorted(values)[max(0, int(len(values) * .95) - 1)], 1),
                "max": round(max(values), 1),
            },
            "target_ms": 1500,
            "sample_responses": [result["response"][:180] for result in successes[:3]],
        }, indent=2))
    if invalid:
        print("Invalid response samples:", [item["response"][:180] for item in invalid[:3]])
    if failures:
        print("Failure types:", [type(error).__name__ for error in failures])
    if len(successes) != 20 or max((r["latency_ms"] for r in successes), default=0) > 1500:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
