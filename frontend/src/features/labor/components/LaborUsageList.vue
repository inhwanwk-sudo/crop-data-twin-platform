<script setup lang="ts">
// @trace FR-LABOR-01 FR-LABOR-03 FR-LABOR-05 FR-LABOR-07 FR-AUTH-04
// Labor usages of one work log (GET /work-logs/{id}/labor): type, DAY/JOB, paid, hours, days and - only for roles that see money - the
// cash and management cost side by side (unpaid own/family labour: 0 in cash). Reusable by SCR-WORK-01 / SCR-WORK-M-01 (their owners mount it);
// no row buttons (ADR-0061): a row emits `select`, the owner shows the correction panel.
import { PAY_BASIS_LABEL, cashBasisText, formatWon, laborTypeLabel } from '../rules'
import type { UsageRecord } from '../types'

defineProps<{ items: UsageRecord[]; canSeeAmounts: boolean; selectedId?: string | null }>()
const emit = defineEmits<{ select: [id: string] }>()
</script>

<template>
  <section class="lb-list" aria-label="인력 투입 이력">
    <p v-if="items.length === 0" class="lb-empty">인력 투입 기록이 없습니다.</p>
    <table v-else class="lb-table" role="table">
      <thead>
        <tr role="row">
          <th role="columnheader" scope="col">인력 유형</th>
          <th role="columnheader" scope="col">단가 기준</th>
          <th role="columnheader" scope="col">유급 여부</th>
          <th role="columnheader" scope="col" class="num">작업시간</th>
          <th role="columnheader" scope="col" class="num">작업일수</th>
          <template v-if="canSeeAmounts">
            <th role="columnheader" scope="col" class="num">현금 기준</th>
            <th role="columnheader" scope="col" class="num">경영원가 기준</th>
          </template>
          <th role="columnheader" scope="col">상태</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="u in items" :key="u.labor_usage_id" role="row" :class="{ 'is-selected': u.labor_usage_id === selectedId, 'is-ended': u.is_cancelled }">
          <td role="cell" data-label="인력 유형">
            <button type="button" class="lb-link" @click="emit('select', u.labor_usage_id)">{{ laborTypeLabel(u.labor_type) }}</button>
          </td>
          <td role="cell" data-label="단가 기준">{{ PAY_BASIS_LABEL[u.pay_basis] }}</td>
          <td role="cell" data-label="유급 여부">{{ u.paid_yn ? '유급' : '무급' }}</td>
          <td role="cell" data-label="작업시간" class="num">{{ u.work_hours ?? '-' }}</td>
          <td role="cell" data-label="작업일수" class="num">{{ u.work_days ?? '-' }}</td>
          <template v-if="canSeeAmounts">
            <td role="cell" data-label="현금 기준" class="num">{{ cashBasisText(u) }}</td>
            <td role="cell" data-label="경영원가 기준" class="num">{{ formatWon(u.management_cost_amount) }}</td>
          </template>
          <td role="cell" data-label="상태">
            <span v-if="u.is_cancelled" class="lb-badge">취소 정정</span>
            <span v-for="w in u.warnings" :key="w.code" class="lb-badge lb-badge--warn" role="note">{{ w.message }}</span>
          </td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
