<script setup lang="ts">
// @trace FR-MENU-01 FR-AUTH-04
// Target of the direct-URL guard: either the user lacks the permission, or the permission list (GET /auth/me) could
// not be read, in which case nothing is granted (fail-closed) and a retry is offered.
import { useRoute, useRouter } from 'vue-router'
import { safeRedirect } from '@/app/router'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from './access'

const access = useAccessStore()
const route = useRoute()
const router = useRouter()

/** Re-read the permissions, then re-enter the screen the guard turned away (the guard decides again). */
async function retry() {
  await access.reload()
  if (typeof route.query.from === 'string') await router.replace(safeRedirect(route.query.from))
}
</script>

<template>
  <section class="forbidden">
    <template v-if="access.status === 'error'">
      <h1>권한 정보를 확인하지 못했습니다</h1>
      <p>네트워크 또는 서버 문제로 사용 권한을 확인하지 못해 이 화면을 열지 않았습니다. 잠시 후 다시 시도해 주세요.</p>
      <BaseButton weight="outline" @click="retry">다시 시도</BaseButton>
    </template>
    <template v-else-if="access.hasGlobalAccess && !access.activeFarm">
      <h1>농가를 선택해야 하는 화면입니다</h1>
      <p>이 화면은 농가 단위로 동작합니다. 시스템 관리자 계정은 소속 농가가 없어 이 화면을 열 수 없습니다. 메뉴 관리·기준정보·계정 관리 등 전역 화면은 왼쪽 메뉴에서 사용할 수 있습니다.</p>
    </template>
    <template v-else>
      <h1>접근 권한이 없습니다</h1>
      <p>이 화면을 사용할 권한이 없습니다. 필요한 경우 농장주 또는 시스템 관리자에게 권한을 요청해 주세요.</p>
    </template>
    <BaseButton weight="outline" to="/">홈으로 이동</BaseButton>
  </section>
</template>

<style scoped>
.forbidden {
  display: grid;
  gap: var(--space-3);
  max-width: 560px;
}
</style>
