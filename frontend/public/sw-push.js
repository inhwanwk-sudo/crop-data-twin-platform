// Web push handlers of the Service Worker (WO-227, FR-PLAN-06, ADR-0052/0086). A separate file so it does not collide with
// sw.js (WO-223): sw.js pulls it in with `importScripts('/sw-push.js')` (change request in RESULT-WO-227; until that line exists the
// browser shows no custom notification, the subscription itself still works).
// Payload (server dispatch): {notification_id, title, body, url}. The body is a business summary only: no amount, cost or price
// (ADR-0086 #5). Nothing is logged here (the push data belongs to the user).
self.addEventListener('push', (event) => {
  let data = {}
  try {
    data = event.data ? event.data.json() : {}
  } catch (e) {
    data = {}
  }
  const title = typeof data.title === 'string' && data.title ? data.title : '영농경영플랫폼'
  const body = typeof data.body === 'string' ? data.body : ''
  // Only a same-origin path may be opened from a notification.
  const url = typeof data.url === 'string' && data.url.startsWith('/') && !data.url.startsWith('//') ? data.url : '/notifications'
  event.waitUntil(self.registration.showNotification(title, { body, icon: '/icon.svg', tag: data.notification_id || 'farm-notification', data: { url } }))
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  const url = (event.notification.data && event.notification.data.url) || '/notifications'
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((windows) => {
      for (const w of windows) {
        if ('focus' in w) {
          if ('navigate' in w) w.navigate(url)
          return w.focus()
        }
      }
      return self.clients.openWindow(url)
    }),
  )
})
