# AI use — Rantchit

AI-assisted development is permitted under the workspace policy (`../_governance/POLICY.md`). Every change must record the tools used, the human verification performed, and the data used. A human is the author of record and reviews all AI output before merge and release.

Risk tier and release gate: `../_governance/RISK-REGISTER.md`. Legal screening: `../_governance/AI-REGULATIONS.md`. This is engineering screening, not legal advice.

## Disclosure

Complete before shipping a chatbot, generative feature, or synthetic content: users must be told they are interacting with AI and generated output must be labelled. EU AI Act Article 50 duties apply since 2 August 2026.

### Shipped AI features

| Feature | Model | Disclosure | Human oversight | Data |
| --- | --- | --- | --- | --- |
| Secure-link URL risk | `rantchit-lexical-url-risk` 1.0.0, deterministic local lexical scorer | API and UI state "AI-generated assessment ... may be wrong"; reasons shown | Advisory only; medium/high requires a single-use server-issued token after explicit "I verified this URL" action; revocation/hard delete available | Normalized URL target only; no fragments, credential-bearing query keys, chat content, remote fetch, or external provider |

### Model card — `rantchit-lexical-url-risk` 1.0.0

- Intended use: advisory screening of Rantchit short-link destinations; not a malware, phishing, or legal-safety authority.
- Inputs: normalized HTTPS URL scheme, host, path, query text, and derived lexical features (entropy, hyphens, digits, punycode, brand words, urgency words, shortener hosts, high-abuse TLDs).
- Method: hand-weighted transparent scoring with a sigmoid score 0–100; not trained on a dataset and no model weights are downloaded.
- Thresholds: `low < 30`, `medium 30–69`, `high >= 70`; medium/high pauses for human confirmation.
- Expected limitations: false positives/negatives, evasion by benign-looking hostile URLs, no page-content or DNS analysis, no detection after redirect.
- Validation: deterministic unit tests only; no accuracy claim, benchmark, certification, or regulated decision use.
- Disabled state: returns `not_scanned` with a disclosure stating no assessment was generated.
- Change control: bump `MODEL_VERSION` and re-run link/AI review for any feature, weight, or threshold change.

## Human oversight

A named human reviews AI output before merge. Tier A deployments additionally require an AI impact assessment, model card, threat model or safety case, and written release sign-off.

## Data

Follow `../_governance/DATA-MAP.md`. Never send secrets, personal data, health recordings, or restricted datasets to models, hosted APIs, web tools, issues, or shared sessions.

## Change record — secure links (2026-11-24)

- Tool: `opencode/big-pickle`. Scope: local source code and synthetic URLs only.
- No `.env`, TURN credentials, secrets, room content, personal data, or restricted datasets were sent to a model or web tool.
- Human verification: 109 backend tests passed (1 skipped); Docker frontend/backend builds; dev/prod compose validation; CDP smoke for create, AI panel, interstitial, confirm, revoke; no console errors or CSP violations.
- Human review required before merge/release: AI compliance, security, privacy, and a named release owner. This is engineering screening, not legal advice or a claim of compliance.
