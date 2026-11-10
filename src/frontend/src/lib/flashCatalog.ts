import { EXTERNAL_GAME_HOSTS, FLASH_CATALOG_URL } from './constants';

/** One curated `.swf` that ships with (or is linked from) the app. */
export interface FlashCatalogGame {
  id: string;
  title: string;
  author: string;
  creditUrl: string;
  license: string;
  url: string;
  players?: string;
  description?: string;
  sha256?: string;
}

export interface FlashCatalog {
  version: number;
  games: FlashCatalogGame[];
}

const ID_RE = /^[a-z0-9][a-z0-9-]{0,39}$/;
const EMPTY: FlashCatalog = { version: 0, games: [] };

/** Same origin path or an explicitly allow-listed https host. */
export function isAllowedFlashUrl(raw: string): boolean {
  const trimmed = raw.trim();
  if (!trimmed || trimmed.startsWith('//')) return false;
  if (trimmed.startsWith('/')) return !trimmed.startsWith('//');

  let url: URL;
  try {
    url = new URL(trimmed);
  } catch {
    return false;
  }
  return url.protocol === 'https:' && EXTERNAL_GAME_HOSTS.includes(url.hostname);
}

function asString(value: unknown): string {
  return typeof value === 'string' ? value.trim() : '';
}

function sanitizeGame(raw: unknown): FlashCatalogGame | null {
  if (!raw || typeof raw !== 'object') return null;
  const g = raw as Record<string, unknown>;
  const id = asString(g.id).toLowerCase();
  const title = asString(g.title);
  const url = asString(g.url);
  if (!ID_RE.test(id) || !title || !isAllowedFlashUrl(url)) return null;

  return {
    id,
    title,
    author: asString(g.author) || 'Unknown',
    creditUrl: /^https:\/\//.test(asString(g.credit_url)) ? asString(g.credit_url) : '',
    license: asString(g.license) || 'Unknown',
    url,
    players: asString(g.players) || undefined,
    description: asString(g.description) || undefined,
    sha256: /^[0-9a-f]{64}$/.test(asString(g.sha256)) ? asString(g.sha256) : undefined,
  };
}

/** Drop malformed or unsafe entries rather than trusting the JSON blindly. */
export function sanitizeCatalog(raw: unknown): FlashCatalog {
  if (!raw || typeof raw !== 'object') return EMPTY;
  const obj = raw as Record<string, unknown>;
  const games = Array.isArray(obj.games)
    ? obj.games.map(sanitizeGame).filter((g): g is FlashCatalogGame => g !== null)
    : [];
  const seen = new Set<string>();
  return {
    version: typeof obj.version === 'number' ? obj.version : 0,
    games: games.filter((g) => (seen.has(g.id) ? false : (seen.add(g.id), true))),
  };
}

let cache: Promise<FlashCatalog> | null = null;

/**
 * Fetch the curated Flash catalog once per page load. A missing or broken
 * catalog must never block the URL / local-file loaders, so failures degrade
 * to an empty list.
 */
export function loadFlashCatalog(): Promise<FlashCatalog> {
  if (cache) return cache;
  cache = fetch(FLASH_CATALOG_URL, { credentials: 'omit', cache: 'no-cache' })
    .then((res) => {
      if (!res.ok) throw new Error(`catalog: HTTP ${res.status}`);
      return res.json() as Promise<unknown>;
    })
    .then(sanitizeCatalog)
    .catch(() => EMPTY);
  return cache;
}

export function resetFlashCatalogCache() {
  cache = null;
}
