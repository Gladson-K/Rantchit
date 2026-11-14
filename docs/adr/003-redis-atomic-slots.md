# ADR-003: Redis atomic participant slots and one-time tokens

- Status: Accepted
- Date: 2026-11

## Context

Postgres is the durable metadata store, but slot accounting and join-token
consumption are hot, short-lived, and must be race-safe. Two browsers clicking
“join” at the same moment must not exceed the room cap, and a token must not be
replayable.

## Decision

Redis owns ephemeral coordination:

- **Slots:** `INCR room:<id>:slots` with TTL verification and `DECR` on
  disconnect. The authoritative check happens at WebSocket accept, not at the
  earlier REST pre-check.
- **Join tokens:** random 32-byte base64url values stored at
  `room:<id>:token:<token>` with a 120-second TTL and consumed atomically
  (`GETDEL`), so a token works once.
- **Ephemeral public keys:** in-process room manager state (single instance),
  never Postgres.
- **Rate limits:** fixed-window counters per hashed IP (`ratelimit:ip:*`), with
  headers (`X-RateLimit-*`, `Retry-After`). Secret-guessing endpoints
  (join) fail **closed** when Redis is down; relay traffic fails open to avoid
  taking down active rooms.
- **Quick Match:** waiter deque is in-process; tokens/report tokens live in
  Redis with TTLs.

## Consequences

- Redis is intentionally non-persistent (`appendonly no`); a restart drops
  tokens/slots and clients rejoin with a valid secret.
- Quick Match assumes **one backend instance**. Scaling out requires moving the
  queue to Redis first.
- Slot release on crash relies on TTL/cleanup and is best-effort.
