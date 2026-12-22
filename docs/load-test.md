# Load testing

The target is 20 simultaneous ConversationRelay WebSocket sessions with backend prompt-to-token latency below 1.5 seconds. This target is not yet measured by the repository itself.

1. Deploy a staging stack close to the proposed production configuration.
2. Seed enough open loads; use controlled test phone numbers.
3. In a test-only environment, temporarily disable Twilio signature validation and use the load-test script's public WSS URL. Never disable signature validation in production.
4. Run `python -m scripts.load_test` from the backend image with `LOAD_TEST_WS_URL=wss://...`.
5. Capture prompt-to-first-response p50/p95/p99, errors, dropped sockets, DB pool wait, Redis errors and SMS outbox age.
6. Run reservation contention separately against PostgreSQL; assert one winner for the same load.
7. Repeat with Gemini disabled and with Twilio SMS unavailable to verify graceful degradation.

A target is only passed when the report is captured against a named deployment, date, configuration and commit. Do not report a target as achieved without measured evidence.
