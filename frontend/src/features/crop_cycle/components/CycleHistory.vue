<script setup lang="ts">
// @trace FR-CYCLE-03
// 상태 전이 이력 (SCR-CYCLE-02 보조 버튼): every transition with its reason. A registration is not a transition and has no row.
import { STATUS_LABEL, type CycleStatus, type HistoryRecord } from '../types'

defineProps<{ rows: HistoryRecord[]; loading: boolean; error: string }>()

const label = (s: string | null): string => (s === null ? '-' : (STATUS_LABEL[s as CycleStatus] ?? s))
function when(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('ko-KR', { timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false })
}
</script>

<template>
  <section class="cyc-section" aria-label="상태 전이 이력">
    <h2>상태 전이 이력</h2>
    <p v-if="loading" aria-busy="true" class="cyc-hint">불러오는 중입니다.</p>
    <p v-else-if="error" class="cyc-hint" role="alert">{{ error }}</p>
    <p v-else-if="rows.length === 0" class="cyc-hint">상태 전이 이력이 없습니다. 등록은 이력이 아니라 변경 이력(audit_log)에 남습니다.</p>
    <table v-else class="cyc-table">
      <thead>
        <tr>
          <th scope="col">일시</th>
          <th scope="col">이전 상태</th>
          <th scope="col">변경 상태</th>
          <th scope="col">사유</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="h in rows" :key="h.history_id">
          <td data-label="일시">{{ when(h.changed_at) }}</td>
          <td data-label="이전 상태">{{ label(h.previous_status) }}</td>
          <td data-label="변경 상태">{{ label(h.new_status) }}</td>
          <td data-label="사유">{{ h.reason ?? '-' }}</td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
