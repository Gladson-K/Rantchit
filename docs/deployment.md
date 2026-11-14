# Deployment: Oracle Always Free (ARM) + Cloudflare TURN

Target: a single Oracle Cloud **Ampere A1 (ARM64)** VM on the Always Free tier
(2 OCPU / 12 GB), Docker Compose, Caddy for TLS, Postgres + Redis on the same
host. This comfortably serves a small relay; scale out only when concurrent
rooms exceed memory/CPU (Quick Match is in-process — see below).

```
Internet ──443──► Caddy (TLS, HSTS)
                    ├─ /api/*, /ws/* ─► backend (FastAPI)
                    └─ /* ─────────────► nginx (built SPA + Ruffle)
Postgres ─┐
Redis ────┴─ private compose network
```

## 1. Create the VM

1. Oracle Cloud → Instances → **Create instance**.
2. Image: **Ubuntu 24.04**; shape: **VM.Standard.A1.Flex**, 2 OCPU / 12 GB.
3. Add your SSH public key. Boot volume 100 GB (Always Free includes 200 GB).
4. Networking: assign a public IPv4, note it.
5. Security list / NSG ingress:
   - TCP 22 from your IP
   - TCP 80, 443 from `0.0.0.0/0`
   - UDP 443 from `0.0.0.0/0` (HTTP/3)
6. DNS: create an `A` record `chat.example.com` → public IP. Wait for
   propagation (`dig +short chat.example.com`).

> **Idle reclamation:** Oracle may reclaim Always Free A1 instances that stay
> idle. Upgrading the account to **Pay As You Go** keeps the free allowances and
> removes it. Otherwise keep modest real usage.

## 2. Host setup

```bash
ssh ubuntu@<ip>
sudo apt-get update && sudo apt-get upgrade -y
sudo apt-get install -y ca-certificates curl gnupg git ufw

# Docker Engine + compose plugin
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER" && newgrp docker

sudo ufw allow 22/tcp
sudo ufw allow 80,443/tcp
sudo ufw allow 443/udp
sudo ufw enable

docker --version && docker compose version
```

## 3. Get the code and configure

```bash
sudo mkdir -p /opt/rantchit && sudo chown "$USER":"$USER" /opt/rantchit
git clone https://github.com/<owner>/<repo>.git /opt/rantchit
cd /opt/rantchit

cp .env.example .env
# Fill in DOMAIN, ALLOWED_ORIGINS, SECRET_KEY, POSTGRES_PASSWORD, TURN_*.
openssl rand -base64 48   # SECRET_KEY
openssl rand -base64 24   # POSTGRES_PASSWORD
chmod 600 .env
```

Minimum `.env` for production:

```env
DOMAIN=chat.example.com
ALLOWED_ORIGINS=https://chat.example.com,capacitor://localhost,https://localhost
SECRET_KEY=<64+ random bytes>
POSTGRES_PASSWORD=<strong password>
TRUST_PROXY_HEADERS=true
ENABLE_DOCS=false
```

## 4. Start

Build locally on the VM (ARM64) — simplest and reproducible from the tag:

```bash
cd /opt/rantchit
docker compose --env-file .env -f infra/docker-compose.prod.yml up -d --build
```

Or pull the multi-arch images published by CI:

```bash
echo "$GHCR_TOKEN" | docker login ghcr.io -u <user> --password-stdin
BACKEND_IMAGE=ghcr.io/<owner>/<repo>/backend:v1.0.0 \
FRONTEND_IMAGE=ghcr.io/<owner>/<repo>/frontend:v1.0.0 \
docker compose --env-file .env -f infra/docker-compose.prod.yml up -d
```

Caddy obtains a Let's Encrypt certificate automatically. First boot runs the
Alembic migrations (`RUN_MIGRATIONS=true`); on an existing legacy schema the
entrypoint stamps it first.

Verify:

```bash
curl -fsS https://chat.example.com/ready
curl -fsS https://chat.example.com/api/v1/meta | jq
curl -I https://chat.example.com/manifest.json   # application/manifest+json
curl -I https://chat.example.com/ruffle/172de42e6619eac8f371.wasm  # application/wasm
```

