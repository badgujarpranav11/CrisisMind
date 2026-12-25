/* CrisisMind Service Worker - Versioned Static Cache & Strict Network-Only API Policy */

const CACHE_NAME = 'crisismind-static-v2';
const APP_SHELL = [
  '/',
  '/offline.html',
  '/manifest.webmanifest',
  '/pwa-192x192.png',
  '/pwa-512x512.png',
  '/pwa-icon.svg',
  '/favicon.svg',
];

// Sensitive endpoints and mutable data paths that MUST NEVER BE CACHED
const SENSITIVE_PATH_PATTERNS = [
  '/auth/',
  '/volunteers',
  '/incidents',
  '/clusters',
  '/analyze-report',
  '/analyze-image',
  '/ws',
  '/simulation',
  '/resources',
  '/health',
  '/coordination/',
  '/analyze-sos',
  '/sync/',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(APP_SHELL).catch((err) => {
        // Cache whatever succeeded
        console.warn('[SW] Some app shell assets failed to precache:', err);
      });
    })
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.map((key) => {
          if (key !== CACHE_NAME) {
            console.log('[SW] Purging outdated cache:', key);
            return caches.delete(key);
          }
          return Promise.resolve();
        })
      );
    }).then(() => self.clients.claim())
  );
});

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') {
    self.skipWaiting();
  }
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);

  // 1. Non-GET requests (POST, PUT, DELETE, etc.) are strictly NETWORK ONLY
  if (request.method !== 'GET') {
    return;
  }

  // 2. Sensitive endpoints & authenticated routes are strictly NETWORK ONLY
  const isSensitive = SENSITIVE_PATH_PATTERNS.some((pattern) => url.pathname.includes(pattern));
  const isBackend = url.port === '8000' || url.pathname.startsWith('/api/');

  if (isSensitive || isBackend) {
    // Let network fetch execute directly without caching
    return;
  }

  // Bypass Vite development server requests and source assets
  if (
    url.pathname.startsWith('/@') ||
    url.pathname.startsWith('/src/') ||
    url.pathname.includes('node_modules')
  ) {
    return;
  }

  // 3. HTML Navigation requests: Network-First with offline.html fallback
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then((networkResponse) => {
          if (networkResponse && networkResponse.status === 200) {
            const responseClone = networkResponse.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, responseClone));
          }
          return networkResponse;
        })
        .catch(async () => {
          const cachedResponse = await caches.match(request);
          if (cachedResponse) {
            return cachedResponse;
          }
          const offlineFallback = await caches.match('/offline.html');
          return offlineFallback || new Response('Offline - No connection available', {
            status: 503,
            headers: { 'Content-Type': 'text/plain' },
          });
        })
    );
    return;
  }

  // 4. Versioned static assets (.js, .css, images, fonts): Stale-While-Revalidate
  const isStaticAsset =
    url.pathname.includes('/assets/') ||
    url.pathname.endsWith('.js') ||
    url.pathname.endsWith('.css') ||
    url.pathname.endsWith('.svg') ||
    url.pathname.endsWith('.png') ||
    url.pathname.endsWith('.ico');

  if (isStaticAsset) {
    event.respondWith(
      caches.open(CACHE_NAME).then(async (cache) => {
        const cachedResponse = await cache.match(request);
        const fetchPromise = fetch(request)
          .then((networkResponse) => {
            if (networkResponse && networkResponse.status === 200) {
              cache.put(request, networkResponse.clone());
            }
            return networkResponse;
          })
          .catch(() => null);

        return cachedResponse || (await fetchPromise);
      })
    );
    return;
  }

  // Default: Network fetch
});

