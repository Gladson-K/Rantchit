# Mobile: installable PWA + Capacitor shells

Rantchit ships two mobile paths from the same `src/frontend` codebase:

1. **Installable PWA** — works today on iOS 16.4+ (Safari → Share → *Add to
   Home Screen*) and Android (Chrome → *Install app*). It gets the offline app
   shell, standalone display, themed icons, and the **Quick Match** shortcut.
2. **Capacitor 7 native shells** — generated on demand for App Store / Play
   Store builds. No native code is committed; the web app is the source of
   truth.

## PWA assets

| File | Purpose |
| --- | --- |
| `src/frontend/public/manifest.json` | name, icons, standalone display, Quick Match shortcut |
| `src/frontend/public/sw.js` | offline shell + runtime asset cache; never caches `/api/` or `/ws/` |
| `src/frontend/public/offline.html` | fallback when the network is down and the cached shell is unavailable |
| `src/frontend/public/icons/*` | 192/512/maskable icons, Apple touch icon, SVG favicon |
| `src/frontend/public/theme-boot.js` | pre-paint theme (external so CSP stays strict) |

Regenerate icons from the committed pixel grid with:

```bash
cd src/frontend
python3 scripts/generate-icons.py
```

`resources/icon.png` (1024²) and `resources/splash.png` (2732²) feed
`@capacitor/assets`.

**iOS PWA caveats:** WKWebView/Safari support `getUserMedia` from 14.5+, but
`AnalyserNode` returns zeros (the speaking meter is hidden), and `AudioContext`
must be resumed by a real tap. Prefer TURN over TLS/443 for restrictive
networks. Push notifications are not used.

## First-time native setup

Requires Node 20+, Android Studio (Android) and Xcode on macOS (iOS).

```bash
cd src/frontend
npm install
npm run build

npx cap add android
npx cap add ios        # macOS only

# optional: generate native icons/splash from resources/
npx capacitor-assets generate --assetPath resources

npm run cap:sync       # build + copy web assets into both platforms
```

`capacitor.config.ts`:

- `appId: app.rantchit.chat`, `appName: Rantchit`
- `webDir: dist`
- Android origin `https://localhost`, iOS origin `capacitor://localhost`
  (already allow-listed by the backend defaults)
- no mixed content, dark background `#07070f`

## Run / package

```bash
npm run cap:android    # opens Android Studio
npm run cap:ios        # opens Xcode
```

Android:

```bash
cd android
./gradlew assembleDebug                  # debug APK
./gradlew bundleRelease                  # signed AAB (needs keystore)
```

iOS (macOS only): set the team + bundle id in Xcode, then *Product → Archive*
→ distribute via TestFlight / App Store.

The CI workflow `.github/workflows/android-debug.yml` builds an unsigned debug
APK on demand (`workflow_dispatch`) or on a `v*` tag. Signed release builds
belong in your own CI with keystore secrets — see `docs/building-binaries.md`.

## Backend origin allow-list

Native shells send `Origin: https://localhost` (Android) or
`capacitor://localhost` (iOS). Both are in `ALLOWED_ORIGINS` by default. If you
deploy a custom domain, set:

```env
ALLOWED_ORIGINS=https://chat.example.com,capacitor://localhost,https://localhost
```
