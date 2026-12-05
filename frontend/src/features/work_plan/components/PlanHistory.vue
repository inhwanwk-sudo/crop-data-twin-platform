<script setup lang="ts">
// @trace FR-PLAN-02 FR-PLAN-05
// 변경 이력 (GET /work-plans/{id}/history): read-only table of work_plan_history. An assignee change shows names, not ids.
import { historyFieldLabel } from '../rules'
import type { HistoryRecord } from '../types'

const props = defineProps<{
  items: HistoryRecord[]
  loading?: boolean
  error?: string
  /** app_user_id -> label, to show who an assignee_id stands for. */
  nameOf: (id: string | null) => string
}>()

function valueText(h: HistoryRecord, v: string | null): string {
  if (v === null || v === '') return '-'
  return h.changed_field === 'assignee_id' ? props.nameOf(v) : v
}
const when = (iso: string) => iso.slice(0, 16).replace('T', ' ')
</script>

<template>
  <section class="wp-history" aria-label="변경 이력">
    <h3>변경 이력</h3>
    <p v-if="loading" class="wp-hint" aria-busy="true">불러오는 중입니다.</p>
    <p v-else-if="error" class="wp-hint" role="alert">{{ error }}</p>
    <p v-else-if="items.length === 0" class="wp-hint">변경 이력이 없습니다.</p>
    <table v-else class="wp-table wp-table--compact">
      <thead>
        <tr>
          <th scope="col">변경 일시</th>
          <th scope="col">변경 항목</th>
          <th scope="col">변경 전</th>
          <th scope="col">변경 후</th>
          <th scope="col">사유</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="h in items" :key="h.history_id">
          <td data-label="변경 일시">{{ when(h.changed_at) }}</td>
          <td data-label="변경 항목">{{ historyFieldLabel(h.changed_field) }}</td>
          <td data-label="변경 전">{{ valueText(h, h.before_value) }}</td>
          <td data-label="변경 후">{{ valueText(h, h.after_value) }}</td>
          <td data-label="사유">{{ h.reason ?? '-' }}</td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
