const CACHE_NAME = 'truyencuatoi-cache-v1';
const STATIC_ASSETS = [
  '/',
  '/assets/css/reader.css',
  '/assets/js/storage.js',
  '/assets/js/reader-settings.js',
  '/assets/js/app.js',
  '/assets/manifest.json',
  '/assets/icon-192.png',
  '/assets/icon-512.png',
  '/assets/favicon.png'
];

self.addEventListener('install', (e) => {
  self.skipWaiting();
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.map((k) => caches.delete(k))
      );
    })
  );
  self.clients.claim();
});

self.addEventListener('fetch', (e) => {
  // Pass API requests directly to network
  if (e.request.method !== 'GET' || e.request.url.includes('/api/')) {
    return;
  }

  // Network First strategy: always try network first so user gets fresh code immediately
  e.respondWith(
    fetch(e.request)
      .then((networkResp) => {
        if (networkResp && networkResp.status === 200) {
          const respClone = networkResp.clone();
          caches.open(CACHE_NAME).then((cache) => {
            cache.put(e.request, respClone);
          });
        }
        return networkResp;
      })
      .catch(() => caches.match(e.request))
  );
});
