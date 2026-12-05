<script setup lang="ts">
// @trace FR-PROFIT-01 FR-PROFIT-02 FR-PROFIT-04 FR-PROFIT-06 FR-PROFIT-07 FR-PROFIT-08 FR-PROFIT-09 FR-COST-04 FR-AUTH-04
// SCR-PROFIT-01 작형별 손익 상세 (PC, DOM-18). Spec: screen design Core v1.33 + API Core v1.26 (GET /crop-cycles/{id}/profit-summary?basis=, POST .../recalculate, PROFIT_VIEW).
// Every figure is the server's and shown as received (the screen never recomputes profit): KPI cards (총매출·총비용·순이익·확정도) with the profit rate,
// the three subsidy kinds shown separately (ADR-0156), breakeven quantity/price (ADR-0101, confirmed sales only, a reason when not computable), target gap
// (FR-PROFIT-08), the cash/management basis comparison, settlement and collection. Loss factors (storage / disaster) are an Extended area: shown disabled with the
// activation note, displayed only when the server sends values and never subtracted from the net profit again (ADR-0055). The page is a read screen: the one
// secondary write is the manual recalculation (derived figures only). FIELD_WORKER holds no PROFIT_VIEW: the route guard keeps the screen closed and nothing
// is requested.
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { getProfit, listCycles, recalcProfit } from '../api'
import { BASES, basisLabel, confirmationText, formatKst, formatMoney, formatNumber, formatPct, formatSigned, subsidyRows } from '../rules'
import type { CycleOption, LossFactor, ProfitSummary } from '../types'
import '../profit.css'

const access = useAccessStore()
const route = useRoute()
const farm = computed(() => access.activeFarmId ?? '')
const allowed = computed(() => access.can('PROFIT_VIEW'))

const cycles = ref<CycleOption[]>([])
const cycle = ref(typeof route.query.crop_cycle_id === 'string' ? route.query.crop_cycle_id : '')
const basis = ref<string>('CASH') // spec field rule: default CASH
const data = ref<ProfitSummary | null>(null)
const loading = ref(false)
const loadError = ref(false)
const recalcing = ref(false)
const recalcError = ref(false)

if (allowed.value && farm.value && access.can('CROP_CYCLE_VIEW')) {
  listCycles(farm.value)
    .then((c) => (cycles.value = [...c].sort((a, b) => b.crop_cycle_id.localeCompare(a.crop_cycle_id))))
    .catch(() => (cycles.value = []))
}
const cycleChoices = computed(() => {
  const ids = cycles.value.map((c) => c.crop_cycle_id)
  return cycle.value && !ids.includes(cycle.value) ? [cycle.value, ...ids] : ids
})

let token = 0
async function load() {
  recalcError.value = false
  loadError.value = false
  if (!allowed.value || !cycle.value || !farm.value) {
    data.value = null
    return
  }
  const mine = ++token
  loading.value = true
  try {
    const d = await getProfit(cycle.value, basis.value, farm.value)
    if (mine === token) data.value = d
  } catch {
    if (mine === token) {
      data.value = null
      loadError.value = true
    }
  } finally {
    if (mine === token) loading.value = false
  }
}
async function recalc() {
  if (recalcing.value || !cycle.value) return
  recalcing.value = true
  recalcError.value = false
  const mine = token
  try {
    const d = await recalcProfit(cycle.value, basis.value, farm.value)
    if (mine === token) data.value = d
  } catch {
    recalcError.value = true // the figures on screen stay; nothing was changed
  } finally {
    recalcing.value = false
  }
}
watch([cycle, basis], () => void load(), { immediate: true })

const noData = computed(() => data.value?.data_notice?.code === 'NO_DATA')
const partialNotice = computed(() => (data.value?.data_notice && !noData.value ? data.value.data_notice : null))
const subsidies = computed(() => (data.value ? subsidyRows(data.value.subsidy_breakdown) : []))
const hasBreakeven = computed(() => data.value !== null && (data.value.breakeven_qty_kg !== null || data.value.breakeven_price_per_kg !== null))
const cmp = computed(() => data.value?.basis_comparison ?? null)
const target = computed(() => data.value?.target_gap ?? null)
const targetSet = computed(() => target.value !== null && target.value.status !== 'TARGET_NOT_SET')
const updatedAt = computed(() => (data.value ? formatKst(data.value.calculated_at) : ''))
/** Quantity in kg, unit cost in won/kg, everything else in won (QA-D-088). */
const lossValue = (l: LossFactor) => (l.unit === 'kg' ? `${formatNumber(l.amount ?? 0)} kg` : l.unit === 'won_per_kg' ? `${formatNumber(l.amount ?? 0)} 원/kg` : formatMoney(l.amount ?? 0))
const gapText = (v: number | null, pct: number | null, unit: string) =>
  v === null ? '-' : `${formatSigned(v, unit)}${pct === null ? '' : ` (${formatPct(pct, true)})`}`
</script>

