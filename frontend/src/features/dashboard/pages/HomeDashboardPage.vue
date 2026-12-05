<script setup lang="ts">
// @trace FR-PROFIT-03 FR-PROFIT-05 FR-SALE-04 FR-SETTLE-01 FR-AUTH-04 FR-AUTH-22
// SCR-HOME-PC-01 관리자 홈 대시보드 (PC, 공통). Spec: screen design Core v1.33 + API Core v1.26 (GET /dashboard/metrics, GET /approvals/pending, ADR-0063).
// Role-differentiated (FR-PROFIT-05), not the same page with widgets hidden: the server shapes the body by role and this page draws exactly what it got
// (a key that is absent is a widget the role does not hold): 대표 = 손익·정산·미수금 + 작업 + 승인 대기, 관리자 = 비용 + 작업, 판매·회계 담당 = 손익·정산 + 승인.
// Roll-up per 필지 / 작물 / 농장 (FR-PROFIT-03) and season year. Figures are the server's, never recomputed here. FIELD_WORKER (and other holders of no PROFIT_VIEW)
// get the money-free work view of GET /dashboard/worker: no metrics, profit or approvals request is made and no money key is read.
// Approval items open the screen that handles them; a screen that another work order has not built yet is shown disabled with the reason.
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { isApiError } from '@/api'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { basisLabel, BASES, confirmationText, formatKst, formatMoney, formatNumber, formatPct } from '@/features/profit/rules'
import { useAccessStore } from '@/shell/access'
import { getMetrics, getPending, getWorker } from '../api'
import { approvalTarget, barWidth, kstYear, widgetsFor, yearOptions } from '../rules'
import type { Group, Metrics, PendingItem, WorkerView } from '../types'
import '../dashboard.css'

const access = useAccessStore()
const router = useRouter()
const farm = computed(() => access.activeFarmId ?? '')
const moneyView = computed(() => access.can('PROFIT_VIEW'))
const workerView = computed(() => !moneyView.value && access.can('WORK_LOG_VIEW'))

const thisYear = kstYear(new Date())
const years = yearOptions(thisYear)
const year = ref(thisYear)
const scope = ref('farm_business')
const basis = ref('CASH')

const metrics = ref<Metrics | null>(null)
const worker = ref<WorkerView | null>(null)
const loading = ref(false)
const loadError = ref(false)
const offline = ref(false)
const fetchedAt = ref('')

const pending = ref<PendingItem[]>([])
const pendingLoaded = ref(false)
const pendingError = ref(false)

const widgets = computed(() => widgetsFor(metrics.value?.views ?? []))
const showApprovals = computed(() => widgets.value.approvals || pending.value.length > 0 || pendingError.value)

let token = 0
async function load() {
  if (!farm.value) return
  const mine = ++token
  loading.value = true
  loadError.value = false
  try {
    if (moneyView.value) {
      const m = await getMetrics(farm.value, scope.value, year.value, basis.value)
      if (mine !== token) return
      metrics.value = m
    } else if (workerView.value) {
      const w = await getWorker(farm.value, year.value)
      if (mine !== token) return
      worker.value = w
    }
    offline.value = false
    fetchedAt.value = formatKst(new Date().toISOString())
  } catch (e) {
    if (mine !== token) return
    if (isApiError(e) && e.status === 0 && (metrics.value || worker.value)) {
      offline.value = true // the last answer stays on screen, read only
    } else {
      metrics.value = null
      worker.value = null
      loadError.value = true
    }
  } finally {
    if (mine === token) loading.value = false
  }
}
async function loadPending() {
  pendingError.value = false
  if (!farm.value || !access.can('SALES_VIEW') || !moneyView.value) return
  try {
    pending.value = (await getPending(farm.value)).items
    pendingLoaded.value = true
  } catch {
    pendingError.value = true
  }
}
watch([farm, scope, year, basis], () => void load(), { immediate: true })
watch(farm, () => void loadPending(), { immediate: true })

function onOnline() {
  void load()
}
window.addEventListener('online', onOnline)
onBeforeUnmount(() => window.removeEventListener('online', onOnline))

