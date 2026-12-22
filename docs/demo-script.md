# Demo script (under 3 minutes)

## Before recording
Use a controlled driver handset and shipper handset. Configure a real Twilio number, seed a load whose shipper contact is controlled, verify the database row is open, and confirm the dashboard is reachable. Do not display real credentials or unrelated phone numbers.

## Suggested cut
- **0:00–0:12**: truck at depot; driver calls Njira. The live agent asks, “Where are you empty?”
- **0:12–0:35**: driver gives origin, destination, tonnes and pickup date. Show the dashboard load board.
- **0:35–1:00**: agent reads the actual matching load and asks permission.
- **1:00–1:20**: driver says “Book it”; show the driver SMS and shipper reservation SMS.
- **1:20–1:50**: show the load's status changing to reserved and the call log.
- **1:50–2:20**: briefly show the Twilio → ConversationRelay → FastAPI → Redis/PostgreSQL → SMS architecture and explain why the marketplace row is the source of truth.
- **2:20–2:40**: close with the outcome: a driver has a reserved return load rather than an empty-leg plan.

Do not fabricate a call, shipment, customer quote, fuel saving, or impact statistic. Explain that measured fuel/emissions impact requires real operational data.
