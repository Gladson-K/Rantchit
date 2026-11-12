# CI/CD

## Workflows

| Workflow | Trigger | What it does |
| --- | --- | --- |
| `.github/workflows/ci.yml` | every push / PR | backend `pytest`, frontend `npm ci && npm run build` (+ PWA/Ruffle asset assertions), Docker image builds (no push) |
| `.github/workflows/release-images.yml` | tag `v*` | multi-arch (`amd64`+`arm64`) backend/frontend images pushed to GHCR (`ghcr.io/<repo>/{backend,frontend}`) |
| `.github/workflows/android-debug.yml` | manual / tag `v*` | generates the Capacitor Android project, builds `app-debug.apk`, uploads an artifact |

The backend suite uses SQLite + `fakeredis`, so CI needs no Postgres/Redis
services. `RANTCHIT_TEST_DB` is pointed at `/tmp`.

## Required setup

- Branch protection: require **Backend tests**, **Frontend build**, and
  **Docker images** on `main`.
- GHCR uses the built-in `GITHUB_TOKEN` (`packages: write` is already granted in
  the release workflow). Make the images public or log in on the server:
  `echo $TOKEN | docker login ghcr.io -u <user> --password-stdin`.
- For signed mobile releases, add keystore/certificate secrets to your private
  pipeline; the repo only builds a debug APK.

## Release checklist

1. `cd src/backend && python -m pytest -q`
2. `cd src/frontend && npm ci && npm run build`
3. Bump versions: `src/frontend/package.json`, `src/frontend/public/sw.js`
   (`VERSION`), `APP_VERSION` default.
4. `git tag v1.0.0 && git push origin v1.0.0`
5. Deploy the tagged image (or `infra/docker-compose.prod.yml` with
   `IMAGE_TAG=v1.0.0`).
6. Smoke test `/ready`, `/api/v1/meta`, a two-tab room, Quick Match, and the
   Flash Vault.

## Local equivalents

```bash
# backend
cd src/backend && /tmp/opencode/venv/bin/python -m pytest -q

# frontend
cd src/frontend && npm ci && npm run build

# docker
docker compose build && docker compose up -d
```
