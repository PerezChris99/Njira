# Conversation design

Njira is a dispatcher. It asks one question at a time and does not turn the call into an open-ended chatbot.

1. Opening: “Njira. Where are you empty?”
2. Destination: “Where are you heading?”
3. Capacity: “How many tonnes can your truck carry?”
4. Pickup: “When can you pick up? Today, tomorrow, or another date?”
5. Offer: the agent reads database-backed cargo, weight, route, pickup time, market currency/price and shipper display name.
6. Confirmation: only an explicit affirmative after a specific offer proceeds.
7. Decline: exclude the current load and search again.
8. No match: the agent asks whether the driver consents to an SMS alert to the caller-ID number, identifying only the last four digits. It registers the number only after explicit yes. A no is respected and no alert is created.

The agent must not reveal a shipper phone number until a reservation is recorded and its driver SMS is queued. The SMS contains full operational details.

## Slot interpretation
Known East African corridor towns are normalized to canonical keys. Deterministic extraction is always available. Gemini may fill explicit fields only, is bounded by a sub-second timeout, and cannot create offers. A model result outside the known place list or capacity/date validation is discarded.

## Turn-taking
Only prompt events marked `last=true` are processed, preventing partial transcripts from causing repeated searches or bookings. A replay after a signed ConversationRelay reconnect can reuse a cached response for the same short-lived prompt fingerprint. Booking transactions and outbox idempotency keys independently protect the critical write.
