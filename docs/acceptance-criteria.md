# v1.0.0 acceptance criteria

A release is shippable when every box below is checked on the release commit.
Automated gates run in `.github/workflows/ci.yml`; browser checks use the CDP
drivers described in `docs/BOTTLENECKS.md`.

## Security and privacy

- [x] Plaintext, private keys, and room secrets are never sent to the server.
- [x] `encrypted_payload` is never inspected, logged, or persisted.
- [x] Postgres stores only room/report metadata; Redis holds only TTL state.
- [x] Join tokens are single-use (120 s) and secret comparison is constant-time.
- [x] Room secret hash is required for join; guessing is rate-limited fail-closed.
- [x] Origin checks reject unknown WebSocket origins.
- [x] XBF-MKC v1: transcript, SAS, mutual confirmation, AEAD AAD binding tested.
- [x] CSP has no inline/remote scripts; fonts and Ruffle self-hosted.
- [x] No analytics/tracking; localStorage/sessionStorage keys documented.
- [x] Destroy/expiry closes sockets and rejects further joins.
- [x] Reports contain categorical metadata only (no content/aliases).

## Backend

- [x] `pytest` green (unit + API + matchmaking + TURN), including migration tests.
- [x] `/api/v1/meta`, `/api/v1/ready`, rate-limit headers, request ids.
- [x] Room TTL/cap clamps enforced; `max_participants` 1–8.
- [x] Frame size and per-IP rate limits for message/signal/game/join/destroy.
- [x] Quick Match pairing, timeout, requeue, match/report tokens.
- [x] `GET /api/v1/turn`: disabled → STUN, cached credentials, 503 fallback.
- [x] OpenAPI JSON/YAML regenerated and current.
- [x] Alembic migrations run on startup when `RUN_MIGRATIONS=true`.

## Frontend

- [x] TypeScript build and Vite production bundle pass in Docker CI.
- [x] Dark/ivory theme cycle persists and respects system preference.
- [x] Create/invite/join/chat/SAS/confirm/destroy days work across two tabs.
- [x] Multi-participant roster, aliases, reconnect/disconnect states.
- [x] Quick Match: age gate, STRANGER banner, REPORT, NEXT STRANGER requeue.
- [x] Voice/video controls degrade cleanly (no permission/unsupported states).
- [x] Flash: curated catalog, allow-listed URL, local `.swf` (never uploaded).
- [x] PWA manifest, icons, offline shell, SW excludes `/api/` and `/ws/`.
- [x] No console errors or CSP violations in the browser matrix.

## Mobile

- [x] Capacitor 7 config (`app.rantchit.chat`), `cap:sync` documented.
- [x] Android debug APK workflow builds `assembleDebug`.
- [x] iOS path documented (PWA now; Archive/TestFlight when signing exists).
- [x] WebView constraints documented (gesture audio, analyser, TURN/TLS 443).

## Operations

- [x] Production compose + Caddyfile validate; secrets required via `.env`.
- [x] Healthchecks, log rotation, single-instance caveat documented.
- [x] Backup script produces gzip dump; restore steps documented.
- [x] Deployment runbook covers Oracle ARM, DNS/TLS, TURN, updates, rollback.
- [x] Incident response + disclosure policy published.
- [ ] Deployed smoke test on the operator domain (TLS ≥ A, HSTS, CSP, SW).
- [ ] Owner-provided Cloudflare TURN key/token and domain confirmed.
- [ ] `security@`/`privacy@` mailboxes monitored; `security.txt` published.
- [ ] Reports purge job/schedule configured (recommended 90 days).

## Release hygiene

- [x] `CHANGELOG.md` v1.0.0 entry.
- [x] README is the current product/deploy guide.
- [x] Empty scaffolding removed (K8s/compose stubs, legacy modules).
- [ ] `v1.0.0` tag + GHCR multi-arch images published.