function routeFor(prefix: string): string | null {
  return router.getRoutes().find((r) => r.meta.screenPrefix === prefix)?.path ?? null
}
interface ApprovalView {
  item: PendingItem
  to: { path: string; query: Record<string, string> } | null
  missing: string
}
const approvalViews = computed<ApprovalView[]>(() =>
  pending.value.map((item) => {
    const t = approvalTarget(item)
    const path = t ? routeFor(t.prefix) : null
    return { item, to: t && path ? { path, query: t.query } : null, missing: t ? `${t.screen}은 아직 제공되지 않습니다.` : '이 승인 항목의 화면은 아직 제공되지 않습니다.' }
  }),
)
const firstHref = computed(() => {
  const to = approvalViews.value.find((a) => a.to !== null)?.to
  if (!to) return null
  const q = new URLSearchParams(to.query).toString()
  return q ? `${to.path}?${q}` : to.path
})

const maxNet = computed(() => Math.max(1, ...(metrics.value?.groups ?? []).map((g) => Math.abs(g.net_profit_amount ?? 0))))
const groupName = (g: Group) => g.name ?? '농장 전체'
const money = (v: number | null) => (v === null ? '-' : formatMoney(v))
const plain = (v: number | null) => (v === null ? '-' : formatNumber(v))
const t = computed(() => metrics.value?.totals ?? null)
</script>

