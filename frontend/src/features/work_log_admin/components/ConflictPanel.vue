<script setup lang="ts">
// @trace FR-WORK-06 FR-WORK-04
// 동기화 충돌 해결 (SCR-WORK-01, ADR-0148/0065: resolution happens on the PC only). DiffViewer (CMP-CPX-003): the local and the server
// value of every conflicting field side by side; '로컬 값 유지' / '서버 값 유지' resolve ALL conflicting fields of the log at once
// (POST /work-logs/{id}/resolve-conflict); the reason is optional but never blank when typed. Never resolved silently on the client.
import { computed, ref } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { conflictRows, type ActionState } from '../rules'
import type { ConflictEntry } from '../types'

const props = defineProps<{ data: Record<string, ConflictEntry>; action: ActionState; busy?: boolean; error?: string }>()
const emit = defineEmits<{ resolve: [resolution: 'KEEP_LOCAL' | 'KEEP_SERVER', reason: string] }>()
const reason = ref('')
const rows = computed(() => conflictRows(props.data))
const blocked = computed(() => !props.action.enabled)
</script>

<template>
  <section class="wl-conflict" aria-label="동기화 충돌 해결">
    <h3>동기화 충돌 해결</h3>
    <p class="wl-hint">오프라인에서 입력한 값(로컬)과 서버에 이미 있던 값이 달라 관리자 검토로 넘어온 기록입니다. 어느 쪽 값을 남길지 선택해 주세요. 선택은 충돌한 모든 항목에 적용되고, 정정 이력에 두 값이 모두 남습니다.</p>
    <table role="table" class="wl-table wl-table--compact" aria-label="로컬 값과 서버 값 비교">
      <thead>
        <tr role="row">
          <th role="columnheader" scope="col">항목</th>
          <th role="columnheader" scope="col">로컬 값</th>
          <th role="columnheader" scope="col">서버 값</th>
        </tr>
      </thead>
      <tbody>
        <tr role="row" v-for="r in rows" :key="r.field">
          <th role="rowheader" scope="row">{{ r.label }}</th>
          <td role="cell" data-label="로컬 값">{{ r.local }}</td>
          <td role="cell" data-label="서버 값">{{ r.server }}</td>
        </tr>
      </tbody>
    </table>
    <div class="form-field">
      <label class="form-label" for="wl-c-reason">해결 사유(선택)</label>
      <textarea id="wl-c-reason" v-model="reason" class="form-control" rows="2" />
    </div>
    <ClosedAwareBanner v-if="error" :text="error" />
    <div class="wl-actions">
      <button type="button" class="btn btn--filled btn--neutral btn--md" :disabled="blocked || busy" :title="action.reason || undefined" @click="emit('resolve', 'KEEP_LOCAL', reason)">로컬 값 유지</button>
      <button type="button" class="btn btn--outline btn--neutral btn--md" :disabled="blocked || busy" :title="action.reason || undefined" @click="emit('resolve', 'KEEP_SERVER', reason)">서버 값 유지</button>
    </div>
    <p v-if="blocked && action.reason" class="wl-hint">{{ action.reason }}</p>
  </section>
</template>
