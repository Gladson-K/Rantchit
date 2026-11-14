# Security policy

Rantchit is an end-to-end encrypted relay. We welcome reports about the
protocol, the relay, the web/PWA client, and the mobile shells.

## Reporting a vulnerability

**Do not open a public issue.** Email `security@rantchit.app` with:

- affected component/version and a description of the impact,
- reproduction steps or a proof of concept,
- whether the issue is already public or under embargo.

You can encrypt with the key published at `/security.txt` once operators add
one. If email is not possible, contact the maintainer listed in the repository
profile.

## Scope

In scope: authentication/origin checks, token handling, rate limiting, CSP,
crypto transcript/SAS/key confirmation, data retention, dependency issues,
mobile WebView hardening, deployment defaults.

Out of scope: social engineering, physical access, denial of service from
volumetric attacks, issues requiring a fully compromised device/browser, and
third-party services (report those to the provider).

## Response targets

| Stage | Target |
| --- | --- |
| Acknowledge | 3 business days |
| Triage/severity | 7 business days |
| Fix or mitigation plan | 30 days (critical: ASAP) |
| Coordinated disclosure | 90 days or by agreement |

We will credit reporters unless you ask to remain anonymous.

## Safe harbour

Good-faith research that respects privacy, avoids data destruction, and does not
access other users’ rooms/content is welcome. Do not test against rooms or
accounts you do not own, and do not run volumetric or automated abuse against
production. Report findings privately first.

## Hardening baseline

See `docs/adr/005-strict-csp.md`, `docs/threat-model.md`, and
`docs/deployment.md`. Operators must: use strong secrets, keep TLS/HSTS on,
restrict `ALLOWED_ORIGINS`, rotate TURN credentials, patch images, and back up
metadata only.
