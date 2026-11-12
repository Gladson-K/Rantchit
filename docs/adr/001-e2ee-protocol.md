# ADR-001: XBF-MKC v1 end-to-end encryption

- Status: Accepted
- Date: 2026-11

## Context

The relay must never see plaintext or private keys, yet two (or up to eight)
browsers need a shared channel key, a usable MITM check, and replay resistance.
A server-mediated key exchange alone would let a compromised relay substitute
keys.

## Decision

Use **XBF-MKC v1** (Cross-Bound Fingerprint + Mutual Key Confirmation),
composed from standard primitives (`src/frontend/src/lib/crypto.ts`):

1. **Pairwise rooms (2):** each peer generates an ephemeral **P-256 ECDH**
   keypair in memory. Public keys are relayed as opaque frames.
2. **Transcript** `T = SHA-256(PROTO_ID | roomSecretHash | min(pubA,pubB) |
   max(pubA,pubB))` — order-independent, so both sides compute the same
   fingerprint.
3. **Key derivation:** dual **HKDF-SHA256** from the ECDH bits, salted with
   `SHA-256(roomSecretHash)`, domain-separated by `T` into an AES-256-GCM key
   and an HMAC-SHA256 key.
4. **Mutual key confirmation:** both sides send an HMAC tag over the relay. A
   relay-level MITM cannot make both tags verify, so the UI fails hard instead
   of silently downgrading.
5. **AEAD binding:** every message uses `AAD = PROTO_ID | T`, so ciphertext
   cannot be replayed into another session.
6. **SAS** (short authentication string: digits + words + emojis) is derived
   from the transcript for out-of-band human comparison.

**Group rooms (3–8):** one group key is derived by HKDF over the room secret,
with `T = SHA-256(PROTO_ID | group | roomSecretHash | sorted member pubkeys)`.
There is no per-message forward secrecy in group mode; group rooms are
ephemeral arcade lounges and are documented as such.

## Consequences

- A room secret leak + transcript access is required to derive keys; the relay
  holds neither the secret nor private keys.
- SAS/MKC provide MITM detection, not prevention — users must compare codes for
  the strongest guarantee.
- Group mode trades forward secrecy for simplicity and is capped at 8 peers.
- The server can still observe metadata (room id, participant count, frame
  timing/size) and can deny service.
