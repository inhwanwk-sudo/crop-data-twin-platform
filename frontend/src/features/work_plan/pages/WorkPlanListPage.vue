<script setup lang="ts">
// @trace FR-PLAN-01 FR-PLAN-02 FR-PLAN-03 FR-PLAN-04 FR-PLAN-05
// SCR-PLAN-01 작업계획 목록/캘린더 (PC, DOM-04). Spec: screen design Core v1.33 + API Core v1.26 section 4, ADR-0115 pattern:
// KPI cards on top, labelled filter, 좌(목록 또는 캘린더)·우(상세 패널). Every action of a plan lives in the detail panel
// (작업 완료 기록, 일정 변경, 담당 바꾸기, 계획 취소), none in the rows. No permission = hidden; not possible in this state =
// visible but disabled with the reason (ADR-0057/0061). The server is the final judge of every rule. No price/payment/profit
// data exists on this screen.
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { cancelPlan, getKpi, listCycles, listHistory, listPlans } from '../api'
import KpiCards from '../components/KpiCards.vue'
import PlanCalendar from '../components/PlanCalendar.vue'
import PlanHistory from '../components/PlanHistory.vue'
import ReasonForm from '../components/ReasonForm.vue'
import { describeError } from '../errors'
import { takeFlash } from '../flash'
import { assigneeText, candidateLabel, loadAssignments, nameBook } from '../lookups'
import {
  STATUS_FILTER,
  formatNumber,
  gridRange,
  isOverdue,
  planActions,
  quantityText,
  shiftMonth,
  statusLabel,
  todayKst,
} from '../rules'
import type { Candidate, CycleOption, HistoryRecord, KpiRecord, PlanRecord } from '../types'
import '../work_plan.css'

const access = useAccessStore()
const route = useRoute()
const today = todayKst()
const start = { year: Number(today.slice(0, 4)), month: Number(today.slice(5, 7)) }

const cycles = ref<CycleOption[]>([])
const plans = ref<PlanRecord[]>([])
const assignments = ref<Candidate[]>([])
const kpi = ref<KpiRecord | null>(null)
const kpiError = ref('')
const kpiLoading = ref(false)
const history = ref<HistoryRecord[]>([])
const historyError = ref('')
const historyLoading = ref(false)
const loading = ref(true)
const loadError = ref('')
const status = ref(takeFlash())
const view = ref<'list' | 'calendar'>('list')
const month = reactive({ ...start })
const selectedId = ref<string | null>(null)
const sub = ref<null | 'cancel'>(null)
const busy = ref(false)
const subBanner = ref('')
const reasonError = ref('')
const panelRef = ref<HTMLElement | null>(null)

const queryCycle = typeof route.query.crop_cycle_id === 'string' ? route.query.crop_cycle_id : ''
const filter = reactive({ cycle: queryCycle, assignee: '', from: '', to: '', status: '' })
const applied = reactive({ cycle: queryCycle, assignee: '', from: '', to: '', status: '' })

// ---- permissions (UI convenience; the API enforces) -----------------------------------------------------------
const perms = computed(() => ({
  view: access.can('WORK_PLAN_VIEW'),
  create: access.can('WORK_PLAN_CREATE'),
  update: access.can('WORK_PLAN_UPDATE'),
  reassign: access.can('WORK_PLAN_REASSIGN'),
  logCreate: access.can('WORK_LOG_CREATE'),
}))
const showCost = computed(() => perms.value.create)

// ---- derived --------------------------------------------------------------------------------------------------
const book = computed(() => nameBook(assignments.value))
const nameOf = (id: string | null) => assigneeText(book.value, id)
const assigneeOptions = computed(() => {
  const all = [...book.value.values()]
  if (!applied.cycle && !filter.cycle) return all
  const cyc = filter.cycle || applied.cycle
  const ids = new Set(assignments.value.filter((a) => a.crop_cycle_id === cyc).map((a) => a.app_user_id))
  return all.filter((a) => ids.has(a.app_user_id))
})
const selected = computed(() => plans.value.find((p) => p.work_plan_id === selectedId.value) ?? null)
const actions = computed(() => (selected.value ? planActions(selected.value, perms.value) : null))
/** Distinct reasons of the disabled actions, shown once under the buttons (also as the button title). */
const disabledReasons = computed(() => {
  const a = actions.value
  if (!a) return []
  return [...new Set(Object.values(a).filter((s) => s.visible && !s.enabled && s.reason).map((s) => s.reason))]
})
const registerLink = computed(() => (applied.cycle ? `/work-plans/new?crop_cycle_id=${encodeURIComponent(applied.cycle)}` : '/work-plans/new'))
const isDelayedRow = (p: PlanRecord) => p.status === 'DELAYED' || isOverdue(p, today)
const statusText = (p: PlanRecord) => (p.status === 'PLANNED' && isOverdue(p, today) ? '예정 (기한 경과)' : statusLabel(p.status))

