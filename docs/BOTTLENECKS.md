# Rantchit — Bottlenecks, Risks & Fixes

This document tracks the known bottlenecks and pitfalls in the **voice chat**
and **arcade (games, including Flash)** features, the evidence for each, the
mitigation applied in the current pass, and what remains.

Scope notes:
- The server is a zero-knowledge relay. Everything below is about *transport,
  scale, and browser/IAB concerns* — never about inspecting payloads.
- Severity: **S1** = breaks the feature in common conditions, **S2** = degraded
  or fragile, **S3** = cosmetic / future-proofing.
- "Fixed" means code changed in this pass; "Documented" means only tracked here.

---

## 1. Voice chat

### 1.1 Mesh topology is O(N²) — S1 (scale)
Every participant opens a direct `RTCPeerConnection` to every other participant
(`src/frontend/src/lib/webrtc.ts`, `VoiceCall`). A room of `N` peers therefore
needs `N·(N-1)` directed signal handshakes and every peer uploads its audio
`N-1` times.

| Peers | Peer connections (total) | Connections per peer | Upload streams per peer |
|-------|--------------------------|----------------------|-------------------------|
| 2     | 2                        | 1                    | 1                       |
| 4     | 12                       | 3                    | 3                       |
| 8     | 56                       | 7                    | 7                       |

Evidence: `src/backend/tests/test_relay_scale.py::TestMultiUser::test_full_mesh_signal_volume`
asserts the `N·(N-1) == 56` signal volume for a full 8-peer room.

**Impact:** uplink saturation and CPU/encode cost grow quadratically; mobile
clients choke first. Rooms are capped at 8 (`ROOM_MAX_PARTICIPANTS_LIMIT`,
`src/backend/app/config.py`).

**Mitigation (Documented):** for more than ~4 speakers, move to an SFU
(LiveKit / mediasoup / Janus) so each client has one upload and one download.
The signalling relay already carries opaque frames, so the client transport is
the only change required.

### 1.2 STUN-only ICE — no TURN — S1 (connectivity)
`ICE_SERVERS` previously hard-coded a single public Google STUN server. STUN
alone cannot traverse symmetric NAT or restrictive corporate/mobile networks;
~8–20% of real-world pairs fail to connect.

**Fixed (partial):**
- ICE configuration is now loadable: `loadIceServers()` reads
  `window.__RANTCHIT_ICE__` or `localStorage["rantchit_ice"]` and falls back to
  public STUN (`src/frontend/src/lib/webrtc.ts`).
- `hasTurnConfigured()` detects whether a `turn:`/`turns:` URL is present and
  the Voice panel warns when only STUN is configured.

**Remaining (Documented):** deploy a TURN server (coturn) and inject the config,
e.g.:

```html
<script>
  window.__RANTCHIT_ICE__ = [
    { urls: "stun:stun.l.google.com:19302" },
    { urls: "turn:turn.example.com:3478", username: "user", credential: "pass" }
  ];
</script>
```

TURN credentials should be **time-limited** (coturn REST API / `turn_credentials`).
TURN relays encrypted media only — the server still cannot decrypt DTLS-SRTP.

### 1.3 Signalling rate limit is per-IP and shared behind NAT — S1
Relay frames are rate-limited by a hash of the **client IP**:

- `src/backend/app/endpoints/ws.py:136` — `is_rate_limited()` keys on
  `ratelimit:ip:{ip_hash}:{kind}`.
- `src/backend/app/config.py:33` — `RATE_LIMIT_SIGNALS_PER_MINUTE = 240`.

Two problems:
1. Several peers behind the same NAT (home/office Wi-Fi) **share one 240/min
   budget**. A busy multi-peer ICE negotiation can exhaust it and the relay
   returns `"signal rate limit exceeded."`, silently killing the call.
2. Behind a reverse proxy the IP is wrong unless `TRUST_PROXY_HEADERS=true`,
   so *everyone* can collapse into one bucket.

Evidence: `test_relay_scale.py::TestRelayRateLimit::test_per_ip_signal_budget_is_finite`.

**Mitigation (Documented):** key the signal bucket per **connection/peer id**
(or per room), not per IP, and raise the window for `signal` specifically. IP
buckets are still appropriate for `create`/`join`.

### 1.4 `Permissions-Policy` disabled the microphone — S1 (fixed)
`src/backend/app/main.py` was sending `Permissions-Policy: camera=(),
microphone=(), geolocation=()` on every response. Applied to a document, that
header **turns the microphone off**, so voice only worked because nginx serves
the SPA *without* the header. Fragile and inconsistent across the two front
doors (nginx vs Caddy).

