# Free deployment: Oracle Cloud + Supabase + Upstash

This topology targets a hackathon demonstration and low-volume pilot where the hosting budget must remain at zero.

## Hosting architecture

- Oracle Cloud Always Free VM (Ubuntu ARM64): FastAPI, SMS worker, reservation-maintenance worker, retention worker, React/Nginx and Caddy.
- Supabase Free: managed PostgreSQL.
- Upstash Redis Free: voice-session state.
- DuckDNS: optional free hostname.
- Caddy: public HTTPS, reverse proxy and WebSocket forwarding.
- Twilio and Gemini: external services whose usage may cost money.

The application services run continuously on the VM. This avoids relying on sleeping free web-service plans for phone calls and background workers.

## Limits you must accept

- Oracle's published Always Free Ampere allowance is up to 2 OCPUs and 12 GB RAM in the tenancy's home region. Capacity may be unavailable when you sign up.
- Oracle can reclaim Always Free compute that meets its idle-instance criteria during a seven-day measurement period. This is not an uptime guarantee.
- Supabase Free provides 500 MB Postgres and may pause projects with low activity over a week. It does not include paid-plan backup/PITR protections.
- Upstash Redis Free currently lists 250 MB and 500,000 commands/month.
- Twilio voice, ConversationRelay, SMS and Gemini inference are not included in these hosting allowances.
- This is a best-effort hackathon/pilot setup, not a production SLA. Do not use it for confidential or regulated customer data.

Provider details:
- Oracle: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- Supabase: https://supabase.com/pricing
- Supabase pausing: https://supabase.com/docs/guides/platform/free-project-pausing
- Upstash: https://upstash.com/pricing/redis

## 1. Create the Oracle VM

1. Register at https://www.oracle.com/cloud/free/. Signup commonly requires a payment card even when using Always Free resources.
2. Choose your home region carefully; Always Free compute must be created there.
3. Create an Always Free eligible Ubuntu 24.04 ARM64 VM using VM.Standard.A1.Flex. Do not exceed the free allowance of 2 OCPUs and 12 GB RAM.
4. Assign a public IPv4 address. Keep the boot volume within the free allowance shown in the console.
5. Configure Oracle ingress rules: TCP 22 from your own IP only; TCP 80 and 443 from the internet. Do not expose 8000, 5432 or 6379.
6. SSH to the Ubuntu VM: `ssh -i <private-key> ubuntu@<VM_PUBLIC_IP>`.

Configure the Ubuntu firewall too. Replace the placeholder with your current public IP:

~~~bash
sudo apt-get update
sudo apt-get install -y ufw
sudo ufw allow from <YOUR_PUBLIC_IP>/32 to any port 22 proto tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
sudo ufw status
~~~

## 2. Install Docker

Install Docker Engine and the Compose plugin using the official Ubuntu instructions:
https://docs.docker.com/engine/install/ubuntu/

Then run:

~~~bash
sudo usermod -aG docker ubuntu
~~~

Log out and reconnect so the group change applies. Verify:

~~~bash
docker --version
docker compose version
~~~

## 3. Configure a public hostname

Caddy needs a public DNS hostname pointing to the VM before it can obtain a trusted certificate. If you do not own a domain, create a free subdomain at https://www.duckdns.org/ and point its IPv4 record to the Oracle VM public IP. Update the record if the VM address changes.

Caddy obtains and renews public HTTPS certificates automatically when DNS points to the server and ports 80 and 443 are reachable. It also handles WebSocket upgrades.

## 4. Create the PostgreSQL database

1. Create a project at https://supabase.com/.
2. Set a strong database password and keep it in a password manager.
3. Open Connect in the Supabase dashboard and select Session pooler. Use the exact hostname, port and username Supabase supplies; do not guess the region hostname.
4. Use the session-pooler connection for this persistent SQLAlchemy service. Direct database connections can require IPv6; the shared pooler is the IPv4-compatible option.
5. Convert the connection URL scheme to `postgresql+asyncpg://` and use `?sslmode=require` for asyncpg. URL-encode special characters in the database password.

The `.env.oracle.example` contains the required URL shape. Do not use the transaction-mode pooler URL for this persistent service.

Supabase Free is suitable for the hackathon database, not as a long-term production data commitment. It has a 500 MB limit, can pause a project after a week of low activity, and does not provide paid-plan backup/PITR guarantees. Export important data independently.

## 5. Create Redis

1. Create a Redis database at https://upstash.com/.
2. Choose its Free plan.
3. Copy its TLS connection URI (`rediss://...`) into `REDIS_URL`.
4. Keep the Redis password private. Never expose it to the React frontend.

Redis stores temporary voice-session state. PostgreSQL remains the source of truth for freight, reservations and SMS outbox records.

## 6. Configure environment variables

On the VM:

~~~bash
git clone https://github.com/PerezChris99/Njira.git
cd Njira
git checkout perez
git pull origin perez
cp .env.oracle.example .env.oracle
chmod 600 .env.oracle
nano .env.oracle
~~~

