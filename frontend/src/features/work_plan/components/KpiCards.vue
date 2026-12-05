<script setup lang="ts">
// @trace FR-PLAN-04
// KPI of the plans against what was done (GET /work-plans/kpi): 완료율, 지연율, 적기 준수율 + the counts behind them.
// Shared by SCR-PLAN-01 (PC) and SCR-HOME-M-01 (mobile summary). A null rate (no plans) is shown as "-", never as 0.
import { pctText } from '../rules'
import type { KpiRecord } from '../types'

defineProps<{
  label: string
  kpi: KpiRecord | null
  /** true = no cycle chosen yet (the API needs crop_cycle_id): a hint instead of numbers. */
  needsCycle?: boolean
  loading?: boolean
  error?: string
}>()
</script>

<template>
  <section class="wp-kpi" :aria-label="label">
    <p v-if="needsCycle" class="wp-hint">작형을 선택하면 완료율·지연율·적기 준수율을 계획 대비 실적 기준으로 보여 줍니다.</p>
    <p v-else-if="error" class="wp-hint" role="alert">{{ error }}</p>
    <p v-else-if="loading && !kpi" class="wp-hint" aria-busy="true">불러오는 중입니다.</p>
    <template v-else-if="kpi">
      <dl class="wp-kpi__cards">
        <div class="wp-kpi__card">
          <dt>완료율</dt>
          <dd data-kpi="completion">{{ pctText(kpi.completion_rate_pct) }}</dd>
        </div>
        <div class="wp-kpi__card">
          <dt>지연율</dt>
          <dd data-kpi="delay">{{ pctText(kpi.delay_rate_pct) }}</dd>
        </div>
        <div class="wp-kpi__card">
          <dt>적기 준수율</dt>
          <dd data-kpi="on_time">{{ pctText(kpi.on_time_rate_pct) }}</dd>
        </div>
      </dl>
      <ul class="wp-kpi__counts">
        <li>취소 제외 {{ kpi.total_plans }}건</li>
        <li>완료 {{ kpi.completed_count }}건</li>
        <li>지연 {{ kpi.delayed_count }}건</li>
        <li>적기 {{ kpi.on_time_count }}건</li>
        <li v-if="kpi.cancelled_excluded > 0">취소 {{ kpi.cancelled_excluded }}건은 계산에서 제외</li>
      </ul>
      <p v-if="kpi.scope === 'OWN_PLANS'" class="wp-hint">내가 맡은 계획만 계산한 값입니다.</p>
      <p v-if="kpi.total_plans === 0" class="wp-hint">계획이 없어 비율을 계산하지 않았습니다.</p>
    </template>
  </section>
</template>