**Fixed:** `PERMISSIONS_POLICY` is now `camera=(), microphone=(self),
geolocation=()` (`src/backend/app/config.py:44`, used at
`src/backend/app/main.py:51`) and the same value is set by `nginx.conf` and the
Caddyfiles. `microphone=(self)` grants the SPA access while keeping it off for
any framed third-party content.

### 1.5 The SPA had no Content-Security-Policy — S2 (fixed)
`docs/adr/005-strict-csp.md` is an empty stub and neither `nginx.conf` nor the
Caddyfiles emitted a CSP, so the shipped app ran with no CSP at all while the
backend advertised one on JSON only.

**Fixed:** a strict CSP is now emitted for the SPA (see §2.1), including
`worker-src 'self' blob:` and `'wasm-unsafe-eval'` needed by Ruffle.

### 1.6 AudioContext starts suspended (autoplay policy) — S2 (fixed)
`monitorStream()` created an `AudioContext` that may begin in the `suspended`
state, so the speaking indicator never lit. **Fixed:** the context is now
resumed if suspended (`src/frontend/src/lib/webrtc.ts`, `monitorStream`).

### 1.7 Media leaks on peer leave — S2 (fixed)
On `participant_left`, the level monitor and the `remoteStreams`/`speaking`
entries were not removed, leaking an `AudioContext` per departed peer and
leaving ghost tiles. **Fixed:** `cleanupPeerMedia()` drops the monitor, stream,
and speaking flag for the peer (`src/frontend/src/pages/RoomScreen.tsx`).

### 1.8 Voice was not gated on key readiness — S2 (fixed)
Signalling frames are E2E-encrypted, so starting voice before the session key
existed produced silent failures. **Fixed:** `startVoice()` refuses until the
key is confirmed, and `VoicePanel` disables the button with a reason
(`disabled` / `disabledReason` props).

### 1.9 No ICE-restart / reconnection — S3 (documented)
`onconnectionstatechange` now surfaces `failed` to the UI (with a TURN hint),
but there is no automatic ICE restart or peer renegotiation. **Remaining:** add
`restartIce()` on transient failures and retry with backoff.

---

## 2. Arcade (games, including Flash)

### 2.1 Strict CSP blocks external games and scripts — S1 (fixed for the SPA)
The planned CSP (ADR-005) is `default-src 'self'`, `object-src 'none'`, with no
`frame-src`, which forbids framing internet games and loading CDN scripts.

**Fixed:** the SPA CSP (nginx + Caddy + `CONTENT_SECURITY_POLICY`) now includes:

```
script-src 'self' 'wasm-unsafe-eval';   # Ruffle WASM, still no remote JS
worker-src 'self' blob:;                # Ruffle worker
frame-src 'self' https:;                # opt-in external game frames
```

Narrow `frame-src` to a host allow-list if you do not want any external frames.
Note the app itself never loads remote scripts — external games run only inside
a cross-origin sandboxed iframe, which has its own CSP.

### 2.2 Hotlinking internet games leaks user IPs — S1 (privacy)
Framing an arbitrary third-party game exposes each user's IP and lets the game
host set its own cookies, which is at odds with the app's privacy posture.
There is also no guarantee a "retro game URL" still resolves or is safe.

**Fixed (mitigation):**
- External games are **opt-in**: the user pastes a URL and confirms an explicit
  privacy warning (`src/frontend/src/components/games/ExternalGameFrame.tsx`).
- URLs are validated: https only (or a same-origin `/path`), and the host must
  be in `EXTERNAL_GAME_HOSTS` (`src/frontend/src/lib/constants.ts`).
- The iframe uses `sandbox="allow-scripts allow-pointer-lock"` **without**
  `allow-same-origin`, so it runs in an opaque origin, plus
  `referrerpolicy="no-referrer"`.

**Remaining (Documented):** prefer self-hosting/curating games over hotlinking.

### 2.3 Flash is end-of-life — S1 (fixed for delivery)
No browser runs `.swf` natively anymore, so "retro Flash" needs a WASM
emulator.

**Fixed:** `RuffleFlash` (`src/frontend/src/components/games/RuffleFlash.tsx`)
loads the **self-hosted** Ruffle runtime from `RUFFLE_URL`
(`/ruffle/ruffle.js`) and plays a curated `/games/*.swf`, an allow-listed https
`.swf`, or a local file decoded from a `blob:` URL (never uploaded). It never
pulls Ruffle from a third-party CDN, so it satisfies `script-src 'self'`.

