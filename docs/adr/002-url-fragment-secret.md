# ADR-002: Room secret in the URL fragment

- Status: Accepted
- Date: 2026-11

## Context

An invite link must transfer the room key from one browser to another without
sending it to the server, and without extra copy/paste steps.

## Decision

- The client generates a random 32-byte `roomSecret`, base64url-encodes it, and
  puts it in the URL **fragment**: `/room/<uuid>#<secret>`.
- The client sends only `SHA-256(roomSecret)` (hex) to `POST /api/v1/rooms`.
- The relay never receives the fragment: browsers do not include it in HTTP
  requests or WebSocket handshakes, and the app sets
  `Referrer-Policy: no-referrer`.
- Quick Match rooms follow the same model but the server mints a throwaway
  secret, hashes it, then **discards the plaintext**; matched clients receive a
  shared KDF salt (`session_secret`) over the authenticated match socket and
  join with one-time tokens (`?match=1` + `sessionStorage`), never a URL secret.

## Consequences

- Keys are not in server logs, proxies, or analytics.
- The fragment remains in browser history and can be copied — that is the
  capability. “Destroy Room” invalidates the server record; peers also drop
  keys on leave.
- Any XSS would be able to read the fragment; CSP and dependency hygiene are
  therefore security-critical (ADR-005).
- Users must treat the full invite URL as the password.
