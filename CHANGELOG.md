# Changelog

All notable changes to Rantchit. Format based on Keep a Changelog; versioning
follows SemVer.

## [Unreleased]

### Added

- Secure short links at `/links` and `/s/{code}`: HTTPS-only target validation,
  fragment stripping, credential-bearing query-key rejection, expiry, hashed
  management token, revocation/hard delete, click outcomes, and create/open rate
  limits that fail closed when Redis is unavailable.
- Local deterministic `rantchit-lexical-url-risk` model with Article 50-style
  disclosure, visible reasons, and single-use token-backed human confirmation for
  medium/high risk. No external model/API call, downloaded weights, or unsafe
  deserialisation.
- Dev/prod proxying for `/s/*`, service-worker bypass, meta capabilities, OpenAPI
  refresh, docs/privacy/threat/AI-use updates, and CDP/browser smoke driver.

### Security and governance fixes

- Replaced client-controlled `?confirm=1` with a 120 s Redis-backed confirmation
  token bound to code + IP hash, consumed by a same-origin JSON POST.
- Added `Cache-Control: no-store` to every link response including create and
  interstitial; removed codes from logs; hardened `SECRET_KEY` placeholder
  rejection and trusted-edge `X-Forwarded-For` handling.
- Added `python -m scripts.purge_links` for 90 d link / 30 d click retention,
  FK cascade in migration 003, service-worker cache-version bump, and redacted
  CDP link smoke output.

### Verification and AI assistance

- AI assistance: `opencode/big-pickle` under the workspace AI governance policy.
- Data used: only local, de-identified source code and synthetic test URLs;
  no secrets, room content, personal data, or restricted datasets were sent to
  a model or web tool.
- Human verification performed: 109 backend tests passed (1 skipped), Docker
  frontend/backend builds passed, dev/prod compose config validated, CDP smoke
  passed for link create → AI panel → interstitial → confirm → revoke with no
  console errors or CSP violations, and a local debug APK was built with JDK 21/
  Android SDK 35 (`app-debug.apk`, SHA-256
  `061061155d5e5b6524fec93deca6a5519cf89b2617113fb7012ef95396fd8960`).
- Residual risk: lexical AI screening is advisory and evadable; named human
  release/privacy sign-off, SBOM gate, and physical-device smoke are still owner
  actions (AI/security/privacy review agents were run and remediated; hub data
  map/risk register were updated with approval; `adb devices` shows no device).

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