**Fixed:** Ruffle **0.7.1** is now vendored in
`src/frontend/public/ruffle/` (release artifacts + checksums in `VERSION.json`,
licenses beside it) instead of an install-time step. The Flash Vault shows a
curated catalog (`public/games/catalog.json`, validated by
`lib/flashCatalog.ts`), a manual URL loader, and a local-file picker.
`connect-src` gained `blob:` so local `.swf` files can be fetched by the player.

### 2.4 Untrusted game code must stay isolated from crypto state — S1 (fixed)
Game/frame code must never reach the room secret, derived session key, or our
DOM.

**Fixed:** external games run only inside the sandboxed, opaque-origin iframe
described in §2.2; the built-in games are our own React components and never
touch `crypto`. The room secret lives in the URL **fragment**, which is not
sent to the relay or to any frame.

### 2.5 Licensing / bundling of `.swf` titles — S3 (documented)
Shipping commercial `.swf` files may violate their license. Bundle only
public-domain / freely-licensed titles and keep attribution.

**Fixed (policy + tooling):** `LICENSES.md` documents Ruffle's MIT/Apache-2.0
terms and the catalog rule (permissive license, author credit, per-entry
`license`/`sha256`). `public/games/catalog.json` is validated at runtime so a
malformed or off-origin entry is dropped; the first bundled title is the
Ruffle logo demo (MIT/Apache-2.0). Commercial and source-only/no-derivatives
packs (Retrocade, EvidentlyCube, Flashpoint, Armor Games) are explicitly
excluded. Archive.org embeds remain links, never stored copies.

---

## 3. The blank-screen failure mode (S1 — fixed)

Two independent bugs could leave a user staring at an empty white page
immediately after creating a room and pressing **Done**.

### 3.1 Peer roster wire format vs. UI type — S1 (fixed)

The relay speaks snake_case (`peer_id`, `alias`, `is_host`, `has_key`); the UI
model `Peer` (`src/frontend/src/lib/types.ts`) is camelCase (`peerId`,
`isHost`, `hasKey`). The raw payload was assigned straight to `Peer[]`, so
`ParticipantList` rendered `p.peerId.replace('p_', '')` on `undefined`, the
exception propagated out of render, React unmounted the whole tree, and the
page went blank — with no error UI and no console hint for the user.

**Fix:**
- `src/frontend/src/lib/peers.ts` — `normalizePeer()` / `normalizePeers()`
  convert the wire payload to the UI shape at the boundary, accepting either
  convention so a rolling deploy cannot break a live tab.
- `src/frontend/src/components/ParticipantList.tsx` — renders defensively; a
  malformed peer id can no longer throw.
- `src/frontend/src/components/ErrorBoundary.tsx` — wraps the router
  (`App.tsx`) so *any* future render crash shows the error and a reload
  button instead of a silent blank page.
- `src/backend/tests/test_relay_scale.py::TestPeerRosterContract` — pins the
  exact `peer_list` key set so a rename breaks CI, not the UI.

### 3.2 Cached SPA shell served a stale bundle — S1 (fixed)

`index.html` was served with no `Cache-Control`, so browsers applied
heuristic caching and kept the shell pointing at an old hashed bundle after
a deploy. Two tabs could therefore run *different* code — one crashing, one
working — which looks like a flaky app rather than a deploy artifact.

**Fix:** `location = /index.html` in `src/frontend/nginx.conf` now sends
`Cache-Control: no-cache, no-store, must-revalidate` (the shell always
revalidates; hashed assets stay `immutable` for a year).

**Symptoms to recognise:** white page, no React tree (`#root` empty), and in
DevTools a `TypeError` such as `Cannot read properties of undefined (reading
'replace')` originating in an `Array.map` inside the roster.

---

## 4. Cross-cutting: relay scaling

`ConnectionManager` (`src/backend/app/websocket_manager.py`) keeps connections
in **process memory**. Redis is used only for slots, one-time join tokens,
pubkeys, and rate buckets — not for fan-out.

**Impact:** the backend cannot be horizontally scaled without either:
- sticky sessions at the load balancer **plus** Redis pub/sub (or Redis
  Streams) to relay frames between instances, or
- a dedicated WebSocket gateway.

**Status:** Documented. Single-instance is fine for the current 8-participant
cap; revisit before scaling out.

### 4.1 Quick Match pairing — S2 (single instance)

`/ws/match` pairs two waiting sockets in process memory (a locked deque) and
mints a throwaway room with two one-time join tokens. The plaintext room auth
secret is generated, hashed and **discarded**; clients never need it and do the
real key exchange (XBF-MKC) inside the room, so the relay still sees only
ciphertext. Pairing state is not in Redis, so a second backend instance would
need Redis pub/sub to match across nodes (same constraint as section 4).

