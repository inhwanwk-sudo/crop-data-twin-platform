<script setup lang="ts">
// @trace FR-LABOR-02 FR-LABOR-03 FR-AUTH-04
// Labor cost of a crop cycle (GET /labor/cost-summary): cash basis and management-cost basis side by side, difference = management - cash
// (ADR-0098). Reusable by SCR-COST-01. Roles without LABOR_VIEW (FIELD_WORKER) get nothing rendered and their owner must not request it.
import { formatWon, laborTypeLabel } from '../rules'
import type { SummaryRecord } from '../types'

defineProps<{ summary: SummaryRecord | null; canView: boolean }>()
</script>

<template>
  <section v-if="canView && summary" class="lb-box" aria-label="인건비 요약">
    <h2>인건비 요약</h2>
    <dl class="lb-dl">
      <dt>현금 기준</dt>
      <dd>{{ formatWon(summary.cash_cost_amount) }}</dd>
      <dt>경영원가 기준</dt>
      <dd>{{ formatWon(summary.management_cost_amount) }}</dd>
      <dt>차이(경영원가 − 현금)</dt>
      <dd>{{ formatWon(summary.difference_amount) }}</dd>
      <dt>투입 건수</dt>
      <dd>{{ summary.usage_count }}건</dd>
    </dl>
    <p class="lb-hint">무급 자가·가족 노동은 현금 기준 0, 경영원가 기준은 표준일당을 적용합니다. 도급은 두 기준이 같은 금액입니다.</p>
    <table v-if="summary.by_labor_type.length > 0" class="lb-table" role="table">
      <thead>
        <tr role="row">
          <th role="columnheader" scope="col">인력 유형</th>
          <th role="columnheader" scope="col" class="num">작업일수</th>
          <th role="columnheader" scope="col" class="num">현금 기준</th>
          <th role="columnheader" scope="col" class="num">경영원가 기준</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="t in summary.by_labor_type" :key="t.labor_type" role="row">
          <td role="cell" data-label="인력 유형">{{ laborTypeLabel(t.labor_type) }}</td>
          <td role="cell" data-label="작업일수" class="num">{{ t.work_days }}</td>
          <td role="cell" data-label="현금 기준" class="num">{{ formatWon(t.cash_cost_amount) }}</td>
          <td role="cell" data-label="경영원가 기준" class="num">{{ formatWon(t.management_cost_amount) }}</td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
