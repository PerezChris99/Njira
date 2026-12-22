# Njira
**The empty leg, filled.**

Njira is a return-load voice agent for East African truck drivers. A driver who has delivered a load calls a phone number, says where the truck is, where it is going, its capacity and availability. Njira searches a real PostgreSQL load board, reads back an available match, reserves it only after explicit confirmation, and sends SMS details to the driver and shipper.

**No app. No smartphone. No typing. A phone call and an SMS.**

## Product boundaries
Njira is a focused voice-and-SMS workflow. It is not a GPS tracker, payments product, fleet-management suite, or mobile app. The load board is the source of truth: the agent must never invent a load, price, pickup time, or shipper contact.

## Architecture
```mermaid
flowchart LR
 D[Driver phone] -->|PSTN| T[Twilio Voice]
 T -->|HTTPS webhook| A[FastAPI]
 A -->|ConversationRelay TwiML| T
 T <-->|WSS speech and text| W[FastAPI WebSocket]
 W --> R[(Redis session state)]
 W --> G[Gemini Flash extraction]
 W --> P[(PostgreSQL marketplace)]
 W --> O[Transactional SMS outbox]
 O --> M[Twilio Messaging]
 M --> D
 M --> S[Shipper phone]
 B[React dashboard] -->|JWT API| A
```

Twilio ConversationRelay performs speech recognition, synthesis and turn management. FastAPI owns the state machine, validated matching, reservation transaction and SMS outbox. Gemini interpretation is bounded and validated; offers are always sourced from PostgreSQL.

## Stack
Python 3.11 · FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL 16 · Redis 7 · Twilio Voice/ConversationRelay/Messaging · Google Gen AI SDK · React 18 JSX · Vite · Tailwind · React Router · Zustand · Axios · Recharts · SlowAPI.

## Branch policy
| Branch | Purpose |
|---|---|
| `main` | Production; final merge only |
| `perez` | Development; all implementation and review work |

No CI workflows or TypeScript are used.

## Local development
1. Install Docker Compose and copy `.env.example` to `.env`.
2. Set a strong `JWT_SECRET_KEY`; add Twilio and Gemini credentials to enable live integrations.
3. Run `docker compose up --build`.
4. Apply migrations: `docker compose exec backend alembic upgrade head`.
5. Seed demo loads: `docker compose exec backend python -m scripts.seed_loads`.
6. Open `http://localhost:5173`.

For local phone testing, expose the backend through an HTTPS tunnel and set `PUBLIC_BASE_URL` to that HTTPS origin. Twilio requires HTTPS webhooks and WSS for ConversationRelay.

## Documentation
Architecture, conversation design, matching, reservation safety, Twilio setup, deployment, hardening, load testing, demo script, decisions, problems and backlog are documented in [docs/](docs/).

## Security
Never commit credentials, call transcripts or customer data. Configure HTTPS, Twilio signature validation, a unique JWT secret, backups, Redis persistence and a reviewed data-retention policy before production use.

## License
MIT — see [LICENSE](LICENSE).
