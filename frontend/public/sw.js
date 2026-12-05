// Service Worker (WO-008 skeleton, WO-223 app-shell cache, WO-227 push).
// Caches ONLY same-origin static files (the app shell and /assets/*) so the PWA opens without network; the login is online-only
// and /api/* is never cached or intercepted (ADR-0085: no token, no business data in the cache).
// Push and notificationclick handlers live in /sw-push.js (WO-227).
importScripts('/sw-push.js')

const CACHE = 'app-shell-v1'

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.add('/index.html').catch(() => undefined)).then(() => self.skipWaiting()))
})
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  )
})
self.addEventListener('fetch', (event) => {
  const req = event.request
  if (req.method !== 'GET') return
  const url = new URL(req.url)
  if (url.origin !== self.location.origin || url.pathname.startsWith('/api/')) return
  if (req.mode === 'navigate') {
    // Pages: network first, the cached shell when offline (the router takes over in the page).
    event.respondWith(fetch(req).catch(() => caches.match('/index.html')))
    return
  }
  if (url.pathname.startsWith('/assets/') || /\.(svg|webmanifest|png|ico)$/.test(url.pathname)) {
    event.respondWith(
      caches.match(req).then(
        (hit) =>
          hit ||
          fetch(req).then((res) => {
            if (res.ok) {
              const copy = res.clone()
              caches.open(CACHE).then((c) => c.put(req, copy))
            }
            return res
          }),
      ),
    )
  }
})
