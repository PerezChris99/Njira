# Backlog

| Priority | Item | Re-entry condition |
|---|---|---|
| P1 | Prove simultaneous reservation safety with PostgreSQL sessions. | Before any public demonstration that implies concurrency is verified. |
| P1 | Run backend tests, frontend production build, Docker Compose config validation and migration checks. | Before declaring the software build accepted. |
| P1 | Run the 20-call end-to-end latency/load test against staging and publish p50/p95/p99 evidence. | After staging URL, Redis, database and controlled test calls are configured. |
| P1 | Reconcile SMS records in `uncertain` state against Twilio Message SID/status before any manual retry. | Required whenever a request times out after it may have reached Twilio. |
| P1 | Obtain Twilio number, credentials, ConversationRelay enablement and test destination approvals. | Before live phone demo. |
| P1 | Validate live WSS signature behavior behind the chosen hosting proxy. | Before connecting real calls. |
| P1 | Replace sample shipper data with controlled test numbers and verify two-recipient SMS delivery. | Before demo recording. |
| P1 | Confirm the configured Gemini Flash model is available to the project API key and measure p95 extraction latency. | Before enabling Gemini on a live call. |
| P1 | Complete the 20-second Twilio number, call path and reconnect acceptance walkthrough on a real handset. | Before submitting the demo video. |
| P1 | Replace locally authored hero illustrations with appropriately licensed documentary images. | Before final cinematic demo recording. |
| P2 | Add shipper-specific accounts/roles rather than a single operator admin credential. | When more than one shipper organization is onboarded. |
| P2 | Add shipment cancellation and reservation expiry policies. | When marketplace cancellation workflows are defined. |
| P2 | Add audit-log retention and data subject deletion workflows. | Before production processing of non-test driver data. |
| P2 | Add a separate metrics/alerting sink for API, database, Redis and SMS backlog telemetry. | Before ongoing production operation. |
| P2 | Add multilingual prompts only after the English call flow is validated and voice requirements are funded. | After first controlled user testing. |
