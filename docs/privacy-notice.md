# Privacy notice

Rantchit is designed so the operator cannot read conversations. This notice
describes what is processed and why. It is a template: operators must adapt the
contact details, jurisdiction, and retention section before launch.

## What we cannot see

- Message, voice, video, and game content (end-to-end encrypted).
- Room secrets, private keys, session keys.
- Your IP address in cleartext (stored only as a keyed hash where needed).
- Names beyond the optional ephemeral alias you type for a room.
- URL fragments: the app strips `#...` before creating a short link.
- Credential-bearing query keys (`token`, `password`, `secret`, etc.) are rejected.
- Cleartext link management tokens after creation (only a hash is stored).

## What is processed

| Data | Purpose | Storage | Retention |
| --- | --- | --- | --- |
| Room id, status, expiry, participant cap | Lifecycle and routing | Postgres | Until TTL (default 60 min, max 24 h) + destroyed/expired marker |
| SHA-256 of room secret | Join verification | Postgres | Same as room |
| Hashed creator/joiner IP | Abuse limits, reports | Postgres/Redis | Room lifetime; rate-limit windows are seconds/minutes |
| Categorical report (room id, reason, peer id, time, hashed IP) | Safety follow-up | Postgres | Operator-defined; purge older than 90 days |
| TURN username/credential | NAT traversal | Redis cache + browser | ≤ 1 h |
| Short-link code, normalized target, expiry, AI label/score/reasons | Share a link with advisory screening | Postgres | Deleted by daily purge after 90 d, or owner hard delete |
| Hash of link management token | Owner-only revocation | Postgres | Deleted with the link |
| Short-link click (hashed IP, outcome, AI label, time) | Abuse/click counting | Postgres | Deleted by daily purge after 30 d, or with its link |
| Short-lived confirmation token hash in Redis | Prove human review of a medium/high-risk link | Redis | 120 s, consumed once |
| Theme, age acknowledgement, created links + management tokens | UX / link management | localStorage | Until you clear site data |
| Quick Match session values | Resume matched room | sessionStorage | Cleared on leave/requeue/tab close |
| Request logs (method, path, status, request id, timing) | Operations/security | Host logs | Operator-defined (recommend ≤ 30 days) |

No accounts, email addresses, phone numbers, or contact lists are collected.

## Cookies and third parties

- **No tracking cookies or analytics.** The app stores preferences in
  `localStorage`/`sessionStorage` only.
- **No third-party scripts or fonts.** Fonts and Ruffle are self-hosted.
- **Short-link destination:** opening a short link sends your browser (and its
  IP) to the destination host, which may see the URL path/query under its own
  policy. The interstitial warns before medium/high-risk destinations.
- **Local AI link screening:** the URL-risk model runs on the server with no
  external model/API call. It sees only the normalized link target, never chat
  content, and its output is advisory with an on-screen disclosure.
- **Cloudflare Realtime TURN (optional):** when voice/video needs a relay, the
  browser contacts Cloudflare with a short-lived credential. Cloudflare sees
  IP/port metadata, not media content.
- **External game embeds (opt-in):** choosing an internet game loads it from an
  allow-listed host (e.g., archive.org), which will see your IP. The UI requires
  an explicit action and warns before loading.
- **Hosting provider (e.g., Oracle Cloud):** processes network metadata as any
  hosting provider does. Prefer a region consistent with your users.

## Your choices

- Use “Destroy Room” to invalidate a room immediately.
- Don’t share an invite link with people you don’t trust; the link is the key.
- Clear site data to remove local preferences and Quick Match session values.
- Use the REPORT control in Quick Match to flag abuse (metadata only).
- Do not put secrets in URL fragments or query strings before shortening; only
  fragments are stripped automatically. Revoke or hard-delete a link from
  “Secure Links”; hard delete removes the link and its click rows.
- Contact the operator to request deletion of room/report metadata (subject to
  legal obligations).

## Contact

Privacy requests: `privacy@rantchit.app` (replace with a monitored address).
Security reports: see `SECURITY.md`.