Safety: waiters are evicted immediately on disconnect (the socket receive is
raced against the match event), the queue times out after
`MATCH_QUEUE_TIMEOUT_SECONDS`, and each side gets a single-use `report_token`
for `POST /api/v1/report` (reason enum only; no message content is ever read).

---

## 5. Test matrix

Automated (backend, `tests/test_relay_scale.py` + `tests/test_relay_extensions.py`):

| Case | Coverage |
|------|----------|
| Single user | lone participant count, no self-echo on broadcast |
| Multi user | 8-peer roster, capacity rejection (409), targeted isolation, broadcast fan-out, full-mesh volume |
| Rate limits | per-IP signal budget exhausts and returns an error |
| Relay | oversized frame rejection, unknown target error, alias roster |
| Contract | `peer_list` key set pinned (`peer_id`/`alias`/`is_host`/`has_key`) so a rename fails CI instead of blanking the UI |
| Quick Match | two strangers paired, distinct one-time tokens, both tokens join the same room and relay, token single-use, dead waiter evicted, queue timeout, disallowed origin rejected |
| Reports | report token accepted once, replay/forged tokens rejected, invalid reason rejected, DB row stores only categorical metadata |
| Quick Match UI (browser) | two tabs matched into the same `?match=1` room, both reach `CONFIRMED (2/2)`, stranger badge/banner shown, no INVITE/DESTROY, NEXT STRANGER requeues both into a new room, REPORT modal submits, zero console errors |
| Flash Vault (browser) | self-hosted Ruffle 0.7.1 boots from `/ruffle/` (`application/wasm`), curated catalog entry plays, local `.swf` loads from a `blob:` URL and is labelled never-uploaded, zero CSP violations / runtime errors |
| Secure links (backend) | fragment stripped, unsafe targets/query keys rejected, local AI label/disclosure, low-risk 302, medium/high single-use token confirm, token revocation/hard delete, HEAD redirect, disabled-feature gating |
| Secure links (browser) | `/links` create → AI panel → `/s/{code}` interstitial → token-backed confirm → revoke; no console errors or CSP violations; SW bypasses `/s/` |

Frontend: `npm run build` (strict `tsc`) is the type gate; the arcade and voice
UI are additionally validated by an end-to-end WebSocket smoke test against the
running Docker stack.

Browser-level (headless Chrome over the DevTools Protocol, two tabs — host +
guest joining the invite URL): the room screen renders, the roster shows both
participants, mutual key confirmation reaches `CONFIRMED (2/2)`, and the
console stays free of uncaught exceptions. This is the regression test for the
blank-screen failure mode in section 3.

Not yet automated (needs a browser/Playwright + a TURN/STUN test rig):
real WebRTC media flow and autoplay/Konami behaviour. (Ruffle playback is
covered by the Flash Vault browser check above.)

---

## 6. Change log (this pass)

- Backend: `PERMISSIONS_POLICY` setting (`microphone=(self)`); CSP extended with
  `frame-src`, `worker-src`, `media-src`, `'wasm-unsafe-eval'`.
- Frontend infra: strict CSP + mic-permitting `Permissions-Policy` on
  `nginx.conf` and the Caddyfiles.
- `webrtc.ts`: configurable ICE via `loadIceServers()` / `hasTurnConfigured()`;
  `AudioContext` resume; connection-state surfaced to the UI.
- `RoomScreen.tsx` / `VoicePanel.tsx`: key-gated voice, peer-leave media
  cleanup, `failed` connection hint, TURN hint when STUN-only.
- Games: `GameMeta.kind/runtime/url`; built-in **Brick Breaker**; sandboxed
  **Web Arcade** (external HTML5); self-hosted **Flash Vault** via Ruffle.
- Tests: `tests/test_relay_scale.py` (single/multi-user, capacity, rate limit,
  peer-roster wire contract).
- Blank-screen fixes: `lib/peers.ts` roster normaliser, defensive
  `ParticipantList`, `ErrorBoundary` around the router, `no-cache` on the SPA
  shell (see section 3).
- Theme: `index.css` tokens moved to CSS variables with `[data-theme="light"]`
  overrides (ivory/ink palette, softer CRT); `lib/theme.tsx`
  (`ThemeProvider`, persisted `dark`/`light`/`auto`, pre-paint script in
  `index.html`); `ThemeToggle` in the home header and room header; `RetroWindow`
  gains `tone` so white and black windows coexist.
