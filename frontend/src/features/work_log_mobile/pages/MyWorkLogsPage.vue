<script setup lang="ts">
// @trace FR-WORK-07 FR-AUTH-04
// SCR-WORK-M-01 정정 모드, step 1: my own work logs -> pick one to correct (/m/work/mine, WO-231 assumption). Online only; no money anywhere.
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import type { WorkLog } from '@/features/work_log_admin/types'
import { useAccessStore } from '@/shell/access'
import { ownLogs, readError } from '../correction'
import { listMyLogs } from '../correctionApi'
import '../work_log_mobile.css'

const access = useAccessStore()
const me = computed(() => access.me?.user.app_user_id ?? '')
const logs = ref<WorkLog[]>([])
const loading = ref(true)
const failure = ref('')

async function load(): Promise<void> {
  loading.value = true
  failure.value = ''
  try {
    logs.value = ownLogs(await listMyLogs(access.activeFarmId ?? ''), me.value)
  } catch (e) {
    failure.value = readError(e)
  } finally {
    loading.value = false
  }
}
onMounted(() => void load())
</script>

<template>
  <div class="wm-page">
    <header class="wm-head">
      <div>
        <h1>내 작업일지 정정</h1>
        <p v-if="access.activeFarm" class="wm-sub">{{ access.activeFarm.farm_name }}</p>
      </div>
      <RouterLink class="wm-sync-link" to="/m/work/new">작업일지 입력</RouterLink>
    </header>
    <p class="wm-note wm-note--info">내가 쓴 일지를 마감 전까지 고칠 수 있습니다. 정정은 연결된 상태에서만 저장되며 사유가 필요합니다.</p>
    <p v-if="loading" class="wm-hint" role="status">불러오는 중입니다.</p>
    <div v-else-if="failure" class="wm-note wm-note--danger" role="alert">
      <p>{{ failure }}</p>
      <button type="button" class="wm-btn wm-btn--outline" @click="load()">다시 시도</button>
    </div>
    <p v-else-if="logs.length === 0" class="wm-note">정정할 수 있는 내 작업일지가 없습니다.</p>
    <ul v-else class="wm-list" aria-label="내 작업일지">
      <li v-for="l in logs" :key="l.work_log_id" class="wm-card">
        <div class="wm-card__top">
          <h2>{{ l.work_name || '작업' }}</h2>
        </div>
        <p class="wm-meta">{{ l.log_date }} · {{ l.crop_cycle_id }}</p>
        <p v-if="l.details" class="wm-meta">{{ l.details }}</p>
        <RouterLink class="wm-btn wm-btn--outline" :to="`/m/work/${l.work_log_id}/edit`" :aria-label="`${l.work_name || '작업'} ${l.log_date} 정정`">정정</RouterLink>
      </li>
    </ul>
  </div>
</template>
