import { API_BASE } from './api';

interface IceConfigResponse {
  enabled: boolean;
  ttl: number;
  provider: string;
  iceServers: unknown;
}

function sanitizeServers(raw: unknown): RTCIceServer[] {
  if (!Array.isArray(raw)) return [];
  const servers: RTCIceServer[] = [];
  for (const entry of raw) {
    if (!entry || typeof entry !== 'object') continue;
    const value = entry as Record<string, unknown>;
    const urls = value.urls;
    const validUrls =
      typeof urls === 'string'
        ? urls
        : Array.isArray(urls) && urls.length > 0 && urls.every((u) => typeof u === 'string')
          ? (urls as string[])
          : null;
    if (!validUrls) continue;
    const server: RTCIceServer = { urls: validUrls };
    if (typeof value.username === 'string') server.username = value.username;
    if (typeof value.credential === 'string') server.credential = value.credential;
    servers.push(server);
  }
  return servers;
}

/**
 * Fetch short-lived TURN credentials before the first voice call. Failure is
 * non-fatal: `loadIceServers()` falls back to public STUN.
 */
export async function bootstrapIceServers(): Promise<void> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 5000);
  try {
    const res = await fetch(`${API_BASE}/api/v1/turn`, {
      credentials: 'omit',
      cache: 'no-store',
      signal: controller.signal,
    });
    if (!res.ok) return;
    const data = (await res.json()) as IceConfigResponse;
    const servers = sanitizeServers(data.iceServers);
    if (servers.length > 0) {
      (window as unknown as { __RANTCHIT_ICE__?: RTCIceServer[] }).__RANTCHIT_ICE__ = servers;
    }
  } catch {
    /* offline / backend down: keep built-in STUN */
  } finally {
    window.clearTimeout(timer);
  }
}
