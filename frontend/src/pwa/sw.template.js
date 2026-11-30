// ZainSim service worker. Generated at build time by src/pwa/plugin.ts.
// Caches the app shell (HTML, scripts, styles, fonts, icons) so the interface opens
// even when the local server is stopped. API calls (/api/*) are never cached:
// accounts, attempts and results always come from the server.
const CACHE = 'zainsim-shell-__VERSION__'
const FILES = __FILES__

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES)).then(() => self.skipWaiting()))
})

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith('zainsim-shell-') && k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()))
})

self.addEventListener('fetch', (e) => {
  const req = e.request
  const url = new URL(req.url)
  if (req.method !== 'GET' || url.origin !== self.location.origin || url.pathname.startsWith('/api/')) return
  if (req.mode === 'navigate') {
    // Network first so a new version shows at once; the cached shell when the server is down.
    e.respondWith(fetch(req).catch(() => caches.match('/', { cacheName: CACHE })))
    return
  }
  e.respondWith(caches.match(req, { cacheName: CACHE }).then((hit) => hit || fetch(req)))
})
