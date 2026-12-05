<script setup lang="ts">
// @trace FR-COST-01 FR-COST-05 FR-COST-08 FR-COST-09 FR-MATERIAL-03 FR-LABOR-02 FR-LABOR-03 FR-EQUIP-02 FR-EQUIP-03 FR-AUTH-04
// SCR-COST-01 비용 현황 (PC, DOM-09). Spec: screen design Core v1.33 + API Core v1.26 section 9. One crop cycle: totals on both bases (server figures, the screen
// adds nothing), per-class table of the chosen basis, subsidies apart, one row per cost with a recognition-basis badge, detail panel with the row actions,
// the automatic summaries of material / labor / equipment (owners' components reused) and the equipment holding costs (FR-EQUIP-03).
// Reading = COST_VIEW; changing = COST_CREATE. FIELD_WORKER has neither access to this screen nor any amount. The server judges every rule.
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { BASIS_FORMULA, basisLabel } from '@/features/equipment/rules'
import type { SummaryRecord as EquipmentSummary } from '@/features/equipment/types'
import LaborCostSummary from '@/features/labor/components/LaborCostSummary.vue'
import type { SummaryRecord as LaborSummary } from '@/features/labor/types'
import CostSummaryView from '@/features/material/components/CostSummaryView.vue'
import type { CostSummary as MaterialSummary } from '@/features/material/types'
import { getEquipmentSummary, getHolding, getLaborSummary, getMaterialSummary, getSummary, listCosts, listCostCodes, listCycles, listEquipmentTypes } from '../api'
import CostDetailPanel from '../components/CostDetailPanel.vue'
import { describeError } from '../errors'
import { CATEGORY_ORDER, SUBSIDY_TYPES, categoryLabel, costItemOptions, formatNumber, kindLabel, kindOf, recognitionLabel, won, type CodeNode } from '../rules'
import type { CostRow, CostSummary, CycleOption, HoldingSummary } from '../types'
import '../cost.css'
import '@/features/labor/labor.css'
import '@/features/material/material.css'
import '@/features/equipment/equipment.css'

const access = useAccessStore()
const route = useRoute()
const router = useRouter()

const cycles = ref<CycleOption[]>([])
const codes = ref<CodeNode[]>([])
const eqTypes = ref<CodeNode[]>([])
const summary = ref<CostSummary | null>(null)
const rows = ref<CostRow[]>([])
const material = ref<MaterialSummary | null>(null)
const materialError = ref('')
const labor = ref<LaborSummary | null>(null)
const equipment = ref<EquipmentSummary | null>(null)
const equipmentError = ref('')
const holding = ref<HoldingSummary | null>(null)
const holdingError = ref('')
const loading = ref(false)
const loadError = ref('')
const status = ref('')
const basis = ref<'CASH' | 'MANAGEMENT'>('MANAGEMENT')
const selectedId = ref<string | null>(null)
const lockedMonths = reactive(new Set<string>())

const queryCycle = typeof route.query.crop_cycle_id === 'string' ? route.query.crop_cycle_id : ''
const filter = reactive({ cycle: queryCycle, date_from: '', date_to: '', cost_category: '', recognition_basis: '', include_cancelled: false })
const applied = reactive({ cycle: '', date_from: '', date_to: '', cost_category: '', recognition_basis: '', include_cancelled: false })
const hold = reactive({ equipment: '', from: '', to: '' })

const perms = computed(() => ({
  create: access.can('COST_CREATE'),
  cycles: access.can('CROP_CYCLE_VIEW'),
  master: access.can('CODE_MASTER_VIEW'),
  material: access.can('MATERIAL_VIEW'),
  labor: access.can('LABOR_VIEW'),
  equipment: access.can('EQUIPMENT_VIEW'),
}))
const items = computed(() => costItemOptions(codes.value))
const machines = computed(() => eqTypes.value.filter((d) => d.parent_detail_id !== null))
const selected = computed(() => rows.value.find((r) => r.cost_log_id === selectedId.value) ?? null)
const cycleIds = computed(() => cycles.value.map((c) => c.crop_cycle_id))
const registerTo = computed(() => ({ path: '/cost/new', query: applied.cycle ? { crop_cycle_id: applied.cycle } : {} }))
const orderedCategories = computed(() => [...(summary.value?.by_category ?? [])].sort((a, b) => CATEGORY_ORDER.indexOf(a.cost_category as never) - CATEGORY_ORDER.indexOf(b.cost_category as never)))
const basisName = computed(() => recognitionLabel(basis.value))

