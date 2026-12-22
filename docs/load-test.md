# Load testing

The target is 20 simultaneous ConversationRelay WebSocket sessions with backend prompt-to-token latency below 1.5 seconds. This target is not yet measured by the repository itself.

## Prerequisites
1. Deploy a staging stack close to the proposed production configuration.
2. Seed enough open loads for the scripted Gulu-to-Kampala searches. Use controlled data and controlled numbers only.
3. Keep `TWILIO_VALIDATE_SIGNATURE=true`. The script signs each WSS handshake using the configured Twilio auth token; it does not require disabling signature checks.
4. Install the backend development dependencies (`python -m pip install -e ".[dev]"`) so the supported `websockets` client is installed.
5. Set the exact externally visible WebSocket URL and a controlled E.164 caller number.

## Run
From `backend/` in PowerShell:
```powershell
$env:LOAD_TEST_WS_URL = "wss://your-api-domain.example/ws"
$env:LOAD_TEST_DRIVER_PHONE = "+256700000001"
$env:LOAD_TEST_TWILIO_AUTH_TOKEN = "<staging Twilio auth token>"
python -m scripts.load_test
```

The script signs the exact WSS URL with the Twilio request validator and opens 20 concurrent synthetic ConversationRelay sessions. It measures prompt-to-first-response latency separately from handshake time, validates that each response is a usable text response, and fails when fewer than 20 valid responses arrive or the maximum response latency exceeds 1.5 seconds.

## Evidence required
Capture p50/p95/p99, max latency, response validity, protocol errors, dropped sockets, DB pool wait, Redis errors, CPU/memory and SMS outbox age. Run reservation contention separately against PostgreSQL; assert one winner for the same load. Repeat with Gemini disabled and with Twilio SMS unavailable to verify graceful degradation.

Use a named deployment, date/time, configuration and commit SHA in the report. Synthetic WebSocket sessions do not replace a real Twilio PSTN call, real speech recognition, carrier SMS delivery or a handset reconnect acceptance test. Do not report the target as achieved without measured evidence.