- API layer: `GET /api/v1/meta` (protocol/capabilities/limits), strict
  `/ready` (+ `/api/v1/ready`), `/api/v1/version`, `X-Request-ID` middleware,
  `X-RateLimit-*` / `Retry-After` headers on room endpoints, `APP_VERSION` /
  `GIT_SHA` / `QUICK_MATCH_ENABLED` settings, Alembic wired for deploys
  (`scripts/migrate.py`, entrypoint, legacy-schema stamp), and generated
  `docs/api/openapi.{json,yaml}` (`python -m scripts.export_openapi`).
- Quick Match backend: `/ws/match` pairing endpoint (`app/endpoints/match.py`),
  in-process waiting deque with disconnect eviction + timeout, throwaway room
  with two one-time join tokens, per-side single-use report tokens; migration
  `002` adds the metadata-only `reports` table and `POST /api/v1/report`
  (`app/endpoints/reports.py`); Capacitor origins added to the default allow
  list; `tests/test_matchmaking.py`.
- Flash Vault: vendored Ruffle **0.7.1** (`public/ruffle/` + `VERSION.json`),
  curated `public/games/catalog.json` validated by `lib/flashCatalog.ts`,
  catalog / URL / local-`blob:` loaders in `RuffleFlash.tsx`, `LICENSES.md`, and
  `connect-src blob:` for local files.
- CSP fix: the pre-paint theme script moved from inline JS to
  `public/theme-boot.js` (the old inline script was blocked by
  `script-src 'self'`, so first paint could flash the wrong theme).
- Quick Match frontend: home panel + `M` hotkey, 18+ gate
  (`AgeGateModal`, `rantchit_age_ok`), `/room/:id?match=1` join path that reads
  the one-time token + KDF salt from `sessionStorage` (no URL secret), stranger
  safety banner, NEXT STRANGER (auto-requeues from `location.state`) and REPORT
  modal (`components/ReportModal.tsx`, `lib/match.ts`); the matched payload now
  includes a shared `session_secret` salt while the AES key still comes from
  in-room ECDH.
- PWA/mobile: `manifest.json` (standalone, shortcuts, maskable icons),
  `sw.js` (shell + font precache, network-first navigation, never caches
  `/api/` or `/ws/`), `offline.html`, icon/splash generator, Capacitor 7 config
  (`app.rantchit.chat`), Linux lockfile + `npm ci`, Android APK workflow.
- Flash/PWA smoke (headless Chrome): Ruffle bundled + local `.swf` load
  (`status: ready`), zero CSP violations; SW active at scope `/`, cache
  `rantchit-1.0.0` includes all fonts + `offline.html`, no third-party
  requests, manifest MIME `application/manifest+json`.
- Quick Match browser regression: two tabs matched the same room,
  `CONFIRMED (2/2)`, no INVITE/DESTROY, NEXT STRANGER moved both to a
  **different** room, REPORT accepted, zero console errors.
- TURN/deploy: `GET /api/v1/turn` returns STUN-only when unconfigured and
  cached short-lived credentials when set; `tests/test_turn_api.py`;
  `infra/docker-compose.prod.yml` validates with Compose and Caddy config.
- Docs: architecture, threat model, privacy notice, disclosure, incident
  response, acceptance criteria, WebSocket protocol, ADRs 001–005, README,
  CHANGELOG.
- Verification: `pytest -q` → **92 passed, 1 skipped**; frontend production
  build via Docker (`npm ci` + `tsc` + Vite) green.
- Secure links: `003_create_short_links` migration, `app/endpoints/links.py`,
  local `app/ml/url_risk.py`, URL validator, `LinksScreen.tsx`, `/s/*` proxy in
  nginx/Caddy, SW bypass, env/rate-limit settings, meta capabilities, OpenAPI
  refresh, CDP driver `tools/cdp/links.js`, and docs/AI-use updates.
- Link review remediation: single-use confirmation token instead of `?confirm=1`,
  no-store on all link responses, fail-closed link limits, secret-key placeholder
  rejection, edge XFF overwrite, sensitive query-key rejection, retention purge,
  XFF/CSP docs, model card, redacted CDP output, SW version bump.
- Verification (secure links): `pytest -q` green; Docker frontend/backend builds;
  dev/prod compose config validated; CDP link smoke passed with zero console
  errors/CSP violations; local JDK 21/Android SDK 35 toolchain installed and
  `./gradlew assembleDebug` produced `app-debug.apk` with secure-link assets.
  Physical-device smoke still blocked because `adb devices` reports no device.
