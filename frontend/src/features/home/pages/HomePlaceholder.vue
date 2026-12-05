<script setup lang="ts">
// Temporary landing content inside the shell (the shell owns <main>, the header and the logout button).
import { RouterLink } from 'vue-router'
import { useAccessStore } from '@/shell/access'

const access = useAccessStore()
</script>

<template>
  <section class="placeholder-page">
    <h1>로그인되었습니다</h1>
    <p v-if="access.activeFarm">{{ access.activeFarm.farm_name }}</p>
    <p v-else-if="access.hasGlobalAccess">시스템 관리자(소속 농가 없음)로 로그인했습니다. 왼쪽 메뉴의 전역 화면(메뉴 관리·기준정보·계정 관리)을 사용할 수 있습니다. 농가 단위 화면은 농가 소속이 있어야 열립니다.</p>
    <p>역할별 홈 화면은 이후 작업에서 구현됩니다.</p>
    <p v-if="access.can('PROFIT_VIEW') || access.can('WORK_LOG_VIEW')"><RouterLink to="/dashboard">홈 대시보드 열기</RouterLink></p>
    <p v-if="access.can('WORK_PLAN_VIEW')"><RouterLink to="/m/home">오늘 할 일(모바일 홈)</RouterLink></p>
  </section>
</template>

<style scoped>
.placeholder-page {
  max-width: 480px;
}
</style>
