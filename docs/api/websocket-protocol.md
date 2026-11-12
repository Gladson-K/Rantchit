# WebSocket protocol

Two endpoints: `/ws/chat` (room relay) and `/ws/match` (Quick Matchmaking).
Frames are JSON text. The server relays opaque payloads and never inspects
encrypted content.

Base URLs: `ws://localhost:8000` (dev), `wss://<domain>` (prod). All handshakes
must pass an exact-match `Origin` allow-list (`ALLOWED_ORIGINS`).

## `/ws/chat`

Query: `room_id=<uuid>&token=<one-time-join-token>`.

The token comes from `POST /api/v1/rooms/<uuid>/join-token` (body
`{"room_secret": "<base64url>"}`), is valid for 120 s, and is consumed on use.
Acceptance also checks room existence/status/expiry and the atomic participant
slot.

### Server → client

| Type | Fields | Meaning |
| --- | --- | --- |
| `connected` | `room_id`, `peer_id`, `participants`, `max_participants` | Welcome; `peer_id` is `p_<8hex>` |
| `peer_list` | `peers: [{peer_id, alias?, public_key?}]` | Roster snapshot |
| `peer_joined` | `peer_id`, `participants`, `max_participants` | Someone joined |
| `peer_public_key` | `from`, `public_key` | Existing/new peer key |
| `key_confirm` | `from`, `tag` | Opaque MKC HMAC tag relay |
| `participant_left` | `peer_id`, `participants` | Someone left |
| `pong` | — | Reply to `ping` |
| `error` | `message` | Validation/rate-limit/size error |

Chat and relayed frames are forwarded to others with `from` added; senders do
not receive their own frame.

### Client → server

| Type | Fields | Limits |
| --- | --- | --- |
| `hello` | `alias` (`^[\w \-\.]{1,32}$`, unicode) | Roster only, not authz |
| `public_key` | `public_key` (base64url, 65-byte uncompressed P-256) | ≤ 8 frames/connection |
| `key_confirm` | `tag` ≤ 100 chars | frame ≤ 256 B |
| `message` | `nonce`, `encrypted_payload`, optional `msg_id` | ≤ 16 KB, 120/min/IP |
| `signal` | `to?`, WebRTC payload | ≤ 32 KB, 240/min/IP |
| `game` | `to?`, encrypted move | ≤ 8 KB, 600/min/IP |
| `presence` | ephemeral status | ≤ 1 KB |
| `ping` | — | — |
| `leave` | — | Graceful close |
| `destroy` | — | Marks room destroyed, closes all sockets |

`signal`/`game`/`presence` use the optional `to` peer id for unicast; otherwise
they broadcast. Unknown types are ignored. Invalid JSON is ignored.

### Close codes

| Code | Reason |
| --- | --- |
| 1000 | Normal leave / room destroyed / matched (match socket) |
| 1008 | Invalid origin, missing/invalid room or token, room full, expired/destroyed, policy |
| 1011 | Internal error |
| 1013 | Quick Match disabled |

## `/ws/match`

Query: optional `request_id` for idempotent reconnect.

### Server → client

| Type | Fields |
| --- | --- |
| `queued` | `position`, `peer_id`, optional `heartbeat: true` |
| `matched` | `match_id`, `room_id`, `token`, `report_token`, `session_secret`, `role` (`host`/`guest`), `expires_at`, `safety` |
| `timeout` | — (no peer; socket closed 1000) |
| `error` | `code` (`match_failed`) |

After `matched`, the client closes the match socket and opens `/ws/chat` with
`room_id` + `token`. `session_secret` is the shared KDF salt for the ephemeral
ECDH session; it is not a room URL secret. The server has already discarded the
plaintext room secret.

`safety` = `{age_gate: true, report_available: true, ttl_minutes, max_participants: 2}`.

## Rate limiting

Fixed windows keyed by hashed IP. Relay endpoints return WebSocket `error`
frames (HTTP endpoints use `429` with `Retry-After`, `X-RateLimit-*`).
Defaults: messages 120/min, signals 240/min, games 600/min, join 30/min,
create 100/h, destroy 30/h, report 20/h, TURN 120/h. Quick Match queueing is
also bounded in-process.

## Security notes

- The server must never log or persist `encrypted_payload`, keys, tags, tokens,
  or secrets.
- Payloads are AES-256-GCM with unique 12-byte nonces and
  `AAD = "RANTCHIT-XBF-MKC-v1" | transcript`.
- MKC tags prevent silent relay MITM; SAS is the human check.
- Tokens are single-use; reconnect requires a fresh token (or match reconnect
  via `request_id` within TTL).
