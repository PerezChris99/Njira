# Conversation design

Njira is a dispatcher. It asks one question at a time and does not turn the call into an open-ended chatbot.

1. Opening: “Njira. Where are you empty?”
2. Destination: “Where are you heading?”
3. Capacity: “How many tonnes can your truck carry?”
4. Pickup: “When can you pick up?”
5. Offer: the agent reads the database-backed cargo, weight, route, pickup time, currency/price and shipper display name.
6. Confirmation: only explicit “book it”, “yes”, “confirm”, or “reserve it” proceeds.
7. Decline: exclude the current load and search again.
8. No match: offer a matching-load SMS alert and ask the driver to call again before accepting a future offer.

The agent must not reveal a shipper phone number until the reservation SMS is queued. The SMS contains full operational details.

## Slot interpretation
Known East African corridor towns are normalized to canonical keys. Deterministic extraction is always available. Gemini may fill explicit fields only, is bounded by a sub-second timeout, and cannot create offers. A model result outside the known place list or capacity/date validation is discarded.

## Turn-taking
Only prompt events marked `last=true` are processed, preventing partial transcripts from causing repeated searches or bookings. A confirmation is idempotent for the same call/load pair.
