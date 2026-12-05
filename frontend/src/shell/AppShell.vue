<script setup lang="ts">
// @trace FR-MENU-01
// Application shell: header + Sidebar (from GET /nav-menu-items) + content. PC layout is a fixed side column;
// below 768px the Sidebar becomes a drawer behind the header button (catalog CMP-DIS-003: mobile uses a left drawer).
import { computed, onMounted, ref, watch } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import BaseButton from '@/components/BaseButton.vue'
import BaseBanner from '@/components/BaseBanner.vue'
import FarmSwitcher from './FarmSwitcher.vue'
import NoMembershipNotice from './NoMembershipNotice.vue'
import SidebarNav from './SidebarNav.vue'
import { useAccessStore } from './access'
import { useNavStore } from './navStore'

const auth = useAuthStore()
const nav = useNavStore()
const access = useAccessStore()
const route = useRoute()
const router = useRouter()
const drawerOpen = ref(false)
/** /auth/me answered, no farm and no global permission (ADR-0171: a platform SYS_ADMIN still gets the shell): no Sidebar, one explanation (ADR-0162: empty memberships). */
const noMembership = computed(() => access.noAffiliation)

onMounted(() => {
  void access.ensureLoaded()
  void nav.ensureLoaded()
})
watch(
  () => route.fullPath,
  () => {
    drawerOpen.value = false
  },
)

async function logout() {
  await auth.logout()
  await router.push({ name: 'login' })
}
</script>

<template>
  <div class="shell">
    <a class="skip-link" href="#main-content">본문으로 건너뛰기</a>
    <header class="shell__header">
      <button
        v-if="!noMembership"
        type="button"
        class="shell__drawer-btn"
        aria-controls="shell-sidebar"
        :aria-expanded="drawerOpen ? 'true' : 'false'"
        @click="drawerOpen = !drawerOpen"
      >
        <span aria-hidden="true">☰</span>
        <span class="sr-only">{{ drawerOpen ? '메뉴 닫기' : '메뉴 열기' }}</span>
      </button>
      <span class="shell__brand">무안지역 영농경영플랫폼</span>
      <FarmSwitcher />
      <span v-if="access.displayName" class="shell__user">{{ access.displayName }}</span>
      <BaseButton weight="outline" size="sm" @click="logout">로그아웃</BaseButton>
    </header>
    <aside v-if="!noMembership" id="shell-sidebar" class="shell__side" :class="{ 'is-open': drawerOpen }">
      <SidebarNav />
    </aside>
    <main id="main-content" class="shell__main" :class="{ 'shell__main--full': noMembership }" tabindex="-1">
      <BaseBanner v-if="access.status === 'error' && route.name !== 'forbidden'" tone="danger">
        <p>사용자 권한 정보를 불러오지 못했습니다. 권한이 확인되기 전까지 일부 메뉴와 기능이 보이지 않을 수 있습니다.</p>
        <BaseButton weight="outline" size="sm" @click="access.reload()">다시 시도</BaseButton>
      </BaseBanner>
      <NoMembershipNotice v-if="noMembership" />
      <RouterView v-else />
    </main>
  </div>
</template>

<style>
.shell {
  display: grid;
  grid-template-columns: 248px minmax(0, 1fr);
  grid-template-rows: auto 1fr;
  grid-template-areas: 'header header' 'side main';
  min-height: 100vh;
}
.skip-link {
  position: absolute;
  left: var(--space-2);
  top: -48px;
  z-index: var(--z-toast);
  background: var(--color-surface);
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-md);
}
.skip-link:focus {
  top: var(--space-2);
}
.shell__header {
  grid-area: header;
  display: flex;
  align-items: center;
  gap: var(--space-3);
  min-height: 52px;
  padding: 0 var(--space-4);
  background: var(--color-surface);
  border-bottom: 1px solid var(--color-border-default);
  position: sticky;
  top: 0;
  z-index: var(--z-header);
}
.shell__brand {
  flex: 1;
  font-weight: 700;
  color: var(--color-text-strong);
}
.shell__user {
  color: var(--color-text-strong);
}
.shell__main--full {
  grid-column: 1 / -1;
}
.shell__drawer-btn {
  display: none;
  min-width: 44px;
  min-height: 44px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  color: var(--color-text-strong);
  font-size: 20px;
  cursor: pointer;
}
.shell__side {
  grid-area: side;
  background: var(--color-surface);
  border-right: 1px solid var(--color-border-default);
  padding: var(--space-3) 0;
  overflow-y: auto;
}
.shell__main {
  grid-area: main;
  min-width: 0;
  padding: var(--space-5) var(--space-6);
}
.shell__main:focus {
  outline: none;
}
@media (max-width: 767px) {
  .shell {
    grid-template-columns: minmax(0, 1fr);
    grid-template-areas: 'header' 'main';
  }
  .shell__drawer-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }
  .shell__side {
    display: none;
    position: fixed;
    top: 52px;
    left: 0;
    bottom: 0;
    width: min(300px, 86vw);
    z-index: var(--z-drawer);
    box-shadow: var(--shadow-md);
  }
  .shell__side.is-open {
    display: block;
  }
  .shell__main {
    padding: var(--space-4);
  }
}
</style>
