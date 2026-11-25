# Rantchit

**Ephemeral, zero-knowledge, end-to-end encrypted chat.** Create a one-time
room, share the invite link, talk, then destroy it. The server is an encrypted
relay: it never sees plaintext, private keys, or room secrets, and it stores
only short-lived room metadata.

- 1-on-1 and small group rooms (2–8), TTL 60 min default (max 24 h)
- Web Crypto: ephemeral P-256 ECDH + HKDF-SHA256 + AES-256-GCM, SAS +
  mutual key confirmation (XBF-MKC v1)
- Quick Match with age gate, STRANGER safety banner, REPORT, NEXT STRANGER
- Voice/video (WebRTC) with optional Cloudflare TURN
- Retro Flash arcade: curated catalog, allow-listed embeds, local `.swf`
  (never uploaded), vendored Ruffle
- Secure short links with local deterministic AI URL-risk screening, fragment
  stripping, human confirmation, and revocation
- Dark/ivory themes, installable PWA with offline shell, Capacitor 7 mobile
  shells, Docker Compose + Caddy deployment

> Security notice: the protocol is composed from vetted primitives and covered
> by tests, but it has not had an independent cryptographic audit. Review
> `docs/threat-model.md` before relying on it for high-risk use.

## Quick start (development)

```bash
docker compose up -d --build
# Web: http://localhost:8080   API: http://localhost:8000
```

Or run services manually:

```bash
# Backend
cd src/backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000

# Frontend
cd src/frontend
npm install
npm run dev
```

Testing:

```bash
cd src/backend && pytest -q
cd src/frontend && npm run build        # Docker is the canonical build env
```

## How it works

```
Browser A ── HTTPS ──┐                  ┌── Postgres (room/report metadata)
Browser B ── HTTPS ──┼── Caddy/nginx ── FastAPI relay ── Redis (tokens/slots/limits)
Browser C ── HTTPS ──┘   TLS + strict CSP
                                        └── Cloudflare TURN (optional, voice)
```

1. The client generates a 32-byte `roomSecret` and keeps it in the URL
   fragment (`/room/<uuid>#<secret>`). The fragment is never sent to the server.
2. `POST /api/v1/rooms` receives only `SHA256(roomSecret)`.
3. A joiner proves knowledge of the secret, gets a 120-second single-use token,
   and opens `/ws/chat`.
4. Peers exchange ephemeral P-256 keys, derive session keys, confirm them with
   HMAC tags, and compare the SAS out of band. Chat is AES-256-GCM with unique
   12-byte nonces and transcript-bound AAD.
5. Messages, voice signalling, and game moves are relayed as opaque frames and
   never persisted. Destroy or expiry closes the room.
6. Secure Links strip `#fragment` before storage, validate HTTPS targets, run a
   local lexical AI scorer, and require explicit confirmation for medium/high
   risk. The scanner is advisory only, not a safety or legal guarantee.

See `docs/architecture.md`, `docs/api/websocket-protocol.md`, and the ADRs in
`docs/adr/`.

## Repository layout

```
src/frontend/       React/Vite SPA, PWA, Ruffle, Capacitor config
src/backend/        FastAPI app, models, Alembic migrations, tests
infra/              Production compose, Caddyfile, backup script
mobile/             Capacitor pointer (native projects are generated)
docs/               Architecture, threat model, API, runbooks, ADRs
.github/workflows/  CI, GHCR images, Android debug APK
```

## Production deployment

Reference stack: Oracle Always Free ARM VM, Docker Compose, Caddy automatic TLS.

```bash
cp .env.example .env            # fill DOMAIN, secrets, optional TURN
docker compose -f infra/docker-compose.prod.yml up -d
curl -fsS https://$DOMAIN/api/v1/ready
```

Full runbook (DNS, firewall, TURN, backups, updates, troubleshooting):
[`docs/deployment.md`](docs/deployment.md).

## Mobile and PWA

- **PWA:** visit the site and install from the browser; the shell works offline,
  `/api/` and `/ws/` are never cached.
- **Android:** `cd src/frontend && npm run cap:sync && npm run cap:android`
  (or use the `android-debug.yml` workflow for an APK).
- **iOS:** PWA works today; `.ipa`/TestFlight requires an Apple Developer
  account. See [`docs/mobile.md`](docs/mobile.md) and
  [`docs/building-binaries.md`](docs/building-binaries.md).

## Security

- No plaintext, keys, or secrets on the server; no message storage or history.
- Join tokens are single-use; secret verification is constant-time and
  rate-limited fail-closed.
- Strict CSP, no inline/remote scripts, self-hosted fonts and Ruffle,
  sandboxed game iframes without same-origin.
- Reports contain categorical metadata only (no chat content).
- Link management tokens are hashed; unsafe targets and credential-bearing query
  keys are rejected; medium/high links require a single-use confirmation token.
- Link AI has no external egress and is disclosed in the API/UI.
- Policy and reporting: [`SECURITY.md`](SECURITY.md).
- Threat model: [`docs/threat-model.md`](docs/threat-model.md).
- Privacy notice: [`docs/privacy-notice.md`](docs/privacy-notice.md).

## Limitations

- Single backend instance: Quick Match queue and WebSocket rooms are in-process.
  Scaling out requires moving both to Redis.
- No accounts, history, search, or offline message delivery — by design.
- Group mode (3–8) has no per-message forward secrecy (documented trade-off).
- Reference stack has no WAF; volumetric DoS is out of scope.
- External game embeds are opt-in and can see your IP.
- Link AI can be evaded and does not guarantee destination safety; credential-like
  query keys are rejected, but other query strings are retained.
- `python -m scripts.purge_links` must be scheduled by the operator before launch.

## Documentation index

| Document | Purpose |
| --- | --- |
| `docs/architecture.md` | Components, data stores, flows, scaling |
| `docs/threat-model.md` | Assets, adversaries, residual risks |
| `docs/privacy-notice.md` | Data processed, retention, third parties |
| `docs/security-disclosure.md` | How to report vulnerabilities |
| `AI-USE.md` | AI feature disclosure, data rules, assistance record |
| `docs/incident-response.md` | Detect/contain/recover runbook |
| `docs/acceptance-criteria.md` | v1.0.0 release checklist |
| `docs/deployment.md` | Oracle ARM + Caddy + TURN operations |
| `docs/api/openapi.{json,yaml}` | REST API contract |
| `docs/api/websocket-protocol.md` | WS frames, limits, close codes |
| `docs/ci.md`, `docs/building-binaries.md` | CI and release builds |
| `docs/mobile.md` | Capacitor/iOS/Android specifics |
| `docs/BOTTLENECKS.md` | Known constraints + test matrix |

## License

See [`LICENSES.md`](LICENSES.md) for third-party assets (Ruffle, fonts, SWFs)
and their licenses.
