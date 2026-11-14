# Mobile shells

The native iOS/Android shells are generated from the web app with
[Capacitor 7](https://capacitorjs.com/). The old Flutter stubs were abandoned
and removed; the single source of truth is `src/frontend`.

```bash
cd src/frontend
npm install
npx cap add android   # once
npx cap add ios       # once, on macOS
npm run cap:sync
npm run cap:android   # opens Android Studio
npm run cap:ios       # opens Xcode
```

See `docs/mobile.md` for signing, store, and asset-generation steps. The
installable PWA works today on iOS/Android without a native shell.

`capacitor.config.ts` points at `dist`, uses `https://localhost` on Android and
`capacitor://localhost` on iOS; both are already in the backend
`ALLOWED_ORIGINS` defaults.
