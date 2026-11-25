# Threat model

Scope: Rantchit web/PWA and Capacitor clients, the FastAPI relay, and the
reference Docker deployment. Out of scope: compromised user devices, malicious
browser extensions, and provider-level compromise of Cloudflare/Oracle.

## Assets

| Asset | Where it lives | Impact if exposed |
| --- | --- | --- |
| Message plaintext | Browser memory only | Total confidentiality loss |
| Room secret | URL fragment, browser memory | Anyone can join/decrypt |
| Session keys | Browser memory | Total confidentiality loss |
| Room metadata | Postgres | Linkability, traffic analysis |
| Join/report tokens | Redis/sessionStorage (short TTL) | Unauthorized join / spam |
| IP hashes | Postgres/Redis | Limited linkability |
| TURN credentials | Redis cache → browser | Quota abuse (short TTL) |
| Short-link target URL | Postgres (fragment stripped) | Linkability; leaked query tokens |
| Short-link management token | Browser localStorage; hash in Postgres | Unauthorized revocation/edit |
| AI risk label/reasons | Postgres + UI | False sense of safety if trusted blindly |

## Adversaries and mitigations

### Passive network observer
Sees TLS metadata and frame sizes/timing, never payloads.
**Mitigations:** TLS 1.2+ (Caddy/nginx), AES-256-GCM payloads, no analytics.

### Malicious or compromised relay
Can drop/reorder/deny, substitute public keys, or replay frames.
**Mitigations:** XBF-MKC transcript binds both keys; mutual key-confirmation
tags fail on substitution; AEAD `AAD` binds ciphertext to the session; SAS lets
users verify out-of-band. The relay still learns metadata and can DoS.

### MITM on invite/join
**Mitigations:** the room secret is never sent; join requires a SHA-256
preimage; SAS/MKC expose a relay-level MITM; operators use HSTS.

### Malicious stranger (Quick Match)
**Mitigations:** age gate, STRANGER banner, REPORT + NEXT STRANGER, no content
storage for moderation, rate limits. Reports are categorical only.

### Abusive client / flooding
**Mitigations:** per-IP fixed-window limits (messages, signals, games, joins,
reports, TURN), frame size caps, per-connection pubkey-frame cap, one-time
tokens, participant caps.

### XSS / supply chain
**Mitigations:** strict CSP (no inline scripts, no remote scripts/fonts),
self-hosted Ruffle and fonts, `frame-ancestors 'none'`, sandboxed game iframes,
React escaping, minimal dependencies. Residual: a malicious first-party build
or dependency bundled at build time is not stopped by CSP.

### Malicious game content
**Mitigations:** curated catalog; user `.swf` never uploaded (blob: local);
external embeds require consent and run in an opaque-origin sandbox without
`allow-same-origin`; hosts allow-listed.
**Residual:** Ruffle/AS2/AS3 exploits could affect the tab; no server data or
keys are reachable from the game iframe, but the app origin runs the emulator.

### Malicious shortened link / phishing
**Mitigations:** destination validation (HTTPS, no credentials/private hosts,
no credential-bearing query keys), fragment stripping, local lexical AI scoring
with disclosure, medium/high-risk human confirmation via a single-use token
bound to code + IP hash, fail-closed per-IP link limits, revocation/hard delete.
**Residual:** lexical screening is evadable and is not a safety guarantee; other
query strings may still contain sensitive values and are stored.

### AI scanner manipulation or over-trust
**Mitigations:** deterministic in-process model; no downloaded weights, pickle,
or external URL fetch; reasons shown to the user; advisory label only; no
automated blocking decision; Article 50-style disclosure in API and UI.
**Residual:** adversaries can craft benign-looking hostile URLs; users may ignore
the warning. This is not a certified or legally validated classifier.

### Secret guessing
**Mitigations:** 256-bit secrets, constant-time hash comparison, join
rate-limiting that fails closed when Redis is unavailable.

### Token theft/replay
**Mitigations:** one-time `GETDEL` consumption, 120 s TTL, TLS.

### Log/data exfiltration
**Mitigations:** no payload logging; only metadata + request ids; encrypted
payloads never persisted; backups contain room metadata and short-link metadata
only; management tokens are hashed, not logged.

## Out of scope / accepted risks

- Global traffic analysis and provider-side correlation.
- Endpoint compromise (malware, keyloggers, malicious extensions).
- Denial of service beyond rate limits (no WAF in reference stack).
- Forward secrecy in group mode (documented trade-off).
- Stolen invite URL = granted access until room destruction/expiry.
- Opt-in external game iframes reveal the user's IP to that host.
- AI link screening cannot detect all phishing/malware; human verification is
  required and the scanner is not certified under any AI safety regime.
- `python -m scripts.purge_links` exists but must be scheduled by the operator;
  backups retain deleted rows until their own rotation completes.

## Verification

- Unit tests: crypto framing, SAS/transcript, token single-use, origin
  rejection, rate limits, TURN fallback.
- Browser E2E: two-tab encrypted chat, MKC/SAS, Quick Match requeue/report,
  Flash local/URL loading, secure-link create/confirm/revoke, CSP monitoring.
- Operational: TLS grade, CSP headers, no third-party requests, log review.

Report vulnerabilities per `SECURITY.md`.
