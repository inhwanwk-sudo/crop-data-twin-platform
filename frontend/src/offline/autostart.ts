// @trace FR-WORK-03 FR-WORK-04
// Automatic sync triggers (ADR-0085, architecture v1.2 section 8): network back (online event), app back in front (visibilitychange),
// every 60 seconds, and right after a login (entries saved before the session ended go up now). Started once from the work-log
// feature's routes.ts (routes are collected before the Pinia stores exist, so everything here is lazy).
import { watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { currentOwner, outbox, refreshOutbox, syncNow } from './service'

export const SYNC_INTERVAL_MS = 60_000
let started = false

async function trigger(force: boolean): Promise<void> {
  try {
    if (!currentOwner()) return
    await syncNow(force)
  } catch {
    /* a failed pass must never break the app: the entries stay in the outbox and the next trigger tries again */
  }
}

export function startOutboxAutoSync(): void {
  if (started || typeof window === 'undefined') return
  started = true
  window.addEventListener('online', () => {
    outbox.online = true
    void trigger(true)
  })
  window.addEventListener('offline', () => {
    outbox.online = false
  })
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') void trigger(true)
  })
  window.setInterval(() => void trigger(false), SYNC_INTERVAL_MS)

  const arm = (): void => {
    let auth: ReturnType<typeof useAuthStore>
    try {
      auth = useAuthStore()
    } catch {
      window.setTimeout(arm, 300) // Pinia is not installed yet
      return
    }
    watch(
      () => auth.isAuthenticated,
      (signedIn) => {
        if (!signedIn) {
          void refreshOutbox()
          return
        }
        // /auth/me (the owner id) arrives a moment after the login: poll shortly, then send.
        let tries = 0
        const wait = (): void => {
          if (currentOwner()) {
            void refreshOutbox()
            void trigger(true)
          } else if (tries++ < 40) {
            window.setTimeout(wait, 250)
          }
        }
        wait()
      },
      { immediate: true },
    )
  }
  arm()
}
