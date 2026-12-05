<script setup lang="ts">
// @trace FR-WORK-03 FR-WORK-04
// '임시 저장' status badge of the outbox (SCR-WORK-M-01 item 7, SCR-HOME-M-01): one link to SCR-WORK-M-02 with the counts of the
// entries that are not on the server yet. `always` = the quick-entry header (the link exists even with nothing waiting); otherwise
// (home) it shows only while something waits, fails or needs the manager.
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import { outbox } from '@/offline/service'
import '../work_log_mobile.css'

const props = defineProps<{ always?: boolean }>()
const waiting = computed(() => outbox.logs.filter((l) => l.status === 'LOCAL_SAVED' || l.status === 'SYNC_PENDING').length)
const failed = computed(() => outbox.logs.filter((l) => l.status === 'SYNC_FAILED' && l.failure_kind !== 'CONFLICT').length)
const review = computed(() => outbox.logs.filter((l) => l.status === 'SYNC_FAILED' && l.failure_kind === 'CONFLICT').length)
const any = computed(() => waiting.value + failed.value + review.value > 0)
</script>

<template>
  <RouterLink v-if="props.always || any" class="wm-sync-link" to="/m/work/conflicts">
    동기화 상태
    <span v-if="waiting" class="wm-chip">임시저장 {{ waiting }}건</span>
    <span v-if="failed" class="wm-chip wm-chip--danger">전송 실패 {{ failed }}건</span>
    <span v-if="review" class="wm-chip wm-chip--warning">검토 대기 {{ review }}건</span>
  </RouterLink>
</template>
