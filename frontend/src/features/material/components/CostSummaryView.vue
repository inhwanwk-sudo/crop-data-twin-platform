<script setup lang="ts">
// @trace FR-MATERIAL-03
// 자재비 요약 (SCR-MATERIAL-01, GET /materials/cost-summary): management basis (사용일, split by price source: 실거래 / 표준 /
// 단가 없음) and cash basis (구매일) shown side by side (ADR-0097/0098/0110). The server's own source check is surfaced.
import BaseBanner from '@/components/BaseBanner.vue'
import { PRICE_SOURCE_LABEL, formatNumber, typeLabel } from '../rules'
import type { CostSummary } from '../types'

defineProps<{ summary: CostSummary | null; needsCycle: boolean; loading: boolean; error: string }>()
const entries = <T,>(o: Record<string, T>): Array<[string, T]> => Object.entries(o).sort(([a], [b]) => a.localeCompare(b))
</script>

<template>
  <section class="mt-sum" aria-label="자재비 요약">
    <h2>자재비 요약</h2>
    <p v-if="needsCycle" class="mt-hint">작형을 선택하면 그 작형의 자재비를 보여 줍니다.</p>
    <p v-else-if="loading" class="mt-hint" aria-busy="true">불러오는 중입니다.</p>
    <BaseBanner v-else-if="error" tone="danger">{{ error }}</BaseBanner>
    <template v-else-if="summary">
      <dl class="mt-sum__cards">
        <div class="mt-sum__card">
          <dt>경영원가(사용일 기준)</dt>
          <dd>{{ formatNumber(summary.management.total_amount) }}원</dd>
        </div>
        <div class="mt-sum__card">
          <dt>현금(구매일 기준)</dt>
          <dd>{{ formatNumber(summary.cash.total_amount) }}원</dd>
        </div>
      </dl>
      <p class="mt-hint">경영원가는 자재를 쓴 날, 현금은 자재를 산 날에 비용으로 잡습니다. 두 값은 서로 더하지 않습니다. 투입 {{ summary.management.usage_count }}건, 구매 {{ summary.cash.purchase_count }}건.</p>
      <BaseBanner v-if="!summary.management.matches" tone="warning">원가 기록과 투입 합계가 다릅니다(원가 기록 {{ formatNumber(summary.management.cost_log_total) }}원 / 투입 합계 {{ formatNumber(summary.management.input_usage_total) }}원). 관리자에게 확인을 요청해 주세요.</BaseBanner>
      <div class="mt-sum__tables">
        <table class="mt-table mt-table--compact">
          <caption>단가 구분별 (경영원가)</caption>
          <thead><tr><th scope="col">구분</th><th scope="col" class="num">금액</th><th scope="col" class="num">건수</th></tr></thead>
          <tbody>
            <tr v-for="[k, s] in entries(summary.management.by_price_source)" :key="k">
              <td data-label="구분">{{ PRICE_SOURCE_LABEL[k] ?? k }}</td>
              <td data-label="금액" class="num">{{ formatNumber(s.amount) }}</td>
              <td data-label="건수" class="num">{{ s.count }}</td>
            </tr>
            <tr v-if="entries(summary.management.by_price_source).length === 0"><td colspan="3">사용 기록이 없습니다.</td></tr>
          </tbody>
        </table>
        <table class="mt-table mt-table--compact">
          <caption>대분류별 (경영원가)</caption>
          <thead><tr><th scope="col">대분류</th><th scope="col" class="num">금액</th></tr></thead>
          <tbody>
            <tr v-for="[k, a] in entries(summary.management.by_material_type)" :key="k">
              <td data-label="대분류">{{ typeLabel(k) }}</td>
              <td data-label="금액" class="num">{{ formatNumber(a) }}</td>
            </tr>
          </tbody>
        </table>
        <table class="mt-table mt-table--compact">
          <caption>월별</caption>
          <thead><tr><th scope="col">월</th><th scope="col" class="num">경영원가</th><th scope="col" class="num">현금</th></tr></thead>
          <tbody>
            <tr v-for="m in [...new Set([...Object.keys(summary.management.by_month), ...Object.keys(summary.cash.by_month)])].sort()" :key="m">
              <td data-label="월">{{ m }}</td>
              <td data-label="경영원가" class="num">{{ formatNumber(summary.management.by_month[m] ?? 0) }}</td>
              <td data-label="현금" class="num">{{ formatNumber(summary.cash.by_month[m] ?? 0) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </section>
</template>
