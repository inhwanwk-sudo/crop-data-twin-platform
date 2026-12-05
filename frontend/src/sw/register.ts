// PWA shell skeleton (WO-008). Registers /sw.js in production builds only.
// The app-shell cache and the offline outbox are NOT built here: they belong to W2 WO-223 (ADR-0018).
export function registerServiceWorker(): void {
  if (!import.meta.env.PROD || import.meta.env.VITE_API_MOCK === '1') return
  if (!('serviceWorker' in navigator)) return
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => {
      // Registration failure must never break the app; the PWA shell is progressive enhancement.
    })
  })
}