Replace every placeholder. Production startup requires:
- `PUBLIC_HOST` and `PUBLIC_BASE_URL` to identify the same hostname.
- `CORS_ORIGINS` set to that HTTPS origin. Compose passes `PUBLIC_BASE_URL` to the frontend as its CSP `API_ORIGIN`.
- A real Supabase `DATABASE_URL` using `postgresql+asyncpg://`.
- A TLS `REDIS_URL`.
- A unique JWT secret of at least 32 characters.
- A valid bcrypt `ADMIN_PASSWORD_HASH` and real `ADMIN_EMAIL`.
- A valid Fernet `MFA_ENCRYPTION_KEY`.
- A real Twilio SID and Auth Token, plus a Voice/SMS number or Messaging Service SID.
- `TWILIO_VALIDATE_SIGNATURE=true` and `MFA_REQUIRED_ROLES=owner`.

Generate secrets on your own machine or VM:

~~~bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
python3 -c "import getpass,bcrypt; p=getpass.getpass('Owner password: ').encode(); print(bcrypt.hashpw(p,bcrypt.gensalt()).decode())"
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
~~~

The bcrypt command requires the bcrypt Python package. The Fernet command requires cryptography.

Set `VITE_API_BASE_URL=/` so the browser makes same-origin API requests. Set `TRUSTED_PROXY_IPS=172.31.250.10`: the Compose file pins Caddy to that Docker address, and Caddy overwrites forwarded client headers before FastAPI receives them.

Set `CALL_RETENTION_DAYS` and `SMS_RETENTION_DAYS` only after deciding and documenting the retention policy. A value of `0` disables automatic deletion. The retention worker is deployed but does not delete call or SMS rows while both values remain zero; business, audit, consent and opt-out records are not deleted by this worker.

Never commit `.env.oracle`. The repository's `.env.*` ignore rule covers it; still verify with `git status --ignored`.

## 7. Build, migrate and start

From the repository root on the VM:

~~~bash
docker compose --env-file .env.oracle -f docker-compose.oracle.yml config
docker compose --env-file .env.oracle -f docker-compose.oracle.yml up -d --build
~~~

The Compose topology:
- Applies Alembic migrations before starting the API and workers.
- Starts FastAPI without publishing its port to the internet.
- Starts the SMS outbox, reservation-maintenance and retention workers.
- Builds the React dashboard for same-origin API requests.
- Publishes only Caddy ports 80 and 443.
- Persists Caddy certificates/configuration and rotates container logs.

Check the services:

~~~bash
docker compose --env-file .env.oracle -f docker-compose.oracle.yml ps
docker compose --env-file .env.oracle -f docker-compose.oracle.yml logs --tail=150 migrate backend caddy
curl -fsS https://<PUBLIC_HOST>/healthz
~~~

Expected health response: `{"status":"ok","database":"ok","redis":"ok"}`.

After health checks and migrations pass, seed controlled freight records. Set `SEED_SHIPPER_PHONE` to a number you control:

~~~bash
docker compose --env-file .env.oracle -f docker-compose.oracle.yml exec backend python -m scripts.seed_loads
~~~

## 8. Configure Twilio

Set the selected phone number's incoming Voice webhook to:
- URL: `https://<PUBLIC_HOST>/twiml`
- Method: POST

Set the incoming Messaging webhook to:
- URL: `https://<PUBLIC_HOST>/twilio/sms/inbound`
- Method: POST

Njira derives its SMS status callback as `https://<PUBLIC_HOST>/twilio/sms/status` and generates the ConversationRelay WebSocket as `wss://<PUBLIC_HOST>/ws`.

Enable ConversationRelay on the Twilio account. Trial accounts cannot use ConversationRelay. Keep signature validation enabled and test with controlled phone numbers.

## 9. Release verification

Before describing the hosted system as operational, verify:
- Dashboard login and owner MFA enrollment.
- An external phone can call the Twilio number.
- ConversationRelay completes its WSS handshake and responds to the driver.
- A matching listing comes from PostgreSQL.
- Explicit confirmation creates exactly one reservation.
- Driver and shipper SMS messages are delivered.
- STOP and START work.
- Restarting the VM brings Docker services back.
- PostgreSQL data survives application image rebuilds.

The existence of deployment files does not mean these external tests have passed.

Useful commands:

~~~bash
docker compose --env-file .env.oracle -f docker-compose.oracle.yml logs -f backend
docker compose --env-file .env.oracle -f docker-compose.oracle.yml logs -f sms-worker
docker compose --env-file .env.oracle -f docker-compose.oracle.yml restart
git pull origin perez
docker compose --env-file .env.oracle -f docker-compose.oracle.yml up -d --build
docker compose --env-file .env.oracle -f docker-compose.oracle.yml down
~~~

Do not run `down -v` on a live instance unless you deliberately intend to delete persistent Caddy certificate volumes.
