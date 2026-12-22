# Twilio setup

1. Create/verify a Twilio account and purchase a phone number with Voice and SMS capability for the intended geography.
2. Enable ConversationRelay under Twilio Voice privacy/security settings and accept the applicable AI/ML addendum.
3. Deploy the API behind HTTPS. The WebSocket endpoint must be reachable over WSS.
4. Set `PUBLIC_BASE_URL=https://your-api-domain`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, and `TWILIO_PHONE_NUMBER` (or a Messaging Service SID).
5. Configure the phone number's incoming Voice webhook as `https://your-api-domain/twiml`, method POST.
6. Keep `TWILIO_VALIDATE_SIGNATURE=true`. Do not put auth tokens in frontend variables.
7. Run a call from a controlled handset. Confirm `setup`, final `prompt`, `text` response and `end` events in structured logs without storing raw speech.
8. Confirm delivery of both driver and shipper messages and inspect the SMS outbox.

ConversationRelay requires the initial WSS handshake signature to be validated against the externally visible WebSocket URL. Reverse proxies must preserve the original host and scheme via trusted forwarded headers. Do not trust arbitrary client-supplied forwarded headers; configure the platform proxy to overwrite them.

Twilio callbacks and ConversationRelay require public connectivity. A local `localhost` URL is not sufficient; use an HTTPS tunnel for development. Never commit Account SID auth tokens or phone/customer data.