// ---- loading --------------------------------------------------------------------------------------------------
let loadToken = 0
async function loadPlans() {
  const farm = access.activeFarmId
  if (!farm) return
  const mine = ++loadToken
  loading.value = true
  loadError.value = ''
  const range = applied.from || applied.to ? { from: applied.from, to: applied.to } : view.value === 'calendar' ? gridRange(month.year, month.month) : { from: '', to: '' }
  try {
    const list = await listPlans({ farmBusinessId: farm, cropCycleId: applied.cycle, assigneeId: applied.assignee, from: range.from, to: range.to, status: applied.status })
    if (mine !== loadToken) return
    plans.value = list
    if (selectedId.value && !list.some((p) => p.work_plan_id === selectedId.value)) closePanel()
    const ids = new Set(list.map((p) => p.crop_cycle_id))
    if (applied.cycle) ids.add(applied.cycle)
    const more = await loadAssignments(cycles.value, ids)
    if (mine === loadToken) assignments.value = more
  } catch (e) {
    if (mine === loadToken) loadError.value = describeError(e, []).banner
  } finally {
    if (mine === loadToken) loading.value = false
  }
}

let kpiToken = 0
async function loadKpi() {
  const farm = access.activeFarmId
  const mine = ++kpiToken
  kpiError.value = ''
  if (!farm || !applied.cycle) {
    kpi.value = null
    return
  }
  kpiLoading.value = true
  try {
    const k = await getKpi(applied.cycle, farm)
    if (mine === kpiToken) kpi.value = k
  } catch (e) {
    if (mine === kpiToken) {
      kpi.value = null
      kpiError.value = describeError(e, []).banner
    }
  } finally {
    if (mine === kpiToken) kpiLoading.value = false
  }
}

async function loadHistory(planId: string) {
  const farm = access.activeFarmId
  if (!farm) return
  historyLoading.value = true
  historyError.value = ''
  try {
    history.value = await listHistory(planId, farm)
  } catch (e) {
    history.value = []
    historyError.value = describeError(e, []).banner
  } finally {
    historyLoading.value = false
  }
}

async function init() {
  const farm = access.activeFarmId
  if (!farm) return
  if (access.can('CROP_CYCLE_VIEW')) {
    try {
      cycles.value = await listCycles(farm)
    } catch {
      cycles.value = [] // the cycle filter stays empty; plans of the whole account are still listed
    }
  }
  await Promise.all([loadPlans(), loadKpi()])
}
watch(
  () => access.activeFarmId,
  () => {
    closePanel()
    void init()
  },
  { immediate: true },
)
watch([view, () => month.year, () => month.month], () => {
  if (view.value === 'calendar' && !applied.from && !applied.to) void loadPlans()
})

// ---- interaction ----------------------------------------------------------------------------------------------
function closePanel() {
  selectedId.value = null
  sub.value = null
  history.value = []
}
async function focusHeading() {
  await nextTick()
  panelRef.value?.querySelector<HTMLElement>('[data-panel-heading]')?.focus()
}
function applyFilter() {
  Object.assign(applied, filter)
  status.value = ''
  closePanel()
  void Promise.all([loadPlans(), loadKpi()])
}
function resetFilter() {
  Object.assign(filter, { cycle: '', assignee: '', from: '', to: '', status: '' })
  applyFilter()
}
function select(id: string) {
  status.value = ''
  sub.value = null
  subBanner.value = ''
  reasonError.value = ''
  selectedId.value = id
  void loadHistory(id)
  void focusHeading()
}
function shift(delta: number) {
  const n = shiftMonth(month.year, month.month, delta)
  month.year = n.year
  month.month = n.month
}
function toToday() {
  month.year = start.year
  month.month = start.month
}
function toggleCancel() {
  sub.value = sub.value === 'cancel' ? null : 'cancel'
  subBanner.value = ''
  reasonError.value = ''
}
async function confirmCancel(reason: string) {
  if (!selected.value) return
  busy.value = true
  subBanner.value = ''
  reasonError.value = ''
  try {
    await cancelPlan(selected.value.work_plan_id, reason)
    status.value = '계획을 취소했습니다.'
    sub.value = null
    closePanel()
    await Promise.all([loadPlans(), loadKpi()])
  } catch (e) {
    const v = describeError(e, ['reason'])
    reasonError.value = v.fields.reason ?? ''
    subBanner.value = v.banner
  } finally {
    busy.value = false
  }
}
const editLink = (p: PlanRecord) => `/work-plans/${p.work_plan_id}/edit?crop_cycle_id=${encodeURIComponent(p.crop_cycle_id)}`
const reassignLink = (p: PlanRecord) => `/work-plans/${p.work_plan_id}/reassign?crop_cycle_id=${encodeURIComponent(p.crop_cycle_id)}`
// SCR-WORK-M-01 route of the mobile work log (PD-35, owned by WO-223): the plan is preselected through ?plan_id=.
const logLink = (p: PlanRecord) => `/m/work/new?plan_id=${p.work_plan_id}`
</script>

