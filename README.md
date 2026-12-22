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
 P --> O[Transactional SMS outbox]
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
2. Replace `POSTGRES_PASSWORD`, set `SEED_SHIPPER_PHONE` to a number you control, and generate a unique `JWT_SECRET_KEY`.
3. Generate an `ADMIN_PASSWORD_HASH` with bcrypt and add Twilio/Gemini credentials only when enabling live integrations.
4. Run `docker compose up --build`.
5. Apply migrations: `docker compose exec backend alembic upgrade head`.
6. Seed demo loads: `docker compose exec backend python -m scripts.seed_loads`.
7. Open the dashboard at `http://localhost:5173`; API docs are at `http://localhost:8000/docs` in development.

For local phone testing, expose the API through an HTTPS tunnel and set `PUBLIC_BASE_URL` to that exact HTTPS origin. Twilio requires HTTPS webhooks and WSS for ConversationRelay. Configure `CORS_ORIGINS` with the deployed dashboard origin before hosting.

## Documentation
Architecture, conversation design, matching, reservation safety, Twilio setup, deployment, hardening, load testing, demo script, decisions, problems and backlog are documented in [docs/](docs/).

## Security
Never commit credentials, call transcripts or customer data. Configure HTTPS, Twilio signature validation, a unique JWT secret, backups, Redis persistence and a reviewed data-retention policy before production use.

## License
MIT — see [LICENSE](LICENSE).
