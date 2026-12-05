import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { isTokens, type ApiClient, type Session } from '@/api/client'

/**
 * Auth store. Tokens are kept in memory only (never localStorage/sessionStorage/IndexedDB):
 * a page reload ends the session. Refresh tokens travel in the response/request body (ADR-0161).
 */
export const useAuthStore = defineStore('auth', () => {
  let accessToken: string | null = null
  let refreshToken: string | null = null
  const authenticated = ref(false)
  /** Login response `must_change_password` (ADR-0165): a temporary-password session may only open the change screen. */
  const mustChangePassword = ref(false)
  /** Bumped when tokens are replaced while a session is already open (silent refresh); not on login. */
  const refreshCount = ref(0)
  let client: ApiClient | null = null

  const session: Session = {
    getAccessToken: () => accessToken,
    getRefreshToken: () => refreshToken,
    setTokens(t) {
      if (authenticated.value) refreshCount.value += 1
      accessToken = t.access_token
      refreshToken = t.refresh_token
      authenticated.value = true
    },
    clear() {
      accessToken = null
      refreshToken = null
      authenticated.value = false
      mustChangePassword.value = false
    },
  }

  function bindClient(c: ApiClient) {
    client = c
  }
  function requireClient(): ApiClient {
    if (!client) throw new Error('API client is not bound to the auth store')
    return client
  }
  /** The app-wide API client bound in main.ts (shares this store's session). Features use this one client. */
  function api(): ApiClient {
    return requireClient()
  }
  /** Re-reads the in-memory session (used after tokens were set directly on `session`). */
  function syncFromSession() {
    authenticated.value = accessToken !== null
  }
  function clear() {
    session.clear()
  }

  async function login(userId: string, password: string): Promise<void> {
    const res = await requireClient().post<unknown>('/auth/login', { user_id: userId, password }, { auth: false })
    if (!isTokens(res)) throw new Error('Unexpected login response')
    session.setTokens(res)
    mustChangePassword.value = (res as { must_change_password?: unknown }).must_change_password === true
  }

  async function logout(): Promise<void> {
    const rt = refreshToken
    try {
      if (rt) await requireClient().post('/auth/logout', { refresh_token: rt }, { auth: false })
    } catch {
      // The local session must end even if the server call fails.
    } finally {
      session.clear()
    }
  }

  return { session, isAuthenticated: computed(() => authenticated.value), mustChangePassword, refreshCount, bindClient, api, syncFromSession, clear, login, logout }
})