let token = 0
async function loadSide(cycle: string, farm: string, mine: number) {
  const guard = <T,>(set: (v: T) => void, fail: (m: string) => void, p: Promise<T>) =>
    p.then((v) => mine === token && set(v)).catch((e) => mine === token && fail(describeError(e, []).banner))
  const tasks: Array<Promise<unknown>> = []
  material.value = null
  labor.value = null
  equipment.value = null
  materialError.value = ''
  equipmentError.value = ''
  if (perms.value.material) tasks.push(guard((v) => void (material.value = v), (m) => void (materialError.value = m), getMaterialSummary(cycle, farm)))
  if (perms.value.labor) tasks.push(guard((v) => void (labor.value = v), () => undefined, getLaborSummary(cycle, farm)))
  if (perms.value.equipment) {
    tasks.push(guard((v) => void (equipment.value = v), (m) => void (equipmentError.value = m), getEquipmentSummary(cycle, farm)))
    tasks.push(loadHolding(farm, mine))
  }
  await Promise.all(tasks)
}
async function loadHolding(farm: string, mine = token) {
  holdingError.value = ''
  try {
    const h = await getHolding(farm, { equipment_code_id: hold.equipment, period_from: hold.from, period_to: hold.to })
    if (mine === token) holding.value = h
  } catch (e) {
    if (mine === token) holdingError.value = describeError(e, []).banner
  }
}

async function loadAll() {
  const farm = access.activeFarmId
  const cycle = applied.cycle
  summary.value = null
  rows.value = []
  selectedId.value = null
  loadError.value = ''
  if (!farm || !cycle) return
  const mine = ++token
  loading.value = true
  try {
    const [s, l] = await Promise.all([getSummary(cycle, farm, basis.value), listCosts(cycle, farm, applied)])
    if (mine !== token) return
    summary.value = s
    rows.value = l.items
    void loadSide(cycle, farm, mine)
  } catch (e) {
    if (mine === token) loadError.value = describeError(e, []).banner
  } finally {
    if (mine === token) loading.value = false
  }
}
async function loadSummaryOnly() {
  const farm = access.activeFarmId
  if (!farm || !applied.cycle) return
  const mine = token
  try {
    const s = await getSummary(applied.cycle, farm, basis.value)
    if (mine === token) summary.value = s
  } catch (e) {
    loadError.value = describeError(e, []).banner
  }
}

async function init() {
  const farm = access.activeFarmId
  if (!farm) return
  const tasks: Array<Promise<void>> = []
  if (perms.value.cycles) tasks.push(listCycles(farm).then((c) => void (cycles.value = c)).catch(() => void (cycles.value = [])))
  if (perms.value.master) {
    tasks.push(listCostCodes().then((c) => void (codes.value = c)).catch(() => void (codes.value = [])))
    if (perms.value.equipment) tasks.push(listEquipmentTypes().then((c) => void (eqTypes.value = c)).catch(() => void (eqTypes.value = [])))
  }
  await Promise.all(tasks)
  if (queryCycle) {
    applyFilter()
    const saved = route.query.saved
    if (typeof saved === 'string') {
      status.value = saved === 'allocation' ? '공동비용을 배분했습니다.' : saved === 'subsidy' ? '보조금을 등록했습니다.' : '비용을 등록했습니다.'
      void router.replace({ path: route.path, query: { crop_cycle_id: queryCycle } })
    }
  }
}
watch(() => access.activeFarmId, () => void init(), { immediate: true })

