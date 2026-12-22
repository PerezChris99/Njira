<!--
  Njira — hackathon project
  Focus: voice-first return-load discovery for East African trucking.
-->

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

When a truck completes a delivery, its next journey does not have to be an empty one. But finding a suitable return load can depend on time-consuming calls, fragmented information and manual coordination. That makes it harder for drivers and operators to put available truck capacity to work.

**The Njira hackathon project explores a simple question: can a driver find and secure a genuine return load through an ordinary phone call?**

The goal is to build and demonstrate an end-to-end, phone-first workflow in which a driver describes the truck's route, capacity and availability in natural speech; receives a real, available load offer; confirms the booking; and gets the details by SMS. An operator manages the load board through a web dashboard.

The intended outcome is better access to available freight and fewer avoidable empty return journeys. Fuel, emissions, revenue or utilization improvements are goals to measure in real operations—not impact figures claimed by this prototype.

## What Njira does

1. **The driver calls.** Njira answers through a Twilio-powered voice experience. A driver can use a basic phone; no smartphone app is required.
2. **Njira understands the request.** It collects the driver's origin, destination, truck capacity and preferred pickup date through a guided conversation.
3. **The system searches real listings.** It checks the PostgreSQL load board for open loads matching the route, capacity and pickup date.
4. **The driver chooses.** Njira reads an available offer and asks for explicit confirmation. A booking is not made just because a possible match was found.
5. **Both sides are notified.** After the reservation is committed, the system queues SMS details for the driver and shipper.
6. **The operator stays informed.** A web dashboard provides visibility into loads, calls and SMS activity.

If no suitable load is available, Njira can ask the driver for permission to register for a relevant SMS alert. It does not enrol the driver without an explicit opt-in.

## What has been built

| Capability | Current implementation |
|---|---|
| Voice-first driver experience | Twilio Voice and ConversationRelay, connected to a FastAPI WebSocket conversation handler |
| Conversational field capture | Guided collection of origin, destination, capacity and pickup date; bounded Gemini extraction with deterministic fallback |
| Load discovery | PostgreSQL-backed matching against open listings, with normalized routes and capacity/date constraints |
| Booking integrity | Explicit driver confirmation, transactional reservation writes, database constraints and row locking |
| Notifications | Transactional SMS outbox, background worker and Twilio delivery-status callbacks |
| Driver consent | Explicit opt-in for load alerts, persistent STOP/START suppression and checks before message submission |
| Operator workspace | Authenticated React dashboard for load management, call history, summary information and SMS outbox visibility |
| Application foundations | Database migrations, Redis-backed call state, API validation, request protections and containerized services |

### Initial market focus

The prototype is configured around selected East African routes, with country currencies for:

- **Uganda** — UGX
- **Kenya** — KES
- **Rwanda** — RWF
- **Tanzania** — TZS

Route matching uses a defined set of supported towns and aliases. It is not presented as a complete map of every road, town or freight corridor in the region.

## How it works

The load board—not the language model—is the source of truth. Gemini can help interpret what a driver says, but it cannot invent a load, change a listed price, create a pickup time or authorize a reservation. Every offer is retrieved from the database and validated against the matching rules.

```mermaid
flowchart LR
    D[Driver phone] -->|PSTN call| T[Twilio Voice]
    T --> C[ConversationRelay]
    C <-->|Speech and text over WSS| API[FastAPI conversation service]

    API --> G[Gemini field extraction]
    API <--> R[(Redis call state)]
    API <--> DB[(PostgreSQL load board)]

    DB --> RES[Reservation transaction]
    RES --> OUT[Transactional SMS outbox]
    OUT --> WORKER[Background SMS worker]
    WORKER --> MSG[Twilio Messaging]
    MSG --> DRIVER[Driver]
    MSG --> SHIPPER[Shipper]

    DASH[React operator dashboard] <-->|Authenticated API| API
```

The architecture separates conversation handling from the business-critical operations: matching, reservation and notification. A successful reservation is recorded before its SMS messages are processed.

## Technology

| Layer | Technologies |
|---|---|
| Backend API | Python 3.11+, FastAPI, SQLAlchemy 2, Pydantic |
| Data and session state | PostgreSQL 16, Alembic migrations, Redis 7 |
| Voice and messaging | Twilio Voice, ConversationRelay and Messaging |
| AI-assisted extraction | Google Gen AI SDK (Gemini), with deterministic fallback |
| Operator dashboard | React 18, Vite, Tailwind CSS, Zustand, Axios, Recharts |
| Runtime packaging | Docker Compose, Nginx |

## Demo

The intended demonstration follows one complete journey:

- A driver calls Njira after completing a delivery.
- The driver provides a route, truck capacity and pickup date.
- Njira finds and reads back a matching load from the operator's load board.
- The driver confirms the offer.
- The reservation is recorded and the driver and shipper are sent SMS notifications.
- The operator dashboard shows the resulting activity.

The [demo script](docs/demo-script.md) contains the suggested presentation sequence. A demonstration should use controlled phone numbers and test listings; it should not display credentials or real customer contact details.

## Scope and current status

**Njira is a hackathon prototype with a substantial single-operator application foundation.** The core workflow is represented in the code, but source implementation alone is not proof of production operation. Live Twilio calls and SMS, external Gemini behavior, PostgreSQL concurrency, hosted deployment and load performance still require recorded staging verification.

The current build is intentionally focused. It is not a GPS tracking system, fleet-management suite, payments platform or driver mobile app. It currently supports one operator identity; shared multi-company tenancy, complete retention/deletion workflows and finalized legal/compliance materials are outside the present hackathon scope.

The project keeps an explicit distinction between what is implemented and what has been verified. It does not claim production certification, measured environmental impact or proven large-scale call capacity.

## Repository guide

| Path | Purpose |
|---|---|
| `backend/` | FastAPI application, domain services, database models, migrations and tests |
| `frontend/` | React operator dashboard |
| `docs/` | Architecture, conversation design, matching rules, safety, deployment and demo documentation |
| `docker-compose.yml` | PostgreSQL, Redis, API, SMS worker and dashboard services |
| `.env.example` | Configuration variable reference |

## Project documentation

- [Architecture](docs/architecture.md) — service boundaries, data flow and failure model
- [Conversation design](docs/conversation-design.md) — driver dialogue, slot capture and turn-taking
- [Matching rules](docs/matching.md) — route, capacity, date and offer ordering
- [Reservation safety](docs/reservation-safety.md) — booking consistency and duplicate protection
- [Twilio setup](docs/twilio-setup.md) — voice, ConversationRelay, SMS and opt-out integration
- [Deployment](docs/deployment.md) — deployment configuration and service requirements
- [Hardening](docs/hardening.md) — security and reliability controls
- [Load testing](docs/load-test.md) — staging load-test approach
- [Code-level audit](docs/code-audit.md) — end-to-end source review, corrective changes, remaining code gaps and validation gates
- [Commercial-readiness audit](docs/commercial-readiness-audit.md) — product readiness and commercial limitations

## License

Njira is released under the [MIT License](LICENSE).
