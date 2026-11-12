# ADR-004: No store-and-forward; metadata-only persistence

- Status: Accepted
- Date: 2026-11

## Context

Ephemeral, zero-knowledge chat should not accumulate message history on the
server, even encrypted. The relay only needs enough state to coordinate rooms
and route frames.

## Decision

- **Messages are never persisted.** Chat, voice signalling, and game frames
  are relayed to connected sockets and dropped. The server does not inspect or
  log `encrypted_payload`.
- **Postgres stores only room metadata:** id, secret hash, status,
  timestamps/expiry, creator IP hash, participant cap.
- **Reports store only categorical metadata:** room id, reason enum, reporter
  IP hash, reported peer id, timestamp. No content, no free text, no aliases.
- **Redis stores ephemeral coordination** (slots, tokens, rate buckets) with
  TTLs and no persistence.
- **Logs** include method/path/status/request-id and lifecycle events, never
  payloads, secrets, tokens, or message content.

## Consequences

- No server-side backup can leak conversations or keys.
- No history, search, or offline delivery — by design.
- Abuse handling is limited to reports and rate limits; moderators cannot read
  chats.
- Operational debugging relies on metadata, not message replay.
