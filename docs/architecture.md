# Architecture

Rantchit is an ephemeral, zero-knowledge, 1-on-1 private chat (2–8 participant
rooms) with Quick Match, voice/video, and a curated Flash arcade. The server is
an encrypted relay and room-lifecycle coordinator.

## System context

```
Browser A ── HTTPS ──┐                  ┌── Postgres 16 (metadata only)
Browser B ── HTTPS ──┼── Caddy/nginx ── FastAPI/uvicorn ── Redis 7 (ephemeral)
Browser C ── HTTPS ──┘   (TLS, CSP)     │
                                        └── Cloudflare Realtime TURN (opt-in)
```

- **Frontend:** React 18 + TypeScript + Vite + Tailwind, Web Crypto API,
  Web Audio, WebRTC. Installable PWA (`manifest.json` + `sw.js`), Capacitor 7
  shells for iOS/Android.
- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2 async (`asyncpg`), Alembic,
  `redis.asyncio`, in-process WebSocket room manager.
- **Infra:** Docker Compose, Caddy 2 (automatic TLS) or nginx, Postgres,
  Redis. Reference production stack: `infra/docker-compose.prod.yml`.

## Repository layout

```
src/frontend/       SPA, PWA assets, vendored Ruffle, Capacitor config
src/backend/        FastAPI app, models, migrations, tests
infra/              Production compose, Caddyfile, backups
docs/               Runbooks, API, ADRs, security/privacy docs
.github/workflows/  CI, GHCR images, Android debug APK
```

## Frontend

| Area | Modules |
| --- | --- |
| Routing/screens | `App.tsx`, `pages/HomeScreen.tsx`, `pages/RoomScreen.tsx` |
| Crypto | `lib/crypto.ts` (XBF-MKC v1), `lib/secureStore.ts` |
| Transport | `lib/websocket.ts`, `lib/api.ts`, `lib/match.ts` |
| Media | `lib/webrtc.ts`, `lib/voice.ts`, `lib/ice.ts` |
| Arcade | `lib/flashCatalog.ts`, `components/games/RuffleFlash.tsx` |
| PWA/mobile | `public/{manifest.json,sw.js,offline.html}`, `capacitor.config.ts` |
| UI system | `components/RetroUI.tsx`, theme tokens in `src/index.css` |

## Backend

| Module | Responsibility |
| --- | --- |
| `app/main.py` | App factory, middleware, routers, lifecycle |
| `app/endpoints/rooms.py` | Create/inspect/join-token/destroy (secret hash + rate limits) |
| `app/endpoints/ws.py` | `/ws/chat` relay: keys, confirmations, messages, signal/game frames |
| `app/endpoints/match.py` | `/ws/match` queue, pairing, session secret, reports |
| `app/endpoints/reports.py` | `POST /api/v1/report` |
| `app/endpoints/turn.py` | `GET /api/v1/turn` short-lived TURN credentials |
| `app/endpoints/meta.py` | `GET /api/v1/meta`, `/ready`, capabilities |
| `app/websocket_manager.py` | In-process rooms, peer ids, pubkeys, aliases |
| `app/security.py` | SHA-256 helpers, constant-time compare, IP hashing |
| `app/config.py` | Settings + CSP + limits |

## Data stores

### Postgres (durable metadata)
`rooms(id, secret_hash, status, created_at, expires_at, destroyed_at,
ip_hash, max_participants)`; `reports(id, room_id, reason, reporter_ip_hash,
reported_peer_id, created_at)`. No messages, keys, or aliases.

### Redis (ephemeral, TTL-only)
- `room:<id>:slots` — atomic participant counter (`INCR`/`DECR`).
- `room:<id>:token:<t>` — one-time join token, 120 s, consumed with `GETDEL`.
- `match:*`, `report:*` — match tokens/report tokens with TTLs.
- `ratelimit:ip:<hash>:<kind>` — fixed windows (messages, join, report, TURN).

### Browser storage
- `localStorage`: theme preference, age acknowledgement, optional ICE override.
- `sessionStorage`: Quick Match secret/token/role/report token and alias; cleared
  on leave, requeue, or new room.
- URL fragment: invite room secret (never transmitted).

## Core flows

### Create and join (pairwise)
1. Client generates `roomSecret`, displays `/room/<uuid>#<secret>`.
2. `POST /api/v1/rooms` with `SHA256(secret)` and TTL/cap.
3. Peer opens the link; `POST /rooms/<uuid>/join-token` proves knowledge of the
   secret (rate-limited, fail-closed) and returns a 120 s one-time token.
4. `/ws/chat?room_id=&token=` accepts after origin, token, expiry, and slot
   checks; the client drops the token.
5. Ephemeral P-256 keys are relayed; both derive the session key; tags are
   exchanged (MKC); SAS is shown; messages flow as AES-256-GCM frames.

### Quick Match
1. `/ws/match` enqueues the socket (in-process deque); the server mints a room
   and a throwaway secret, stores only its hash, and hands each client a
   one-time token plus the shared `session_secret` KDF salt.
2. Both clients open `/ws/chat` with match tokens (no URL secret), establish
   keys with the salt, and show STRANGER safety UI (REPORT / NEXT STRANGER).
3. NEXT STRANGER may requeue into a different room; REPORT records categorical
   metadata only.

### Voice/video and games
WebRTC offers/answers/ICE and encrypted game moves travel as opaque `signal`
and `game` frames (`to` routing hint). Media is peer-to-peer; TURN credentials
come from `/api/v1/turn` when configured, otherwise STUN-only.

### Expiry and destroy
Room TTL is 60 min default (max 24 h). Expired/destroyed rooms reject joins and
have sockets closed. “Destroy Room” marks the row destroyed and closes the room
immediately; clients wipe keys on leave.

## Security invariants

1. Plaintext and private keys never leave the browser.
2. Encrypted payloads are never inspected, logged, or persisted.
3. `encrypted_payload` is stored only inside WebSocket frames in memory.
4. The relay cannot derive keys or forge matching key-confirmation tags.
5. Metadata is minimal and time-bounded.
6. The API fails closed on secret-verification dependencies, open on relay
   rate-limit dependencies.

## Scaling and failure

- Scale **vertically** or shard by room; multi-instance requires moving the
  room manager and Quick Match queue to Redis (not implemented).
- Redis restart: tokens/slots vanish; clients rejoin with a valid secret.
- Postgres outage: room creation/join disabled; existing relay sockets continue
  until expiry.
- Frontend is offline-capable for the shell; chat/voice require connectivity.

See `docs/api/websocket-protocol.md`, ADRs 001–005, and
`docs/deployment.md` for operations.