<template>
  <div v-if="farm" :key="farm" class="pf-page">
    <h1>작형별 손익 상세</h1>
    <p class="pf-lead">작형 단위 총비용·총매출·순이익·손익분기·목표 대비 편차를 확인합니다. 모든 수치는 서버가 계산한 값입니다.</p>
    <p class="pf-context" aria-label="작형 맥락">{{ cycle || access.activeFarm?.farm_name }}</p>

    <form class="pf-filter" aria-label="손익 조회 조건" @submit.prevent="load">
      <div class="form-field">
        <label class="form-label" for="pf-cycle">작형</label>
        <select id="pf-cycle" v-model="cycle" class="form-control">
          <option value="">작형을 선택하세요</option>
          <option v-for="c in cycleChoices" :key="c" :value="c">{{ c }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="pf-basis">손익 기준</label>
        <select id="pf-basis" v-model="basis" class="form-control">
          <option v-for="b in BASES" :key="b" :value="b">{{ basisLabel(b) }}</option>
        </select>
      </div>
      <div class="pf-actions">
        <BaseButton weight="outline" :loading="recalcing" :disabled="!cycle || loading" @click="recalc">손익 재계산</BaseButton>
        <BaseButton v-if="access.can('SALES_VIEW')" weight="outline" to="/sales/channels">채널별 비교</BaseButton>
      </div>
    </form>
    <p v-if="updatedAt" class="pf-hint">갱신 시각: {{ updatedAt }}</p>

    <BaseBanner v-if="loadError" tone="danger">
      손익을 불러오지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요.
      <BaseButton weight="outline" @click="load">다시 시도</BaseButton>
    </BaseBanner>
    <BaseBanner v-if="recalcError" tone="danger">
      손익 재계산에 실패했습니다. 화면의 수치는 이전 계산 그대로이며 변경된 것은 없습니다. 잠시 후 다시 시도해 주세요.
      <BaseButton weight="outline" @click="recalc">다시 시도</BaseButton>
    </BaseBanner>

    <p v-if="!cycle" class="pf-empty">작형을 선택하면 손익을 볼 수 있습니다.</p>
    <p v-else-if="loading && !data" class="pf-empty" aria-busy="true">불러오는 중입니다.</p>

    <template v-if="data">
      <BaseBanner v-if="data.data_notice" tone="info">{{ data.data_notice.message }}</BaseBanner>

      <section v-if="!noData" class="pf-sec" aria-label="손익 요약">
        <h2>손익 요약 ({{ basisLabel(data.basis) }})</h2>
        <ul class="pf-cards">
          <li class="pf-card">
            <span class="pf-label">총매출</span>
            <strong class="pf-value">{{ formatMoney(data.total_sales_amount) }}</strong>
          </li>
          <li class="pf-card">
            <span class="pf-label">총비용</span>
            <strong class="pf-value">{{ formatMoney(data.total_cost_amount) }}</strong>
            <span class="pf-sub">운영비 보전형 보조금 차감 후</span>
          </li>
          <li class="pf-card">
            <span class="pf-label">순이익</span>
            <strong class="pf-value" :class="{ 'pf-neg': data.net_profit_amount < 0 }">{{ formatMoney(data.net_profit_amount) }}</strong>
            <span v-if="data.profit_rate_pct !== null" class="pf-sub">수익률 {{ formatPct(data.profit_rate_pct) }}</span>
            <span v-else class="pf-sub">수익률 계산 불가: 매출 없음</span>
          </li>
          <li class="pf-card">
            <span class="pf-label">확정도</span>
            <strong class="pf-value">
              <span class="pf-badge" :class="`pf-badge--${data.confirmation_status.toLowerCase()}`">{{ confirmationText(data.confirmation_status, data.confirmation_label) }}</span>
            </strong>
            <span class="pf-sub">정산 확정 {{ formatNumber(data.settled_sales_count) }}건 / 판매 {{ formatNumber(data.sales_count) }}건</span>
          </li>
        </ul>
      </section>

      <div class="pf-grid">
        <section class="pf-sec" aria-label="보조금 반영">
          <h2>보조금 반영</h2>
          <p v-if="subsidies.length === 0" class="pf-hint">반영된 보조금이 없습니다.</p>
          <ul v-else class="pf-rows">
            <li v-for="r in subsidies" :key="r.key">
              <span class="pf-label">{{ r.label }}</span>
              <strong>{{ formatMoney(r.amount) }}</strong>
              <span class="pf-sub">{{ r.note }}</span>
            </li>
          </ul>
        </section>

        <section class="pf-sec" aria-label="손익분기">
          <h2>손익분기</h2>
          <p class="pf-hint">확정된 판매만 사용합니다. ({{ basisLabel(data.basis) }})</p>
          <ul v-if="hasBreakeven" class="pf-rows">
            <li v-if="data.breakeven_qty_kg !== null"><span class="pf-label">손익분기 수량</span><strong>{{ formatNumber(data.breakeven_qty_kg) }} kg</strong></li>
            <li v-if="data.breakeven_price_per_kg !== null"><span class="pf-label">손익분기 단가</span><strong>{{ formatNumber(data.breakeven_price_per_kg) }} 원/kg</strong></li>
            <li v-if="data.realized_unit_price !== null"><span class="pf-label">실현 단가</span><strong>{{ formatNumber(data.realized_unit_price) }} 원/kg</strong></li>
          </ul>
          <p v-if="data.breakeven_unavailable_message" class="pf-reason">{{ data.breakeven_unavailable_message }}</p>
        </section>

        <section v-if="target" class="pf-sec" aria-label="목표 대비">
          <h2>목표 대비</h2>
          <p v-if="!targetSet" class="pf-reason">{{ target.message ?? '목표 미설정' }}</p>
          <template v-else>
            <ul class="pf-rows">
              <template v-if="target.harvest.target_qty_kg !== null">
                <li><span class="pf-label">목표 수확량</span><strong>{{ formatNumber(target.harvest.target_qty_kg) }} kg</strong></li>
                <li><span class="pf-label">실적 수확량</span><strong>{{ formatNumber(target.harvest.actual_qty_kg ?? 0) }} kg</strong></li>
                <li><span class="pf-label">수확량 편차</span><strong>{{ gapText(target.harvest.gap_qty_kg, target.harvest.gap_pct, 'kg') }}</strong></li>
              </template>
              <li v-else><span class="pf-label">수확량 목표</span><strong>목표 미설정</strong></li>
              <template v-if="target.profit.target_amount !== null">
                <li><span class="pf-label">목표 수익</span><strong>{{ formatMoney(target.profit.target_amount) }}</strong></li>
                <li><span class="pf-label">실적 순이익</span><strong>{{ formatMoney(target.profit.actual_amount ?? 0) }}</strong></li>
                <li><span class="pf-label">수익 편차</span><strong>{{ gapText(target.profit.gap_amount, target.profit.gap_pct, '원') }}</strong></li>
              </template>
              <li v-else><span class="pf-label">수익 목표</span><strong>목표 미설정</strong></li>
            </ul>
          </template>
        </section>

        <section v-if="cmp" class="pf-sec" aria-label="기준 비교">
          <h2>기준 비교</h2>
          <p class="pf-hint">같은 작형을 현금 기준과 관리 기준으로 계산한 차이입니다.</p>
          <ul class="pf-rows">
            <li>
              <span class="pf-label">{{ cmp.cost_difference_amount >= 0 ? '관리 기준 비용 증가' : '관리 기준 비용 감소' }}</span>
              <strong>{{ formatMoney(Math.abs(cmp.cost_difference_amount)) }}</strong>
            </li>
            <li>
              <span class="pf-label">{{ cmp.net_profit_difference_amount >= 0 ? '관리 기준 순이익 감소' : '관리 기준 순이익 증가' }}</span>
              <strong>{{ formatMoney(Math.abs(cmp.net_profit_difference_amount)) }}</strong>
            </li>
          </ul>
        </section>

        <section class="pf-sec" aria-label="정산·수금">
          <h2>정산·수금</h2>
          <ul class="pf-rows">
            <li><span class="pf-label">정산금액</span><strong>{{ formatMoney(data.settled_amount) }}</strong></li>
            <li><span class="pf-label">수금액</span><strong>{{ formatMoney(data.received_amount) }}</strong></li>
            <li><span class="pf-label">미수금</span><strong>{{ formatMoney(data.outstanding_amount) }}</strong></li>
          </ul>
        </section>

        <section class="pf-sec pf-ext" aria-label="손실 요인(MVP-Extended 기능)">
          <h2>손실 요인 (MVP-Extended 기능)</h2>
          <p class="pf-hint">저장·재해 손실은 Extended 단계에서 활성화됩니다. 손실 요인은 참고용이며 순이익에서 다시 차감하지 않습니다.</p>
          <ul v-if="data.loss_factors.length > 0" class="pf-rows">
            <li v-for="(l, i) in data.loss_factors" :key="i">
              <span class="pf-label">{{ l.label }}</span>
              <strong v-if="l.unavailable">산출 불가</strong>
              <strong v-else-if="l.amount !== null">{{ lossValue(l) }}</strong>
              <span v-if="l.note" class="pf-note">{{ l.note }}</span>
            </li>
          </ul>
          <div class="pf-actions">
            <BaseButton weight="outline" disabled>저장 손실 보기</BaseButton>
            <!-- WO-428: SCR-DISASTER-01 of the selected cycle when the user may view disasters; else visible, disabled, with the reason -->
            <RouterLink v-if="access.can('DISASTER_VIEW')" class="btn btn--outline btn--neutral btn--md" :to="{ path: '/disaster', query: { crop_cycle_id: cycle } }">재해 손실 보기</RouterLink>
            <BaseButton v-else weight="outline" disabled title="재해 화면을 볼 권한이 없습니다">재해 손실 보기</BaseButton>
          </div>
        </section>
      </div>
    </template>
  </div>
</template>
