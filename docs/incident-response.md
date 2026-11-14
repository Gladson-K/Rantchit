# Incident response runbook

Applies to suspected key compromise, relay compromise, abuse spikes, data
exposure, and dependency/supply-chain incidents. Rantchit stores no message
content, so most incidents are metadata/availability incidents.

## 1. Detect and declare

Triggers: unusual 5xx/401/403 rates, Redis/Postgres errors, CSP reports, TURN
quota exhaustion, abuse reports spiking, leaked secrets, suspicious image diffs.

1. Name an incident lead; open a private channel (not the affected host).
2. Record start time (UTC), symptoms, affected versions/regions.
3. Classify severity:
   - **SEV1:** key/secret exposure, active relay compromise, plaintext leak.
   - **SEV2:** auth bypass, token replay, widespread outage, report data leak.
   - **SEV3:** degraded voice/TURN, partial rate-limit failures, single room issue.

## 2. Contain

- **Secret/token leak:** rotate `SECRET_KEY`, Postgres/Redis passwords, TURN
  key/token, GHCR credentials; redeploy; invalidate sessions/tokens by
  restarting Redis (join tokens/slots vanish; clients rejoin).
- **Relay compromise:** snapshot logs, isolate the host/security group, rebuild
  from known-good images, restore metadata-only backup, rotate all secrets.
- **Abuse flood:** tighten rate limits (`RATE_LIMIT_*`), block offending hashed
  IPs at the edge, temporarily disable Quick Match (`/ws/match`) at the proxy.
- **TURN quota abuse:** rotate TURN credentials, lower
  `TURN_CREDENTIAL_TTL_SECONDS`, set provider spend alerts.
- **Malicious game/dependency:** remove the catalog entry or dependency, bump
  `sw.js` `VERSION`, purge CDN/browser caches, ship a patched build.

## 3. Eradicate and recover

1. Patch and test (`pytest`, Docker build, CDP smoke: create/join/chat, Quick
   Match, Flash, TURN if enabled).
2. Deploy with `docker compose -f infra/docker-compose.prod.yml up -d`.
3. Verify `/ready`, TLS, CSP headers, SW version, and a two-tab E2E.
4. Restore metadata only if lost; never attempt to reconstruct messages.

## 4. Communicate

- Users: what happened, affected data (usually metadata only), actions taken,
  what they should do (destroy rooms/rotate invites).
- Regulators/partners: per legal obligations and contractual timelines.
- Avoid speculation; publish updates at a fixed cadence.

## 5. Post-incident

- Timeline, root cause, detection gaps, blast radius, data categories.
- Action items with owners/dates; add regression tests.
- Update this runbook, the threat model, and ADRs if decisions changed.

## 6. Evidence handling

Preserve logs (request ids, auth failures, rate-limit events) and config
snapshots. Do **not** collect message payloads (none exist) or room secrets.
Hash IPs before sharing externally.

## Useful commands

```bash
docker compose -f infra/docker-compose.prod.yml ps
docker compose -f infra/docker-compose.prod.yml logs --since 1h backend
curl -fsS https://$DOMAIN/api/v1/ready
docker compose -f infra/docker-compose.prod.yml restart backend
infra/scripts/backup.sh
```

Purge old reports (recommended 90 days):

```sql
DELETE FROM reports WHERE created_at < now() - interval '90 days';
```
