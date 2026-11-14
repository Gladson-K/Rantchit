# ADR-005: Strict Content Security Policy and self-hosted assets

- Status: Accepted
- Date: 2026-11

## Context

The room key lives in the URL fragment and the session key lives in JS memory;
XSS or a compromised third-party script would break the threat model. The app
also needs a WebAssembly Flash emulator, sandboxed game embeds, voice, and an
offline PWA.

## Decision

Serve a strict CSP from nginx (and keep the backend/`Caddyfile` defaults in
sync):

```
default-src 'self';
script-src 'self' 'wasm-unsafe-eval';
style-src 'self' 'unsafe-inline';
font-src 'self';
img-src 'self' data: blob:;
connect-src 'self' blob: ws: wss:;
media-src 'self' blob: mediastream:;
worker-src 'self' blob:;
frame-src 'self' https:;
frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'
```

Supporting choices:

- **No remote scripts or fonts.** Google Fonts were removed; all six WOFF2
  files are self-hosted. Ruffle is vendored under `/ruffle/`.
- **No inline scripts.** The pre-paint theme boot is `public/theme-boot.js`.
- **`wasm-unsafe-eval` + `worker-src blob:`** are required by Ruffle.
- **`blob:` in `connect-src`** lets users open a local `.swf`; the file never
  leaves the tab.
- **External games** run in a sandboxed iframe **without**
  `allow-same-origin` (opaque origin); `frame-src` allows https only, and app
  code additionally allow-lists hosts.
- The SPA shell is `no-cache`; hashed assets are immutable.

## Consequences

- A malicious dependency cannot pull a CDN script past CSP.
- Opt-in internet game embeds can still see the user's IP from the iframe
  request; the UI warns and requires an explicit action.
- Any new remote asset requires a deliberate CSP change, which is the point.
