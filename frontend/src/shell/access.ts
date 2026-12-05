// @trace FR-AUTH-13 FR-AUTH-04 FR-MENU-01 FR-AUTH-03 FR-AUTH-12 FR-AUTH-19
// Who am I, which farms do I belong to, what may I do there: GET /auth/me (ADR-0162). The server computes the
// permission list (role ∩ data scope ∩ status, ADR-0031) per request; this store only holds the answer.
// The UI uses it for convenience (menus, buttons, direct-URL guard). The API stays the final judge: a hidden or shown
// control never grants or denies anything by itself (ADR-0031/0041).
// Fail-closed: not loaded, loading, or failed means can() === false.
import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { parseMe, type Me, type Membership } from './me'

export type AccessStatus = 'idle' | 'loading' | 'ready' | 'error'

export interface FarmChoice {
  farm_business_id: string
  farm_name: string
}

export const useAccessStore = defineStore('access', () => {
  const auth = useAuthStore()
  const me = ref<Me | null>(null)
  const status = ref<AccessStatus>('idle')
  const activeFarmId = ref<string | null>(null)
  let pending: Promise<void> | null = null
  /** Bumped on reset so a response that arrives after logout is dropped. */
  let generation = 0

  const memberships = computed<Membership[]>(() => me.value?.memberships ?? [])
  const farms = computed<FarmChoice[]>(() => {
    const seen = new Map<string, FarmChoice>()
    for (const m of memberships.value) {
      if (!seen.has(m.farm_business_id)) seen.set(m.farm_business_id, { farm_business_id: m.farm_business_id, farm_name: m.farm_name })
    }
    return [...seen.values()]
  })
  const activeMemberships = computed(() => memberships.value.filter((m) => m.farm_business_id === activeFarmId.value))
  const activeFarm = computed(() => farms.value.find((f) => f.farm_business_id === activeFarmId.value) ?? null)
  const activeRoles = computed(() => activeMemberships.value.map((m) => m.role_code))
  /** ADR-0179 decision 2: account type of the active farm from /auth/me; null = unknown (never read as a preparation account). */
  const activeBusinessType = computed<string | null>(() => activeMemberships.value.find((m) => m.business_type !== null)?.business_type ?? null)
  /** A preparation account (FARM_STARTUP_PREP, FR-AUTH-06): money and approval buttons are disabled up front with the reason; the server still answers 403. */
  const isPrepAccount = computed(() => status.value === 'ready' && activeBusinessType.value === 'FARM_STARTUP_PREP')
  const hasMembership = computed(() => memberships.value.length > 0)
  const displayName = computed(() => me.value?.user.display_name ?? '')
  const heldCodes = computed(() => new Set(activeMemberships.value.flatMap((m) => m.permissions)))
  /** ADR-0171: farm-independent codes (platform SYS_ADMIN only). Farm-bound codes are never in this list (ADR-0163). */
  const globalCodes = computed(() => new Set(me.value?.global_permissions ?? []))
  const hasGlobalAccess = computed(() => status.value === 'ready' && globalCodes.value.size > 0)
  /** UI hint of the platform operator (primary_role_code); the API decides by the same attribute on every call. */
  const isPlatformAdmin = computed(() => status.value === 'ready' && me.value?.user.primary_role_code === 'SYS_ADMIN')
  /** Answered, no farm and nothing global to do: the only case where the shell shows the 'no affiliation' notice. */
  const noAffiliation = computed(() => status.value === 'ready' && !hasMembership.value && !hasGlobalAccess.value)

  /**
   * True when the active farm's server-computed list holds the code (any of the user's roles in that farm) or the code is in
   * global_permissions (ADR-0171). A farm-bound code needs an active farm: global_permissions never contains one.
   */
  function can(code: string): boolean {
    return status.value === 'ready' && (heldCodes.value.has(code) || globalCodes.value.has(code))
  }
  /** Held in the active farm only (global codes excluded): for actions that always name a farm. */
  function canInActiveFarm(code: string): boolean {
    return status.value === 'ready' && heldCodes.value.has(code)
  }

  function setActiveFarm(id: string) {
    if (farms.value.some((f) => f.farm_business_id === id)) activeFarmId.value = id
  }

  function load(): Promise<void> {
    if (pending) return pending
    const gen = generation
    if (status.value !== 'ready') status.value = 'loading' // a background reload keeps the current answer meanwhile
    pending = (async () => {
      await Promise.resolve() // never settle synchronously: `pending` must be assigned before the finally block runs
      try {
        const next = parseMe(await auth.api().get('/auth/me'))
        if (gen !== generation) return
        me.value = next
        const keep = next.memberships.some((m) => m.farm_business_id === activeFarmId.value)
        activeFarmId.value = keep ? activeFarmId.value : (next.memberships[0]?.farm_business_id ?? null)
        status.value = 'ready'
      } catch {
        // 401 already ended the session in the client; anything else (network, 5xx, bad body) is fail-closed.
        if (gen !== generation) return
        if (status.value !== 'ready') {
          me.value = null
          activeFarmId.value = null
          status.value = 'error'
        }
      } finally {
        if (gen === generation) pending = null
      }
    })()
    return pending
  }

  /** Loads once per session; after a failure the next call retries. */
  function ensureLoaded(): Promise<void> {
    return status.value === 'ready' ? Promise.resolve() : load()
  }
  /** Explicit refresh (retry button, token refresh). */
  function reload(): Promise<void> {
    return load()
  }

  function reset() {
    generation += 1
    pending = null
    me.value = null
    activeFarmId.value = null
    status.value = 'idle'
  }

  // Sync watchers: a logout right after a login must not slip between two flushes.
  watch(
    () => auth.isAuthenticated,
    (v) => {
      if (v) void load()
      else reset()
    },
    { flush: 'sync' },
  )
  // Permissions can change on the server at any time; a silent token refresh is a natural moment to re-read them.
  watch(
    () => auth.refreshCount,
    () => void load(),
    { flush: 'sync' },
  )

  return { me, status, farms, activeFarmId, activeFarm, activeRoles, activeBusinessType, isPrepAccount, hasMembership, hasGlobalAccess, isPlatformAdmin, noAffiliation, displayName, can, canInActiveFarm, setActiveFarm, ensureLoaded, reload, reset }
})
