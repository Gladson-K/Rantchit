/* Rantchit service worker: offline app shell + runtime asset cache.
 * API and WebSocket traffic is never cached. Bump VERSION on release. */
const VERSION = '1.0.1-links';
const CACHE = `rantchit-${VERSION}`;
const PRECACHE = [
  '/',
  '/index.html',
  '/offline.html',
  '/manifest.json',
  '/theme-boot.js',
  '/confirm-link.js',
  '/icons/favicon.svg',
  '/icons/icon-192.png',
  '/icons/icon-512.png',
  '/icons/icon-maskable-512.png',
  '/icons/apple-touch-icon.png',
  '/fonts/press-start-2p.woff2',
  '/fonts/vt323.woff2',
  '/fonts/jetbrains-mono-400.woff2',
  '/fonts/jetbrains-mono-500.woff2',
  '/fonts/jetbrains-mono-600.woff2',
  '/fonts/jetbrains-mono-700.woff2',
];

const ASSET_RE = /\.(?:js|css|mjs|png|jpe?g|gif|svg|ico|webp|avif|woff2?|ttf|otf|wasm|swf)$/i;

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(CACHE)
      .then((cache) => cache.addAll(PRECACHE.map((url) => new Request(url, { cache: 'reload' }))))
      .catch(() => undefined)
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') self.skipWaiting();
});

function isCacheableResponse(response) {
  if (!response || response.status !== 200 || response.type !== 'basic') return false;
  const cacheControl = response.headers.get('Cache-Control') || '';
  return !cacheControl.includes('no-store');
}

async function cachePut(request, response) {
  if (!isCacheableResponse(response)) return;
  const cache = await caches.open(CACHE);
  await cache.put(request, response.clone()).catch(() => undefined);
}

async function networkFirst(request, fallbackUrl) {
  try {
    const response = await fetch(request);
    if (isCacheableResponse(response)) await cachePut(request, response);
    return response;
  } catch {
    const cached = await caches.match(request);
    if (cached) return cached;
    if (fallbackUrl) {
      const fallback = await caches.match(fallbackUrl);
      if (fallback) return fallback;
    }
    throw new Error('offline');
  }
}

async function cacheFirst(request) {
  const cached = await caches.match(request);
  if (cached) {
    fetch(request)
      .then((response) => cachePut(request, response))
      .catch(() => undefined);
    return cached;
  }
  const response = await fetch(request);
  await cachePut(request, response);
  return response;
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/ws/') || url.pathname.startsWith('/s/')) return;

  if (request.mode === 'navigate') {
    event.respondWith(
      networkFirst(request, '/index.html').catch(() => caches.match('/offline.html'))
    );
    return;
  }

  if (url.pathname === '/games/catalog.json') {
    event.respondWith(networkFirst(request));
    return;
  }

  if (ASSET_RE.test(url.pathname)) {
    event.respondWith(cacheFirst(request).catch(() => caches.match(request)));
    return;
  }

  event.respondWith(networkFirst(request).catch(() => caches.match(request)));
});
