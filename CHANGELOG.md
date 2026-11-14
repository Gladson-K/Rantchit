# Changelog

All notable changes to Rantchit. Format based on Keep a Changelog; versioning
follows SemVer.

## [1.0.0] - 2026-11-12

First production-oriented release: ephemeral E2EE chat, Quick Match, voice,
Flash arcade, PWA/mobile shells, hardened API, and Oracle/TURN deployment.

### Added

- **E2EE (XBF-MKC v1):** ephemeral P-256 ECDH, dual HKDF-SHA256 keys,
  AES-256-GCM with transcript-bound AAD, mutual HMAC key confirmation, SAS
  (digits/words/emojis), group key mode for 3–8 peers.
- **Rooms:** secret-in-fragment invites, SHA-256 secret verification, TTL and
  participant caps, atomic Redis slots, 120 s single-use join tokens, destroy.
- **Quick Match:** `/ws/match` queue/pairing/timeout, server-minted throwaway
  room secret, shared KDF salt, age gate, STRANGER banner, REPORT, NEXT
  STRANGER requeue, categorical reports.
- **Voice/video and games:** opaque `signal`/`game` relay, peer roster,
  WebRTC voice with optional Cloudflare Realtime TURN (`GET /api/v1/turn`).
- **Flash arcade:** vendored Ruffle 0.7.1, curated catalog, allow-listed
  embeds, local `.swf` via `blob:` (never uploaded), CSP allowances.
- **UX:** dark/ivory retro themes with persistence and system preference,
  responsive room/chat UI, accessible modals, countdown and connection states.
- **PWA:** manifest, maskable icons, install shortcuts (`?quickmatch=1`), service
  worker (shell precache, network-first navigation, offline page), offline
  fonts, `theme-boot.js`.
- **Mobile:** Capacitor 7 shells (`app.rantchit.chat`), Android debug APK
  workflow, iOS/PWA guidance, icon/splash generation.
- **API/ops:** `/api/v1/meta`, `/api/v1/ready`, request ids, rate-limit headers,
  Alembic startup migrations, OpenAPI export, per-IP limits.
- **Deployment:** production Compose, Caddyfile with TLS/HSTS, `.env.example`,
  backup script, Oracle Always Free ARM runbook, incident response and security
  disclosure policies, ADRs, acceptance criteria.
- **CI:** backend tests, Docker builds, PWA/Ruffle asset checks, multi-arch
  GHCR release workflow.

### Changed

- Frontend build uses `npm ci` with a Linux-generated lockfile.
- Pre-paint theme script moved to an external file for strict CSP.
- Google Fonts replaced with six self-hosted WOFF2 files (OFL).
- Room size default remains 2; configurable up to 8.
- Empty Kubernetes/legacy scaffolding removed; docs consolidated.

### Fixed

- Blank screen on multi-user rooms and roster state races.
- Stale per-connection public keys after reconnect.
- Quick Match requeue could leave users in the same room.
- CSP violations from inline theme boot and remote fonts.
- Flash local/URL loading blocked by `connect-src`.
- WebSocket test compatibility with `websockets` 12 legacy exceptions.
- Frontend Docker builds failing on platform-specific Rollup binaries.

### Security

- No message/plaintext/key persistence; payloads never logged or inspected.
- Fail-closed join verification when the rate-limit store is unavailable;
  origin allow-list on both WebSocket endpoints.
- One-time token consumption (`GETDEL`) and constant-time secret comparison.
- Strict CSP (`wasm-unsafe-eval`, `blob:` connect/media/worker as needed),
  `frame-ancestors 'none'`, sandboxed external embeds, no analytics.
