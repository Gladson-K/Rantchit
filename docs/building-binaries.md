# Building mobile release binaries

The repo ships the **web app**; native projects are generated. This runbook
covers producing signed Android and iOS artifacts and publishing them.

## Prerequisites

- Node 20+, JDK 21 for Android (Gradle 8.11 / AGP 8.7 via Capacitor 7).
- Android Studio + SDK 34/35 for the Play Store.
- macOS + Xcode 15+ for iOS; Apple Developer Program ($99/yr) for distribution.
- `@capacitor/*` versions are pinned in `src/frontend/package.json`; keep
  `@capacitor/core`, `cli`, `android`, and `ios` on the same minor.

## Android

### 1. Generate the native project

```bash
cd src/frontend
npm ci
npm run build
npx cap add android
npx cap sync android
npx capacitor-assets generate --assetPath resources
```

The application id comes from `capacitor.config.ts` (`app.rantchit.chat`).

### 2. Create a signing keystore (once)

```bash
keytool -genkeypair -v \
  -keystore rantchit-release.keystore \
  -alias rantchit \
  -keyalg RSA -keysize 4096 -validity 10000
```

Back it up offline. Losing it blocks Play Store updates.

### 3. Configure signing

`android/keystore.properties` (never commit):

```properties
storeFile=../../rantchit-release.keystore
storePassword=…
keyAlias=rantchit
keyPassword=…
```

In `android/app/build.gradle`, load it and add a `release` signing config
(Android Studio's *Generate Signed Bundle* wizard writes the equivalent):

```gradle
def keystoreProperties = new Properties()
def keystoreFile = rootProject.file("keystore.properties")
if (keystoreFile.exists()) {
  keystoreProperties.load(new FileInputStream(keystoreFile))
}

android {
  signingConfigs {
    release {
      storeFile file(keystoreProperties['storeFile'])
      storePassword keystoreProperties['storePassword']
      keyAlias keystoreProperties['keyAlias']
      keyPassword keystoreProperties['keyPassword']
    }
  }
  buildTypes {
    release {
      signingConfig signingConfigs.release
      minifyEnabled false
    }
  }
}
```

### 4. Build

```bash
cd android
./gradlew clean bundleRelease     # AAB for Play
./gradlew assembleRelease         # APK for sideloading / testing
```

Outputs:

- `app/build/outputs/bundle/release/app-release.aab`
- `app/build/outputs/apk/release/app-release.apk`

Upload the AAB to the Play Console (internal → closed → production). The debug
APK from CI is unsigned and only for testing.

### 5. CI variant

`.github/workflows/android-debug.yml` builds `app-debug.apk` without secrets.
For signed builds add `ANDROID_KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`,
`KEY_ALIAS`, `KEY_PASSWORD` secrets, decode the keystore, write
`keystore.properties`, then run `bundleRelease`.

## iOS (macOS only)

```bash
cd src/frontend
npm ci && npm run build
npx cap add ios
npx cap sync ios
npx capacitor-assets generate --assetPath resources
npm run cap:ios
```

1. In Xcode select the `App` target → *Signing & Capabilities*: choose your
   team, confirm bundle id `app.rantchit.chat`, enable *Automatically manage
   signing*.
2. Remove ATS exceptions — all traffic is HTTPS/WSS. Keep the microphone usage
   description (`NSMicrophoneUsageDescription`) so voice rooms prompt
   correctly.
3. *Product → Archive* → *Distribute App* → App Store Connect.
4. TestFlight first, then submit for review.

Store notes:

- Category: Social Networking (secondary: Games).
- Privacy: no accounts, no message storage, no analytics SDKs. Local network
  relay only holds room metadata; disclose microphone use for voice rooms.
- If review asks for a demo account, provide a room invite URL instead (rooms
  are ephemeral; create one on the review day).

## PWA-only release option

If the native shells are not ready, iOS users can install the PWA now. Ship a
tagged web release, then verify on a physical device:

```bash
# Installable, offline shell, standalone window, Quick Match shortcut
Safari → Share → Add to Home Screen
```

## Checksums and GitHub Releases

```bash
sha256sum android/app/build/outputs/apk/release/app-release.apk \
          android/app/build/outputs/bundle/release/app-release.aab
```

Attach artifacts + SHA-256 sums to the GitHub release for `vX.Y.Z`. The web
images are published by `release-images.yml`; the source tag is the canonical
version.

## Security notes

- Never embed the backend `SECRET_KEY` or TURN token in the app bundle — it is
  public. Only the public API origin and optional TURN credential endpoint are
  configuration.
- Pin `@capacitor/*` versions; run `npm ci` for reproducible builds.
- Keep `allowNavigation` empty and mixed content disabled in
  `capacitor.config.ts`.