<template>
  <div class="wp-page">
    <h1>작업계획</h1>
    <p class="wp-lead">작형의 작업계획을 목록·캘린더로 보고, 실적 기록으로 넘깁니다. 완료율·지연율은 참고 지표입니다.</p>
    <p v-if="status" class="wp-status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <KpiCards label="계획 대비 실적" :kpi="kpi" :needs-cycle="!applied.cycle" :loading="kpiLoading" :error="kpiError" />

    <form class="wp-filter" aria-label="작업계획 조회 조건" @submit.prevent="applyFilter">
      <div class="form-field">
        <label class="form-label" for="wp-f-cycle">작형</label>
        <select id="wp-f-cycle" v-model="filter.cycle" class="form-control">
          <option value="">전체 작형</option>
          <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="wp-f-assignee">담당자</label>
        <select id="wp-f-assignee" v-model="filter.assignee" class="form-control">
          <option value="">전체 담당자</option>
          <option v-for="a in assigneeOptions" :key="a.app_user_id" :value="a.app_user_id">{{ candidateLabel(a) }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="wp-f-from">기간 시작</label>
        <input id="wp-f-from" v-model="filter.from" type="date" class="form-control" />
      </div>
      <div class="form-field">
        <label class="form-label" for="wp-f-to">기간 종료</label>
        <input id="wp-f-to" v-model="filter.to" type="date" class="form-control" />
      </div>
      <div class="form-field">
        <label class="form-label" for="wp-f-status">상태</label>
        <select id="wp-f-status" v-model="filter.status" class="form-control">
          <option v-for="[v, l] in STATUS_FILTER" :key="v" :value="v">{{ l }}</option>
        </select>
      </div>
      <div class="wp-actions">
        <BaseButton type="submit">조회</BaseButton>
        <BaseButton weight="outline" @click="resetFilter">초기화</BaseButton>
      </div>
    </form>

    <div class="wp-split">
      <div class="wp-main">
        <div class="wp-bar">
          <div class="wp-actions" role="group" aria-label="보기 방식">
            <button type="button" class="btn btn--md btn--neutral" :class="view === 'list' ? 'btn--filled' : 'btn--outline'" :aria-pressed="view === 'list' ? 'true' : 'false'" @click="view = 'list'">목록</button>
            <button type="button" class="btn btn--md btn--neutral" :class="view === 'calendar' ? 'btn--filled' : 'btn--outline'" :aria-pressed="view === 'calendar' ? 'true' : 'false'" @click="view = 'calendar'">캘린더</button>
          </div>
          <span class="wp-hint">{{ plans.length }}건</span>
          <BaseButton v-if="perms.create" :to="registerLink">계획 등록</BaseButton>
        </div>

        <PlanCalendar
          v-if="view === 'calendar'"
          :year="month.year"
          :month="month.month"
          :plans="plans"
          :today="today"
          :selected-id="selectedId"
          :loading="loading"
          @select="select"
          @shift="shift"
          @today="toToday"
        />

        <section v-else class="wp-list" aria-label="작업계획 목록">
          <p v-if="loading" class="wp-empty" aria-busy="true">불러오는 중입니다.</p>
          <p v-else-if="plans.length === 0 && !loadError" class="wp-empty">
            이 작형에 작업계획이 없습니다.
            <BaseButton v-if="perms.create" :to="registerLink" weight="outline">계획 등록</BaseButton>
          </p>
          <table v-else-if="plans.length > 0" class="wp-table">
            <thead>
              <tr>
                <th scope="col">예정일</th>
                <th scope="col">작업</th>
                <th scope="col">작형</th>
                <th scope="col">담당자</th>
                <th scope="col" class="num">목표작업량</th>
                <th v-if="showCost" scope="col" class="num">예상비용</th>
                <th scope="col">상태</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="p in plans" :key="p.work_plan_id" :class="{ 'is-selected': p.work_plan_id === selectedId, 'is-delayed': isDelayedRow(p), 'is-cancelled': p.status === 'CANCELLED' }">
                <td data-label="예정일">{{ p.planned_date }}</td>
                <td data-label="작업">
                  <button type="button" class="wp-link" :aria-current="p.work_plan_id === selectedId ? 'true' : undefined" @click="select(p.work_plan_id)">{{ p.work_name ?? p.work_code }}</button>
                </td>
                <td data-label="작형">{{ p.crop_cycle_id }}</td>
                <td data-label="담당자">{{ nameOf(p.assignee_id) }}</td>
                <td data-label="목표작업량" class="num">{{ quantityText(p) }}</td>
                <td v-if="showCost" data-label="예상비용" class="num">{{ p.expected_cost_amount === undefined ? '-' : formatNumber(p.expected_cost_amount) }}</td>
                <td data-label="상태">
                  <span class="wp-badge" :class="{ 'wp-badge--warn': isDelayedRow(p), 'wp-badge--done': p.status === 'COMPLETED' }">{{ statusText(p) }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </section>
      </div>

      <section v-if="selected && actions" ref="panelRef" class="wp-panel" aria-label="작업계획 상세">
        <h2 tabindex="-1" data-panel-heading>{{ selected.work_name ?? selected.work_code }}</h2>
        <dl class="wp-dl">
          <dt>예정일</dt>
          <dd>{{ selected.planned_date }}</dd>
          <dt>작형</dt>
          <dd>{{ selected.crop_cycle_id }}</dd>
          <dt>담당자</dt>
          <dd>{{ nameOf(selected.assignee_id) }}</dd>
          <dt>목표작업량</dt>
          <dd>{{ quantityText(selected) }}</dd>
          <template v-if="showCost && selected.expected_cost_amount !== undefined">
            <dt>예상비용</dt>
            <dd>{{ formatNumber(selected.expected_cost_amount) }}</dd>
          </template>
          <dt>상태</dt>
          <dd>{{ statusLabel(selected.status) }}</dd>
        </dl>

        <div class="wp-actions">
          <template v-if="actions.logRecord.visible">
            <BaseButton v-if="actions.logRecord.enabled" :to="logLink(selected)">작업 완료 기록</BaseButton>
            <BaseButton v-else :disabled="true" :title="actions.logRecord.reason">작업 완료 기록</BaseButton>
          </template>
          <template v-if="actions.edit.visible">
            <BaseButton v-if="actions.edit.enabled" weight="outline" :to="editLink(selected)">일정 변경</BaseButton>
            <BaseButton v-else weight="outline" :disabled="true" :title="actions.edit.reason">일정 변경</BaseButton>
          </template>
          <template v-if="actions.reassign.visible">
            <BaseButton v-if="actions.reassign.enabled" weight="outline" :to="reassignLink(selected)">담당 바꾸기</BaseButton>
            <BaseButton v-else weight="outline" :disabled="true" :title="actions.reassign.reason">담당 바꾸기</BaseButton>
          </template>
          <BaseButton
            v-if="actions.cancel.visible"
            weight="outline"
            intent="danger"
            :disabled="!actions.cancel.enabled"
            :title="actions.cancel.reason || undefined"
            :aria-expanded="actions.cancel.enabled ? (sub === 'cancel' ? 'true' : 'false') : undefined"
            @click="toggleCancel"
          >
            계획 취소
          </BaseButton>
        </div>
        <p v-for="r in disabledReasons" :key="r" class="wp-hint">{{ r }}</p>

        <ReasonForm
          v-if="sub === 'cancel'"
          :key="`cancel-${selected.work_plan_id}`"
          id="wp-cancel-reason"
          label="취소 사유"
          confirm-label="계획 취소 확정"
          note="계획 취소는 삭제가 아닙니다. 사유가 기록되고 기본 목록에서 숨겨지며, 상태 '취소'로 다시 볼 수 있습니다. 실적(작업일지)이 있는 계획은 취소할 수 없습니다."
          :busy="busy"
          :error="subBanner"
          :reason-error="reasonError"
          @confirm="confirmCancel"
          @back="toggleCancel"
        />

        <PlanHistory :items="history" :loading="historyLoading" :error="historyError" :name-of="nameOf" />
      </section>
    </div>
  </div>
</template>
