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
- [x] Short links strip fragments, reject unsafe targets and credential-bearing
  query keys, hash management tokens, fail closed on link rate-limit outage, and
  support revocation/hard delete.
- [x] Local AI URL-risk screening is deterministic, disclosed, advisory-only,
  performs no external fetch, and requires a single-use server-issued token for
  medium/high links; direct `?confirm=1` bypass is rejected.
- [ ] Daily `python -m scripts.purge_links` schedule configured by the operator.

## Backend

- [x] `pytest` green: 109 passed, 1 skipped, including link/AI/migration tests.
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
- [x] PWA manifest, icons, offline shell, SW excludes `/api/`, `/ws/`, `/s/`.
- [x] Secure Links screen: create, AI panel, copy, open, revoke; CDP smoke passed
  with no console errors or CSP violations.
- [x] No console errors or CSP violations in the browser matrix.

## Mobile

- [x] Capacitor 7 config (`app.rantchit.chat`), `cap:sync` documented.
- [x] Android debug APK workflow builds `assembleDebug`.
- [x] iOS path documented (PWA now; Archive/TestFlight when signing exists).
- [x] WebView constraints documented (gesture audio, analyser, TURN/TLS 443).
- [x] Android debug APK built locally with JDK 21/SDK 35; `app-debug.apk` verified
  with `aapt`, contains secure-link assets, and is excluded from git.
- [ ] Android debug APK smoke-tested on a device (`adb devices` shows no attached
  device; owner action when hardware is available).

## Operations

- [x] Production + dev compose configs validate; link env vars documented.
- [x] AI compliance, security, and privacy review agents run; findings for
  confirmation bypass, no-store, fail-closed limits, secret-key defaults, XFF
  trust, query secrets, and retention were remediated.
- [x] Hub `DATA-MAP.md`/`RISK-REGISTER.md` updated for short-link data and local AI.
- [ ] Named human release/privacy sign-off and SBOM/dependency gate recorded
  (owner action; not claimable by the agent).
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
- [x] README is the current product/deploy guide; `AI-USE.md` records AI
  assistance, disclosure, human verification, and residual risks.
- [x] Empty scaffolding removed (K8s/compose stubs, legacy modules).
- [ ] `v1.0.0` tag + GHCR multi-arch images published.
