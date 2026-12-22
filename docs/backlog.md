# Backlog

| Priority | Item | Re-entry condition |
|---|---|---|
| P1 | Prove simultaneous reservation safety with 20 PostgreSQL sessions. | Before any public demonstration that implies concurrency is verified. |
| P1 | Run the 20-call end-to-end latency/load test against staging and publish p50/p95/p99 evidence. | After staging URL, Redis, database and test calls are configured. |
| P1 | Implement SMS outbox reconciliation for uncertain provider timeouts using provider status callbacks. | Before using SMS as a contractual booking confirmation. |
| P1 | Obtain Twilio number, credentials, ConversationRelay enablement and test destination approvals. | Before live phone demo. |
| P1 | Validate live WSS signature behavior behind the chosen hosting proxy. | Before connecting real calls. |
| P1 | Replace sample shipper data with controlled test numbers and verify two-recipient SMS delivery. | Before demo recording. |
| P2 | Add shipper-specific accounts/roles rather than a single operator admin credential. | When more than one shipper organization is onboarded. |
| P2 | Add shipment cancellation and reservation expiry policies. | When marketplace cancellation workflows are defined. |
| P2 | Add audit-log retention and data subject deletion workflows. | Before production processing of non-test driver data. |
| P2 | Add route/currency configuration and explicit pricing comparison rules for multi-currency corridors. | Before expanding beyond currency-consistent route markets. |
| P2 | Add multilingual prompts only after the English call flow is validated and voice requirements are funded. | After first controlled user testing. |
