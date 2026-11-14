# Third-party licenses

Rantchit's own source is covered by the repository's license. This file records
the third-party components that are vendored or linked at runtime, plus the
policy for the arcade catalog.

## Ruffle (Flash runtime)

- Version: **0.7.1** (self-hosted web build)
- Upstream: https://github.com/ruffle-rs/ruffle/releases/tag/v0.7.1
- Artifact: `ruffle-0.7.1-web-selfhosted.zip`
- Files: `src/frontend/public/ruffle/` (checksums in `VERSION.json`)
- License: **MIT OR Apache-2.0** — see `public/ruffle/LICENSE_MIT` and
  `public/ruffle/LICENSE_APACHE`.

Ruffle is served exclusively from our own origin; the app never loads a
third-party Flash emulator or CDN.

## Fonts

All fonts are self-hosted under `src/frontend/public/fonts/` (no Google Fonts
requests), under the **SIL Open Font License 1.1**:

| Family | Files | License |
| --- | --- | --- |
| Press Start 2P | `press-start-2p.woff2` | `OFL-PressStart2P.txt` |
| VT323 | `vt323.woff2` | `OFL-VT323.txt` |
| JetBrains Mono | `jetbrains-mono-{400,500,600,700}.woff2` | `OFL-JetBrainsMono.txt` |

## Arcade catalog policy

`src/frontend/public/games/catalog.json` is the curated list of playable SWFs.
Every entry must:

1. Be redistributable under a clear license (public domain / CC0 / MIT / Apache
   or similar permissive terms) and carry that license in the `license` field.
2. Credit the author via `author` + `credit_url`.
3. Be reachable from this origin (`/games/...`) or an allow-listed host already
   present in `EXTERNAL_GAME_HOSTS`.

Do **not** add commercial or ripped Flash games. Titles whose assets are
source-available but non-commercial / no-derivatives (for example Retrocade or
EvidentlyCube packs) must not be bundled. Linking an `https://archive.org/embed/...`
page is allowed for the web arcade because the archive hosts and serves it; the
file is never stored by Rantchit.

Currently bundled:

| Game | Author | License | Source |
| --- | --- | --- | --- |
| Ruffle Logo | Ruffle contributors | MIT OR Apache-2.0 | https://ruffle.rs/demo/ |

### Adding a game

1. Place the `.swf` in `src/frontend/public/games/`.
2. Add an entry to `catalog.json` with `id`, `title`, `author`, `credit_url`,
   `license`, `runtime: "flash"`, `players`, `description`, `url`, and `sha256`.
3. Run `npm run build` and load **Arcade → Flash Vault** to smoke test it.

Users can also open their own local `.swf` from the Flash Vault. That file is
decoded from a browser `blob:` URL inside the tab and is never uploaded.
