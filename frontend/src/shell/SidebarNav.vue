<script setup lang="ts">
// @trace FR-MENU-01
// Sidebar tree. Data: nav store (GET /nav-menu-items). Visibility: permission-aware via the access store (GET /auth/me)
// and route meta.
// Groups start collapsed (ADR-0151) except the group holding the current screen. Entries whose screen is not built
// yet are shown disabled with a reason (ADR-0057/0061: unavailable actions stay visible, disabled, with a reason).
import { computed, reactive, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAccessStore } from './access'
import { useNavStore } from './navStore'
import { visibleTree } from './navTree'

const nav = useNavStore()
const access = useAccessStore()
const route = useRoute()
const router = useRouter()

/** Screen prefix -> implemented route (routes carry `meta.screenPrefix` and `meta.permission`). */
function target(prefix: string) {
  for (const r of router.getRoutes()) {
    if (r.meta.screenPrefix === prefix) return { path: r.path, permission: r.meta.permission }
  }
  return undefined
}

// WO-428: a user whose active roles are all FIELD_WORKER has no menu entry for the PC screens SCR-PEST / SCR-GROW (navTree.FIELD_WORKER_ONLY_HIDDEN).
const fieldWorkerOnly = computed(() => access.activeRoles.length > 0 && access.activeRoles.every((r) => r === 'FIELD_WORKER'))
const tree = computed(() => visibleTree(nav.groups, { can: (c) => access.can(c), target, fieldWorkerOnly: fieldWorkerOnly.value }))

const expanded = reactive<Record<string, boolean>>({})
watch(
  [tree, () => route.path],
  () => {
    for (const g of tree.value) {
      if (g.children.some((c) => c.path === route.path)) expanded[g.nav_menu_id] = true
    }
  },
  { immediate: true },
)
function toggle(id: string) {
  expanded[id] = !expanded[id]
}
</script>

<template>
  <nav class="sidebar" aria-label="주 메뉴" :aria-busy="nav.loaded ? undefined : 'true'">
    <p v-if="nav.failed" class="sidebar__note" role="alert">메뉴를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.</p>
    <ul class="sidebar__groups">
      <li v-for="g in tree" :key="g.nav_menu_id" class="nav-group">
        <button
          type="button"
          class="nav-group__toggle"
          :aria-expanded="expanded[g.nav_menu_id] ? 'true' : 'false'"
          :aria-controls="`nav-sub-${g.nav_menu_id}`"
          @click="toggle(g.nav_menu_id)"
        >
          <span class="nav-group__icon" aria-hidden="true">{{ g.icon }}</span>
          <span class="nav-group__label">{{ g.menu_key }}</span>
          <span class="nav-group__chevron" aria-hidden="true">{{ expanded[g.nav_menu_id] ? '▾' : '▸' }}</span>
        </button>
        <ul v-if="expanded[g.nav_menu_id]" :id="`nav-sub-${g.nav_menu_id}`" class="nav-leaves">
          <li v-for="c in g.children" :key="c.nav_menu_id" class="nav-leaf">
            <RouterLink v-if="c.path" :to="c.path" class="nav-item">{{ c.menu_key }}</RouterLink>
            <button v-else type="button" class="nav-item nav-item--pending" aria-disabled="true" @click.prevent>
              {{ c.menu_key }}<span class="nav-item__reason"> (준비 중)</span>
            </button>
          </li>
        </ul>
      </li>
    </ul>
  </nav>
</template>

<style>
.sidebar__groups,
.nav-leaves {
  list-style: none;
  margin: 0;
  padding: 0;
}
.sidebar__note {
  margin: 0 var(--space-3) var(--space-3);
  color: var(--color-danger);
}
.nav-group__toggle,
.nav-item {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  width: 100%;
  min-height: 40px;
  padding: 0 var(--space-4);
  border: 0;
  background: transparent;
  color: var(--color-text-strong);
  font: inherit;
  text-align: left;
  text-decoration: none;
  cursor: pointer;
}
.nav-group__toggle {
  font-weight: 700;
}
.nav-group__label {
  flex: 1;
}
.nav-group__toggle:hover,
.nav-item:hover {
  background: var(--color-neutral-100);
}
.nav-item {
  padding-left: var(--space-8);
  font-weight: 400;
}
.nav-item.router-link-exact-active {
  background: var(--color-primary-subtle);
  color: var(--color-text-strong);
  font-weight: 700;
}
.nav-item--pending {
  color: var(--color-text-muted);
  cursor: not-allowed;
}
.nav-item--pending:hover {
  background: transparent;
}
.nav-item__reason {
  font-size: var(--font-caption-size);
}
@media (max-width: 767px) {
  .nav-group__toggle,
  .nav-item {
    min-height: 44px;
  }
}
</style>