Smoke test in two browsers: create a room, open the invite, confirm
`CONFIRMED (2/2)`, send a message, then **Quick Match** from the home panel and
**Flash Vault → Ruffle Logo**. Check `docker compose logs -f` is clean.

## 5. Cloudflare Realtime TURN (voice)

Public STUN fails on symmetric NAT / strict corporate networks. Cloudflare
Realtime TURN has a 1,000 GB/month free tier and works over UDP; use it for
reliable voice.

1. Cloudflare dashboard → **Realtime** → **TURN** → create a TURN key.
2. Copy the **Key ID** and **API token** into `.env`:

   ```env
   TURN_KEY_ID=...
   TURN_API_TOKEN=...
   TURN_CREDENTIAL_TTL_SECONDS=3600
   ```

3. Restart the backend:

   ```bash
   docker compose --env-file .env -f infra/docker-compose.prod.yml up -d backend
   ```

The browser bootstraps ICE config from `GET /api/v1/turn`, which generates
short-lived credentials server-side (cached in memory for most of the TTL).
The API token never reaches clients. Without TURN keys the endpoint advertises
public STUN and voice still works on permissive networks.

CSP note: local Flash files use `blob:` URLs, so `connect-src` includes
`blob:`. Keep `script-src 'self' 'wasm-unsafe-eval'` for Ruffle.

## 6. Single-instance caveat

Quick Match queues live in process memory and Redis join tokens are shared, but
pairing assumes **one backend instance**. If you scale to multiple replicas,
move the waiting queue to Redis (sorted set + Lua pop) before enabling more
than one backend.

## 7. Backups

Postgres holds only room metadata and report rows (no messages or keys).
Redis is intentionally non-persistent (`appendonly no`).

```bash
sudo mkdir -p /var/backups/rantchit
sudo crontab -e
# 15 3 * * * /opt/rantchit/infra/scripts/backup.sh >> /var/log/rantchit-backup.log 2>&1
```

Restore:

```bash
gunzip -c /var/backups/rantchit/rantchit-<stamp>.sql.gz \
  | docker compose --env-file .env -f infra/docker-compose.prod.yml exec -T postgres \
      psql -U rantchit -d rantchit
```

## 8. Updates

```bash
cd /opt/rantchit
git fetch --tags && git checkout v1.0.1
docker compose --env-file .env -f infra/docker-compose.prod.yml up -d --build
docker image prune -f
```

Migrations are idempotent (`upgrade head`). Keep the previous image tags for
rollback; the DB schema is additive.

## 9. Monitoring

- `curl https://chat.example.com/ready` from an external monitor (strict:
  Postgres + Redis).
- `docker compose ... ps` and `logs -f --tail=200`.
- Disk: `df -h /`; prune unused images weekly.
- Certificates renew automatically via Caddy; `docker compose logs caddy`.

## 10. Cloudflare Tunnel fallback

If inbound ports are blocked, `cloudflared` exposes the stack over WSS.
**Caveat:** TURN over UDP will not traverse the tunnel — keep Cloudflare TURN
configured (or another UDP-reachable TURN) for voice.

```bash
cloudflared tunnel login
cloudflared tunnel create rantchit
cloudflared tunnel route dns rantchit chat.example.com
cloudflared tunnel run --url http://localhost:8080 rantchit
```

Set Caddy aside in that mode (the tunnel terminates TLS) and keep
`ALLOWED_ORIGINS` on the public hostname.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| `/ready` 503 | `docker compose logs backend postgres redis`; DB password in `.env` |
| Blank page / stale bundle | hard reload; `/index.html` must be `no-cache`; SW version bumped |
| WS fails behind proxy | `TRUST_PROXY_HEADERS=true`; Caddy proxies `/ws/*`; origin in `ALLOWED_ORIGINS` |
| Voice fails on some networks | TURN configured? `/api/v1/turn` returns `enabled:true`? |
| Flash blank | `/ruffle/*.wasm` served as `application/wasm`; CSP has `wasm-unsafe-eval` |
| Install prompt missing | HTTPS + manifest + service worker (production build only) |