function applyFilter() {
  Object.assign(applied, filter)
  status.value = ''
  void loadAll()
}
function resetFilter() {
  Object.assign(filter, { cycle: '', date_from: '', date_to: '', cost_category: '', recognition_basis: '', include_cancelled: false })
  applyFilter()
}
function pickBasis(b: 'CASH' | 'MANAGEMENT') {
  if (basis.value === b) return
  basis.value = b
  void loadSummaryOnly()
}
function onChanged(message: string) {
  status.value = message
  selectedId.value = null
  void loadAll()
}
const lock = (month: string) => lockedMonths.add(month)
const cell = (r: CostRow) => r.subsidy_name ?? r.cost_detail_name ?? r.cost_detail_code ?? ''
const subsidyAmount = (code: string): number | undefined => (summary.value ? (summary.value.subsidy_breakdown[code] ?? 0) : undefined)
const holdingKindName = (k: string) => (k === 'RENTAL' ? '임차 장비' : '보유 장비')
</script>

<template>
  <div class="cs-page">
    <h1>비용 현황</h1>
    <p class="cs-lead">작형의 비용을 현금 기준과 경영원가 기준으로 나란히 확인합니다. 자동 생성된 비용은 원천 작업일지에서, 수기·배분 비용은 아래 상세 패널에서 사유와 함께 바꿉니다.</p>
    <p v-if="status" class="cs-status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <form class="cs-filter" aria-label="비용 조회 조건" @submit.prevent="applyFilter">
      <div class="form-field">
        <label class="form-label" for="cs-f-cycle">작형</label>
        <select id="cs-f-cycle" v-model="filter.cycle" class="form-control">
          <option value="">작형 선택</option>
          <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="cs-f-from">시작일</label>
        <input id="cs-f-from" v-model="filter.date_from" class="form-control" type="date" />
      </div>
      <div class="form-field">
        <label class="form-label" for="cs-f-to">종료일</label>
        <input id="cs-f-to" v-model="filter.date_to" class="form-control" type="date" />
      </div>
      <div class="form-field">
        <label class="form-label" for="cs-f-cat">비용 분류</label>
        <select id="cs-f-cat" v-model="filter.cost_category" class="form-control">
          <option value="">전체</option>
          <option v-for="c in CATEGORY_ORDER" :key="c" :value="c">{{ categoryLabel(c) }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="cs-f-basis">인식 기준</label>
        <select id="cs-f-basis" v-model="filter.recognition_basis" class="form-control">
          <option value="">전체</option>
          <option value="MANAGEMENT">경영원가</option>
          <option value="CASH">현금</option>
        </select>
      </div>
      <label class="cs-check"><input v-model="filter.include_cancelled" type="checkbox" /> 취소된 비용 포함</label>
      <div class="cs-actions">
        <BaseButton type="submit">조회</BaseButton>
        <BaseButton weight="outline" @click="resetFilter">초기화</BaseButton>
      </div>
    </form>

    <p v-if="!applied.cycle" class="cs-empty">작형을 선택하고 조회해 주세요.</p>
    <p v-else-if="loading" class="cs-empty" aria-busy="true">불러오는 중입니다.</p>

    <template v-if="summary">
      <p class="cs-lead">작형: {{ summary.crop_cycle_id }}. 금액은 부가세 구분 없이 실제 지급한 총액입니다. 아래 합계는 서버가 계산한 값이며 화면에서 다시 더하지 않습니다.</p>
      <section class="cs-section" aria-label="비용 합계">
        <h2>비용 합계</h2>
        <dl class="cs-cards">
          <div class="cs-card"><dt>경영원가 기준 총액</dt><dd>{{ won(summary.management_total_amount) }}</dd></div>
          <div class="cs-card"><dt>현금 기준 총액</dt><dd>{{ won(summary.cash_total_amount) }}</dd></div>
          <div class="cs-card"><dt>차이(경영원가 − 현금)</dt><dd>{{ won(summary.difference_amount) }}</dd></div>
        </dl>
        <p class="cs-hint">현금 기준은 실제로 돈이 나간 날, 경영원가 기준은 쓴 날 비용으로 잡습니다. 가족·자가 노동과 감가상각은 현금 기준에 들어가지 않습니다.</p>
      </section>

      <section class="cs-section" aria-label="비용 항목별 합계">
        <h2>비용 항목별 합계</h2>
        <div class="cs-tabs" role="tablist" aria-label="집계 기준">
          <button id="cs-tab-m" type="button" role="tab" class="cs-tab" :aria-selected="basis === 'MANAGEMENT'" aria-controls="cs-cat" @click="pickBasis('MANAGEMENT')">경영원가 기준</button>
          <button id="cs-tab-c" type="button" role="tab" class="cs-tab" :aria-selected="basis === 'CASH'" aria-controls="cs-cat" @click="pickBasis('CASH')">현금 기준</button>
        </div>
        <table id="cs-cat" class="cs-table" role="table" :aria-label="`항목별 합계(${basisName} 기준)`">
          <thead><tr><th scope="col">분류</th><th scope="col" class="num">금액</th></tr></thead>
          <tbody>
            <tr v-for="c in orderedCategories" :key="c.cost_category"><th scope="row">{{ categoryLabel(c.cost_category) }}</th><td class="num">{{ won(c.amount) }}</td></tr>
            <tr v-if="orderedCategories.length === 0"><td colspan="2">집계할 비용이 없습니다.</td></tr>
            <tr class="cs-total"><th scope="row">합계</th><td class="num">{{ won(summary.total_amount) }}</td></tr>
          </tbody>
        </table>
      </section>

      <section class="cs-section" aria-label="보조금(별도 표시)">
        <h2>보조금(별도 표시)</h2>
        <table class="cs-table" aria-label="보조금 유형별">
          <thead><tr><th scope="col">유형</th><th scope="col" class="num">금액</th></tr></thead>
          <tbody>
            <tr v-for="t in SUBSIDY_TYPES" :key="t.code"><th scope="row">{{ t.label }}</th><td class="num">{{ won(subsidyAmount(t.code)) }}</td></tr>
          </tbody>
        </table>
        <p class="cs-hint">보조금은 위 비용 합계에 포함되지 않습니다. 운영비 보전형은 해당 비용에서 차감, 소득 보전형은 기타수익, 자산성 투자 지원은 손익 계산에서 제외하고 별도로 표시합니다(손익 화면에서 처리).</p>
      </section>

      <div class="cs-split">
        <section class="cs-section cs-main" aria-label="비용 목록">
          <div class="cs-actions">
            <h2>비용 목록</h2>
            <RouterLink v-if="perms.create" class="btn btn--filled btn--neutral btn--md" :to="registerTo">비용 등록</RouterLink>
          </div>
          <div v-if="rows.length === 0" class="cs-empty">
            <p>이 작형의 비용이 없습니다.</p>
            <RouterLink v-if="perms.create" class="btn btn--outline btn--neutral btn--md" :to="registerTo">비용 등록</RouterLink>
          </div>
          <table v-else class="cs-table cs-table--stack" role="table" aria-label="비용 항목 목록">
            <thead>
              <tr><th scope="col">발생일</th><th scope="col">비용 항목</th><th scope="col">분류</th><th scope="col">구분</th><th scope="col">인식 기준</th><th scope="col" class="num">금액</th><th scope="col">상태</th></tr>
            </thead>
            <tbody>
              <tr v-for="r in rows" :key="r.cost_log_id" :class="{ 'is-selected': r.cost_log_id === selectedId, 'is-cancelled': r.is_cancelled }">
                <td data-label="발생일">{{ r.incurred_date }}</td>
                <td data-label="비용 항목"><button type="button" class="cs-link" :aria-current="r.cost_log_id === selectedId ? 'true' : undefined" @click="selectedId = r.cost_log_id">{{ cell(r) }}</button></td>
                <td data-label="분류">{{ categoryLabel(r.cost_category) }}</td>
                <td data-label="구분">{{ kindLabel(kindOf(r)) }}</td>
                <td data-label="인식 기준"><span class="cs-badge">{{ recognitionLabel(r.recognition_basis) }}</span></td>
                <td data-label="금액" class="num">{{ won(r.amount) }}</td>
                <td data-label="상태">{{ r.is_cancelled ? '취소' : '정상' }}</td>
              </tr>
            </tbody>
          </table>
        </section>
        <CostDetailPanel v-if="selected" :key="selected.cost_log_id" :row="selected" :can-edit="perms.create" :locked-months="lockedMonths" :items="items" :cycles="cycleIds" :farm="access.activeFarmId ?? ''" :prep="access.isPrepAccount" @changed="onChanged" @locked="lock" />
      </div>

      <CostSummaryView v-if="perms.material" :summary="material" :needs-cycle="false" :loading="!material && !materialError" :error="materialError" />

      <section v-if="perms.labor && labor" class="cs-section" aria-label="인건비 계산 기준">
        <p class="cs-hint">인건비 = 작업일수 × 표준일당(자동 계산)이며, 화면에서 다시 계산하지 않고 서버가 계산한 값을 그대로 보여 줍니다.</p>
        <LaborCostSummary :summary="labor" :can-view="perms.labor" />
      </section>

      <section v-if="perms.equipment" class="cs-section" aria-label="장비비 현황">
        <h2>장비비 현황</h2>
        <BaseBanner v-if="equipmentError" tone="danger">{{ equipmentError }}</BaseBanner>
        <template v-if="equipment">
          <dl class="eq-cards">
            <div class="eq-card"><dt>사용 건수</dt><dd>{{ formatNumber(equipment.totals.usage_count) }}건</dd></div>
            <div class="eq-card"><dt>사용시간</dt><dd>{{ formatNumber(equipment.totals.usage_hours) }}시간</dd></div>
            <div class="eq-card"><dt>작업면적(㎡)</dt><dd>{{ formatNumber(equipment.totals.usage_area_m2) }}㎡</dd></div>
            <div class="eq-card"><dt>장비비 합계</dt><dd>{{ won(equipment.totals.total_cost_amount) }}</dd></div>
          </dl>
          <ul class="cs-hint">
            <li v-for="(f, k) in BASIS_FORMULA" :key="k">{{ basisLabel(k) }}: {{ f }}</li>
          </ul>
        </template>
        <div v-if="perms.create" class="cs-actions">
          <RouterLink class="btn btn--outline btn--neutral btn--md" :to="registerTo">비용 추가</RouterLink>
        </div>
      </section>

      <section v-if="perms.equipment" class="cs-section" aria-label="장비 보유비용">
        <h2>장비 보유비용</h2>
        <p class="cs-hint">보유 장비의 감가상각·연료비·수리비·보험료는 임차 장비의 임차료와 구분해 집계합니다.</p>
        <form class="cs-box" aria-label="보유비용 조회 조건" @submit.prevent="loadHolding(access.activeFarmId ?? '')">
          <div class="form-field">
            <label class="form-label" for="cs-h-eq">장비</label>
            <select id="cs-h-eq" v-model="hold.equipment" class="form-control" :disabled="machines.length === 0">
              <option value="">전체 장비</option>
              <option v-for="m in machines" :key="m.detail_id" :value="m.detail_id">{{ m.detail_name }}</option>
            </select>
          </div>
          <div class="form-field">
            <label class="form-label" for="cs-h-from">기간 시작일</label>
            <input id="cs-h-from" v-model="hold.from" class="form-control" type="date" />
          </div>
          <div class="form-field">
            <label class="form-label" for="cs-h-to">기간 종료일</label>
            <input id="cs-h-to" v-model="hold.to" class="form-control" type="date" />
          </div>
          <BaseButton type="submit" weight="outline">보유비용 조회</BaseButton>
        </form>
        <BaseBanner v-if="holdingError" tone="danger">{{ holdingError }}</BaseBanner>
        <table v-if="holding" class="cs-table" aria-label="보유비용 내역">
          <thead><tr><th scope="col">항목</th><th scope="col">구분</th><th scope="col" class="num">금액</th></tr></thead>
          <tbody>
            <tr v-for="i in holding.items" :key="i.cost_detail_code"><th scope="row">{{ i.cost_detail_name }}</th><td>{{ holdingKindName(i.kind) }}</td><td class="num">{{ won(i.amount) }}</td></tr>
            <tr class="cs-total"><th scope="row">보유 장비 소계</th><td /><td class="num">{{ won(holding.owned_total) }}</td></tr>
            <tr class="cs-total"><th scope="row">임차 장비 소계</th><td /><td class="num">{{ won(holding.rental_total) }}</td></tr>
            <tr class="cs-total"><th scope="row">합계</th><td /><td class="num">{{ won(holding.total) }}</td></tr>
          </tbody>
        </table>
      </section>
    </template>
  </div>
</template>
