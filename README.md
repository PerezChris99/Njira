<!-- Njira — voice-first return-load discovery for East African trucking. -->

<div align="center">

# Njira

### Turn the empty leg into the next opportunity.

**A voice-first return-load matching assistant for East African truck drivers.**

[![Hackathon Project](https://img.shields.io/badge/project-hackathon-2457A7?style=flat-square)](#the-hackathon-challenge)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/dashboard-React-149ECA?style=flat-square&logo=react&logoColor=white)](https://react.dev/)
[![License](https://img.shields.io/badge/license-MIT-57606a?style=flat-square)](LICENSE)

*No marketplace app to install. No forms to fill in. Just a phone call and an SMS.*

</div>

---

## The hackathon challenge

When a truck completes a delivery, its next journey does not have to be an empty one. But finding a suitable return load can depend on time-consuming calls, fragmented information and manual coordination.

**Can a driver find and secure a genuine return load through an ordinary phone call?**

Njira explores that question through an end-to-end, phone-first workflow: a driver describes the truck route, capacity and availability in natural speech; receives a real load offer; confirms the booking; and receives details by SMS. Operators manage freight listings through a web dashboard.

The intended outcome is better access to freight and fewer avoidable empty return journeys. Fuel, emissions, revenue and utilization improvements are goals to measure in real operations—not impact figures claimed by this prototype.

## What Njira does

1. **The driver calls.** Twilio Voice and ConversationRelay provide the phone experience; no smartphone app is required.
2. **Njira understands the request.** A guided conversation collects origin, destination, truck capacity and preferred pickup date.
3. **The system searches real listings.** PostgreSQL is the source of truth for open loads matching route, capacity and date.
4. **The driver chooses.** Njira reads an offer and requires explicit confirmation before creating a reservation.
5. **Both sides are notified.** The committed reservation creates SMS outbox messages for the driver and shipper.
6. **Operators stay informed.** A role-aware dashboard manages listings, reservations, calls, messages, consent evidence and privacy cases.

When no suitable load is available, Njira can ask for permission to register the driver for a relevant SMS alert. It does not enrol a driver without explicit opt-in.

## What has been built

| Capability | Current implementation |
|---|---|
| Voice-first driver experience | Twilio Voice and ConversationRelay connected to a FastAPI WebSocket conversation handler |
| Conversational field capture | Guided route/capacity/date collection; bounded Gemini extraction with deterministic fallback |
| Load discovery | PostgreSQL-backed matching with normalized routes and capacity/date constraints |
| Booking integrity | Explicit confirmation, transactional reservation writes, database constraints, row locks and replay protection |
| Reservation lifecycle | Confirmation, cancellation, completion, no-show, dispute and dispute resolution with reasons, audit and participant notifications; unconfirmed holds expire after a configurable period and safe listings reopen for rebooking |
| Notifications | Transactional SMS outbox, background worker, bounded retries, provider callbacks and SID-based reconciliation |
| Consent | Explicit driver opt-in, operator-attested shipper consent, purpose-specific evidence and persistent STOP/START suppression |
| Operator workspace | Owner, dispatcher, viewer and auditor roles; owner MFA enforcement in production; account management; load board, governance views and operational health alerts |
| Privacy and retention | Verified access export, guarded erasure, STOP suppression preservation and configurable call/SMS retention cleanup |
| Runtime foundations | Alembic migrations, encrypted TOTP MFA and one-use recovery codes, Redis call state, rate limiting, security headers, trusted-proxy handling and Docker Compose services including SMS, reservation-maintenance and retention workers |

### Initial market focus

Selected routes in Uganda (UGX), Kenya (KES), Rwanda (RWF) and Tanzania (TZS). Matching uses a defined set of supported towns and aliases; it is not a complete map of every road or freight corridor in the region.

## How it works

The load board—not the language model—is the source of truth. Gemini can help interpret what a driver says, but it cannot invent a load, alter a price, create a pickup time or authorize a reservation. Every offer is retrieved from the database and validated against the matching rules.

The architecture separates conversation handling from business-critical operations: matching, reservation and notification. A successful reservation is recorded before its SMS messages are processed.

## Technology

| Layer | Technologies |
|---|---|
| Backend API | Python 3.11+, FastAPI, SQLAlchemy 2, Pydantic |
| Data and session state | PostgreSQL 16, Alembic, Redis 7 |
| Voice and messaging | Twilio Voice, ConversationRelay and Messaging |
| AI-assisted extraction | Google Gen AI SDK (Gemini), deterministic fallback |
| Operator dashboard | React 18, Vite, Tailwind CSS, Zustand, Axios, Recharts |
| Runtime packaging | Docker Compose, Nginx |

## Run locally

1. Copy .env.example to .env and replace placeholder credentials. Set a non-placeholder POSTGRES_PASSWORD and a real owner email/password hash before signing in.
2. Start the stack with: docker compose up --build
3. Seed controlled demo listings with: docker compose exec backend python -m scripts.seed_loads
4. Open the dashboard at http://localhost:5173 and the API health endpoint at http://localhost:8000/healthz.

The local dashboard and API can start without live Twilio or Gemini credentials. Phone calls, SMS delivery and AI-assisted extraction require provider credentials plus a reachable HTTPS/WSS endpoint. See the deployment and Twilio setup guides for details.

## Demo

The demo script outlines a sub-three-minute demonstration: a live driver call, route/capacity/date capture, a database-backed offer, explicit booking confirmation, SMS notifications and the operator dashboard. The recording and public test access still need to be prepared. Use controlled phone numbers and test listings; never display credentials or real customer contact details.

## Scope and current status

**Current classification: hackathon prototype / controlled-demonstration candidate, pending full validation.** The code includes operator roles, reservation close-out and automatic hold expiry, audit and consent evidence, verified privacy-request handling, configurable call/SMS retention and operational health alerts. It is a stronger foundation than the original single-operator prototype, but it is not a 100%-verified production release.

Njira is designed to be deployed as a separate installation for each customer; it is not a shared multi-tenant SaaS service. Enterprise SSO, automated dispatch escalation, proof of delivery, customer provisioning/licensing, browser regression coverage, performance benchmarks and final legal/compliance review remain open. See the code-level audit and commercial-readiness assessment for the full list and acceptance gates.

Do not use it with confidential or regulated customer workloads until the remaining controls and provider/hosting configuration have been reviewed and staging tests recorded. The project does not claim production certification, measured environmental impact or proven large-scale call capacity.

## Repository guide

| Path | Purpose |
|---|---|
| backend/ | FastAPI application, domain services, database models, migrations and tests |
| frontend/ | React operator dashboard |
| docs/ | Architecture, conversation design, matching rules, safety, deployment and demo documentation |
| docker-compose.yml | PostgreSQL, Redis, API, SMS worker and dashboard services |
| .env.example | Configuration variable reference |

## Project documentation

- [Architecture](docs/architecture.md) — service boundaries, data flow and failure model
- [Conversation design](docs/conversation-design.md) — driver dialogue, slot capture and turn-taking
- [Matching rules](docs/matching.md) — route, capacity, date and offer ordering
- [Reservation safety](docs/reservation-safety.md) — booking consistency and duplicate protection
- [Twilio setup](docs/twilio-setup.md) — voice, ConversationRelay, SMS and opt-out integration
- [Deployment](docs/deployment.md) — deployment configuration and service requirements
- [Free Oracle deployment](docs/deployment-oracle-free.md) — Oracle Always Free VM, Supabase PostgreSQL, Upstash Redis and Caddy setup
- [Hardening](docs/hardening.md) — security and reliability controls
- [Load testing](docs/load-test.md) — staging load-test approach
- [Code-level audit](docs/code-audit.md) — source review, remaining code gaps and validation gates
- [Commercial-readiness audit](docs/commercial-readiness-audit.md) — product readiness and commercial limitations
- [Hackathon submission notes](docs/hackathon-submission.md) — Track 1 fit, Devpost description draft and submission acceptance checklist

## License

Njira is released under the MIT License.
