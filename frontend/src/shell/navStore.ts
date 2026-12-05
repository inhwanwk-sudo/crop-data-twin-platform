// @trace FR-MENU-01
import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { parseNavTree, type NavGroup } from './navTree'

export const useNavStore = defineStore('nav', () => {
  const auth = useAuthStore()
  const groups = ref<NavGroup[]>([])
  const loaded = ref(false)
  const failed = ref(false)
  let pending: Promise<void> | null = null

  /** GET /nav-menu-items (open to every logged-in user). Re-run after SCR-MENU-01 changes the tree. */
  function reload(): Promise<void> {
    pending ??= (async () => {
      await Promise.resolve() // assign `pending` before the finally block can run
      try {
        groups.value = parseNavTree(await auth.api().get('/nav-menu-items'))
        failed.value = false
      } catch {
        failed.value = true
      } finally {
        loaded.value = true
        pending = null
      }
    })()
    return pending
  }
  function ensureLoaded(): Promise<void> {
    return loaded.value ? Promise.resolve() : reload()
  }
  function reset() {
    groups.value = []
    loaded.value = false
    failed.value = false
    pending = null
  }

  watch(() => auth.isAuthenticated, (v) => {
    if (!v) reset()
  })

  return { groups, loaded, failed, reload, ensureLoaded, reset }
})