<template>
  <div v-if="farm" :key="farm" class="dh-page">
    <h1>홈 대시보드</h1>
    <p v-if="moneyView" class="dh-lead">손익·작업 현황 요약과 승인 대기 항목을 보고 해당 업무로 바로 이동합니다. 모든 수치는 서버가 계산한 값입니다.</p>
    <p v-else class="dh-lead">오늘 할 일과 내 작업 기록을 확인합니다.</p>

    <form v-if="moneyView" class="dh-filter" aria-label="집계 조건" @submit.prevent="load">
      <div class="form-field">
        <label class="form-label" for="dh-year">재배연도</label>
        <select id="dh-year" v-model.number="year" class="form-control">
          <option v-for="y in years" :key="y" :value="y">{{ y }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="dh-scope">집계 단위</label>
        <select id="dh-scope" v-model="scope" class="form-control">
          <option value="farm_business">농장 전체</option>
          <option value="field">필지별</option>
          <option value="crop">작물별</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="dh-basis">손익 기준</label>
        <select id="dh-basis" v-model="basis" class="form-control">
          <option v-for="b in BASES" :key="b" :value="b">{{ basisLabel(b) }}</option>
        </select>
      </div>
    </form>
    <p v-if="fetchedAt" class="dh-hint">조회 시각: {{ fetchedAt }}</p>

    <BaseBanner v-if="offline" tone="warning">
      연결이 끊겨 마지막 집계({{ fetchedAt }})를 읽기 전용으로 보여 줍니다. 연결되면 자동으로 다시 불러옵니다.
    </BaseBanner>
    <BaseBanner v-if="loadError" tone="danger">
      집계를 불러오지 못했습니다.
      <BaseButton weight="outline" @click="load">다시 시도</BaseButton>
    </BaseBanner>
    <p v-if="loading && !metrics && !worker && !loadError" class="dh-empty" aria-busy="true">불러오는 중입니다.</p>

    <!-- money views: PROFIT_VIEW holders -->
    <template v-if="metrics && t">
      <div v-if="widgets.approvals || pending.length > 0" class="dh-primary">
        <BaseButton v-if="firstHref && pending.length > 0" :to="firstHref">승인 대기 {{ pending.length }}건 보기</BaseButton>
        <BaseButton v-else-if="pending.length > 0" disabled>승인 대기 {{ pending.length }}건 보기</BaseButton>
      </div>

      <section v-if="widgets.finance || widgets.cost" class="dh-sec" aria-label="집계 요약">
        <h2>집계 요약 ({{ metrics.period }}년 · {{ metrics.cycle_count }}개 작형)</h2>
        <ul class="dh-cards">
          <template v-if="widgets.finance">
            <li class="dh-card"><span class="dh-label">총매출</span><strong class="dh-value">{{ money(t.total_sales_amount) }}</strong></li>
            <li class="dh-card"><span class="dh-label">총비용</span><strong class="dh-value">{{ money(t.total_cost_amount) }}</strong></li>
            <li class="dh-card">
              <span class="dh-label">순이익</span>
              <strong class="dh-value" :class="{ 'dh-neg': (t.net_profit_amount ?? 0) < 0 }">{{ money(t.net_profit_amount) }}</strong>
              <span v-if="t.profit_rate_pct !== null" class="dh-sub">수익률 {{ formatPct(t.profit_rate_pct) }}</span>
              <span v-else class="dh-sub">수익률 계산 불가: 매출 없음</span>
            </li>
            <li class="dh-card">
              <span class="dh-label">확정도</span>
              <strong class="dh-value"><span class="dh-badge">{{ confirmationText(t.confirmation_status ?? '', t.confirmation_label ?? '') }}</span></strong>
            </li>
            <li class="dh-card"><span class="dh-label">정산금액</span><strong class="dh-value">{{ money(t.settled_amount) }}</strong></li>
            <li class="dh-card"><span class="dh-label">수금액</span><strong class="dh-value">{{ money(t.received_amount) }}</strong></li>
            <li class="dh-card"><span class="dh-label">미수금</span><strong class="dh-value">{{ money(t.outstanding_amount) }}</strong></li>
          </template>
          <li v-else class="dh-card"><span class="dh-label">총비용</span><strong class="dh-value">{{ money(t.total_cost_amount) }}</strong></li>
        </ul>
      </section>

      <section v-if="widgets.operations && metrics.operations" class="dh-sec" aria-label="작업 현황">
        <h2>작업 현황</h2>
        <ul class="dh-cards">
          <li class="dh-card"><span class="dh-label">오늘 할 일</span><strong class="dh-value">{{ formatNumber(metrics.operations.today_plan_count) }}건</strong></li>
          <li class="dh-card"><span class="dh-label">지연 계획</span><strong class="dh-value">{{ formatNumber(metrics.operations.delayed_plan_count) }}건</strong></li>
          <li class="dh-card"><span class="dh-label">진행 중 계획</span><strong class="dh-value">{{ formatNumber(metrics.operations.open_plan_count) }}건</strong></li>
          <li class="dh-card"><span class="dh-label">작업일지</span><strong class="dh-value">{{ formatNumber(metrics.operations.work_log_count) }}건</strong></li>
        </ul>
      </section>

      <section v-if="showApprovals" class="dh-sec" aria-label="승인 대기">
        <h2>승인 대기</h2>
        <BaseBanner v-if="pendingError" tone="danger">
          승인 대기 목록을 불러오지 못했습니다.
          <BaseButton weight="outline" @click="loadPending">다시 시도</BaseButton>
        </BaseBanner>
        <p v-else-if="pending.length === 0" class="dh-hint">승인 대기 항목이 없습니다.</p>
        <ul v-else class="dh-list">
          <li v-for="a in approvalViews" :key="a.item.type + a.item.target_id">
            <RouterLink v-if="a.to" :to="a.to">{{ a.item.title }}</RouterLink>
            <template v-else>
              <span>{{ a.item.title }}</span>
              <span class="dh-hint">{{ a.missing }}</span>
            </template>
          </li>
        </ul>
      </section>

      <section v-if="widgets.finance" class="dh-sec" aria-label="손익 차트">
        <h2>손익 차트 (순이익)</h2>
        <ul class="dh-bars">
          <li v-for="g in metrics.groups" :key="g.group_key">
            <span>{{ groupName(g) }}</span>
            <span class="dh-bar" :class="{ 'dh-bar--neg': (g.net_profit_amount ?? 0) < 0 }" :style="{ width: `${barWidth(g.net_profit_amount ?? 0, maxNet)}%` }" aria-hidden="true" />
            <span>{{ money(g.net_profit_amount) }}</span>
          </li>
        </ul>
        <div class="dh-actions"><BaseButton weight="outline" to="/profit">손익 상세 보기</BaseButton></div>
      </section>

      <section class="dh-sec" aria-label="집계 표">
        <h2>집계 표 ({{ scope === 'field' ? '필지별' : scope === 'crop' ? '작물별' : '농장 전체' }})</h2>
        <div class="dh-scroll" role="group" aria-label="집계 표 가로 스크롤 영역" tabindex="0">
          <table class="dh-table">
            <thead>
              <tr>
                <th scope="col">구분</th>
                <th scope="col" class="num">작형 수</th>
                <th v-if="widgets.finance || widgets.cost" scope="col" class="num">총비용</th>
                <template v-if="widgets.finance">
                  <th scope="col" class="num">총매출</th>
                  <th scope="col" class="num">순이익</th>
                  <th scope="col" class="num">수익률</th>
                  <th scope="col">확정도</th>
                </template>
                <template v-if="widgets.operations">
                  <th scope="col" class="num">계획</th>
                  <th scope="col" class="num">완료</th>
                  <th scope="col" class="num">지연</th>
                  <th scope="col" class="num">작업일지</th>
                </template>
              </tr>
            </thead>
            <tbody>
              <tr v-for="g in metrics.groups" :key="g.group_key">
                <th scope="row">{{ groupName(g) }}</th>
                <td class="num">{{ formatNumber(g.cycle_count) }}</td>
                <td v-if="widgets.finance || widgets.cost" class="num">{{ plain(g.total_cost_amount) }}</td>
                <template v-if="widgets.finance">
                  <td class="num">{{ plain(g.total_sales_amount) }}</td>
                  <td class="num">{{ plain(g.net_profit_amount) }}</td>
                  <td class="num">{{ g.profit_rate_pct === null ? '-' : formatPct(g.profit_rate_pct) }}</td>
                  <td>{{ confirmationText(g.confirmation_status ?? '', g.confirmation_label ?? '') }}</td>
                </template>
                <template v-if="widgets.operations">
                  <td class="num">{{ plain(g.plan_total_count) }}</td>
                  <td class="num">{{ plain(g.plan_completed_count) }}</td>
                  <td class="num">{{ plain(g.plan_delayed_count) }}</td>
                  <td class="num">{{ plain(g.work_log_count) }}</td>
                </template>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-if="metrics.groups.length === 0" class="dh-hint">집계할 작형이 없습니다.</p>
      </section>
    </template>

    <!-- work view: no money anywhere -->
    <template v-else-if="worker">
      <section class="dh-sec" aria-label="작업 요약">
        <h2>작업 요약</h2>
        <ul class="dh-cards">
          <li class="dh-card"><span class="dh-label">오늘 할 일</span><strong class="dh-value">{{ formatNumber(worker.today_plan_count) }}건</strong></li>
          <li class="dh-card"><span class="dh-label">내 작업일지</span><strong class="dh-value">{{ formatNumber(worker.my_work_log_count) }}건</strong></li>
          <li class="dh-card"><span class="dh-label">배정 작형</span><strong class="dh-value">{{ formatNumber(worker.cycles.length) }}개</strong></li>
        </ul>
      </section>
      <section class="dh-sec" aria-label="오늘 할 일">
        <h2>오늘 할 일</h2>
        <p v-if="worker.today_plans.length === 0" class="dh-hint">오늘 예정된 작업이 없습니다.</p>
        <ul v-else class="dh-list">
          <li v-for="p in worker.today_plans" :key="p.work_plan_id">
            <strong>{{ p.work_name ?? p.work_code ?? '작업' }}</strong>
            <span class="dh-hint">{{ p.crop_cycle_id }}<template v-if="p.target_quantity !== null"> · 목표 {{ formatNumber(p.target_quantity) }}{{ p.target_unit ? ` ${p.target_unit}` : '' }}</template></span>
          </li>
        </ul>
      </section>
      <section v-if="worker.plans.length > worker.today_plans.length" class="dh-sec" aria-label="예정된 작업">
        <h2>예정된 작업</h2>
        <ul class="dh-list">
          <li v-for="p in worker.plans.filter((x) => !worker!.today_plans.some((y) => y.work_plan_id === x.work_plan_id))" :key="p.work_plan_id">
            <strong>{{ p.work_name ?? p.work_code ?? '작업' }}</strong>
            <span class="dh-hint">{{ p.planned_date }}</span>
          </li>
        </ul>
      </section>
      <div v-if="access.can('WORK_PLAN_VIEW')" class="dh-actions"><BaseButton weight="outline" to="/m/home">모바일 홈(오늘 할 일)</BaseButton></div>
    </template>
  </div>
</template>
