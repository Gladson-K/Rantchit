# Security disclosure

The canonical policy lives in [`SECURITY.md`](../SECURITY.md). Summary:

- Report privately to `security@rantchit.app`; do not open a public issue.
- Include component/version, impact, and reproduction steps.
- Acknowledgement target: 3 business days; triage: 7; coordinated disclosure:
  90 days by default.
- In scope: protocol/crypto composition, relay authz, tokens, rate limits, CSP,
  storage/retention, mobile WebView, deployment defaults.
- Out of scope: volumetric DoS, compromised endpoints, third-party providers.

Operators should publish `/.well-known/security.txt` with the monitored contact
and a PGP key (see `docs/deployment.md`).
