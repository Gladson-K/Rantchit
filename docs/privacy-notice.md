# Privacy notice

Rantchit is designed so the operator cannot read conversations. This notice
describes what is processed and why. It is a template: operators must adapt the
contact details, jurisdiction, and retention section before launch.

## What we cannot see

- Message, voice, video, and game content (end-to-end encrypted).
- Room secrets, private keys, session keys.
- Your IP address in cleartext (stored only as a keyed hash where needed).
- Names beyond the optional ephemeral alias you type for a room.

## What is processed

| Data | Purpose | Storage | Retention |
| --- | --- | --- | --- |
| Room id, status, expiry, participant cap | Lifecycle and routing | Postgres | Until TTL (default 60 min, max 24 h) + destroyed/expired marker |
| SHA-256 of room secret | Join verification | Postgres | Same as room |
| Hashed creator/joiner IP | Abuse limits, reports | Postgres/Redis | Room lifetime; rate-limit windows are seconds/minutes |
| Categorical report (room id, reason, peer id, time, hashed IP) | Safety follow-up | Postgres | Operator-defined; purge older than 90 days |
| TURN username/credential | NAT traversal | Redis cache + browser | ≤ 1 h |
| Theme, age acknowledgement | UX | localStorage | Until you clear site data |
| Quick Match session values | Resume matched room | sessionStorage | Cleared on leave/requeue/tab close |
| Request logs (method, path, status, request id, timing) | Operations/security | Host logs | Operator-defined (recommend ≤ 30 days) |

No accounts, email addresses, phone numbers, or contact lists are collected.

## Cookies and third parties

- **No tracking cookies or analytics.** The app stores preferences in
  `localStorage`/`sessionStorage` only.
- **No third-party scripts or fonts.** Fonts and Ruffle are self-hosted.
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
- Contact the operator to request deletion of room/report metadata (subject to
  legal obligations).

## Contact

Privacy requests: `privacy@rantchit.app` (replace with a monitored address).
Security reports: see `SECURITY.md`.
