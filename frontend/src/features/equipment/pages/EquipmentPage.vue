<script setup lang="ts">
// @trace FR-EQUIP-01 FR-EQUIP-02 FR-EQUIP-05 FR-EQUIP-06 FR-EQUIP-07
// SCR-EQUIP-01 장비 사용이력·비용 현황 (PC, DOM-08). Spec: screen design Core v1.33 + API Core v1.26 section 8. Crop-cycle mode only
// (the equipment mode / period filter / FR-EQUIP-03 cost split are W3, WO-301). Reading = EQUIPMENT_VIEW; correcting a usage =
// EQUIPMENT_CREATE; amounts are shown only with COST_VIEW (FIELD_WORKER has neither access to this screen nor any amount).
// No permission = hidden; impossible in this state = visible but disabled with the reason (ADR-0057/0061). The server judges.
import { computed, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { getSummary, listCycles, listEquipmentTypes, listLogs, listUsages, patchUsage } from '../api'
import UsageCorrectionForm from '../components/UsageCorrectionForm.vue'
import { describeError } from '../errors'
import { BASIS_FORMULA, basisLabel, correctionAction, formatNumber, groupByClass, matchesFilter, ownershipLabel, shareOf, type TypeDetail } from '../rules'
import type { CycleOption, EquipmentRow, LogOption, SummaryRecord, UsageRecord } from '../types'
import '../equipment.css'

const access = useAccessStore()
const route = useRoute()

const cycles = ref<CycleOption[]>([])
const types = ref<TypeDetail[]>([])
const logs = ref<LogOption[]>([])
const summary = ref<SummaryRecord | null>(null)
const usages = ref<UsageRecord[]>([])
const loading = ref(false)
const loadError = ref('')
const usageLoading = ref(false)
const usageError = ref('')
const status = ref('')
const warnings = ref<string[]>([])
const selectedLogId = ref('')
const openCode = ref<string | null>(null)
const editingId = ref<string | null>(null)
const busy = ref(false)
const formError = ref('')
const formFields = ref<Record<string, string>>({})
const lockedLogs = reactive(new Set<string>())

const queryCycle = typeof route.query.crop_cycle_id === 'string' ? route.query.crop_cycle_id : ''
const filter = reactive({ cycle: queryCycle, equipment: '' })
const applied = reactive({ cycle: '', equipment: '' })

const perms = computed(() => ({
  edit: access.can('EQUIPMENT_CREATE'),
  money: access.can('COST_VIEW'),
  logs: access.can('WORK_LOG_VIEW'),
  master: access.can('CODE_MASTER_VIEW'),
  cycles: access.can('CROP_CYCLE_VIEW'),
  costCreate: access.can('COST_CREATE'),
}))

const classes = computed(() => types.value.filter((d) => d.parent_detail_id === null))
const kindsOf = (classId: string) => types.value.filter((d) => d.parent_detail_id === classId)
const rows = computed<EquipmentRow[]>(() => (summary.value?.by_equipment ?? []).filter((r) => matchesFilter(r, applied.equipment, types.value)))
const groups = computed(() => groupByClass(rows.value, types.value))
const openRow = computed(() => rows.value.find((r) => (r.equipment_code ?? r.equipment_name) === openCode.value) ?? null)
const openClassName = computed(() => groups.value.find((g) => g.rows.some((r) => r === openRow.value))?.name ?? '')
const editing = computed(() => usages.value.find((u) => u.equipment_usage_id === editingId.value) ?? null)
const lockedNow = computed(() => lockedLogs.has(selectedLogId.value))
const actionOf = (u: UsageRecord) => correctionAction(u, { canEdit: perms.value.edit, locked: lockedNow.value })
const disabledReasons = computed(() => [...new Set(usages.value.map((u) => actionOf(u)).filter((a) => a.visible && !a.enabled && a.reason).map((a) => a.reason))])
const money = (n: number | null | undefined) => (n === null || n === undefined ? '-' : formatNumber(n))
const logLabel = (l: LogOption) => `${l.log_date} · ${l.work_name ?? l.work_code ?? '작업'}`

let token = 0
async function loadAll() {
  const farm = access.activeFarmId
  const cycle = applied.cycle
  summary.value = null
  logs.value = []
  usages.value = []
  selectedLogId.value = ''
  openCode.value = null
  editingId.value = null
  loadError.value = ''
  if (!farm || !cycle) return
  const mine = ++token
  loading.value = true
  try {
    const s = await getSummary(cycle, farm)
    if (mine !== token) return
    summary.value = s
    if (perms.value.logs) {
      try {
        const l = await listLogs(cycle, farm)
        if (mine === token) logs.value = l
      } catch (e) {
        if (mine === token) usageError.value = describeError(e, []).banner
      }
    }
  } catch (e) {
    if (mine === token) loadError.value = describeError(e, []).banner
  } finally {
    if (mine === token) loading.value = false
  }
}

async function loadUsages() {
  usageError.value = ''
  usages.value = []
  editingId.value = null
  if (!selectedLogId.value) return
  const id = selectedLogId.value
  usageLoading.value = true
  try {
    const u = await listUsages(id)
    if (id === selectedLogId.value) usages.value = u
  } catch (e) {
    usageError.value = describeError(e, []).banner
  } finally {
    usageLoading.value = false
  }
}

async function init() {
  const farm = access.activeFarmId
  if (!farm) return
  const tasks: Array<Promise<void>> = []
  if (perms.value.cycles) tasks.push(listCycles(farm).then((c) => void (cycles.value = c)).catch(() => void (cycles.value = [])))
  if (perms.value.master) {
    tasks.push(
      listEquipmentTypes()
        .then((d) => void (types.value = d.filter((x) => x.is_active).map((x) => ({ detail_id: x.detail_id, parent_detail_id: x.parent_detail_id, detail_code: x.detail_code, detail_name: x.detail_name }))))
        .catch(() => void (types.value = [])),
    )
  }
  await Promise.all(tasks)
  if (queryCycle) applyFilter()
}
watch(() => access.activeFarmId, () => void init(), { immediate: true })

function applyFilter() {
  Object.assign(applied, filter)
  status.value = ''
  warnings.value = []
  void loadAll()
}
function resetFilter() {
  Object.assign(filter, { cycle: '', equipment: '' })
  applyFilter()
}
async function refreshAfterSave() {
  const farm = access.activeFarmId
  if (farm && applied.cycle) {
    try {
      summary.value = await getSummary(applied.cycle, farm)
    } catch (e) {
      loadError.value = describeError(e, []).banner
    }
  }
  await loadUsages()
}

async function save(body: Record<string, unknown>, cancelled: boolean) {
  const u = editing.value
  if (!u) return
  busy.value = true
  formError.value = ''
  formFields.value = {}
  try {
    const r = await patchUsage(u.equipment_usage_id, body)
    warnings.value = r.warnings.map((w) => w.message).filter(Boolean)
    status.value = cancelled ? '장비 사용을 취소(0 정정)했습니다. 장비비가 다시 계산되었습니다.' : '장비 사용을 정정했습니다. 장비비가 다시 계산되었습니다.'
    editingId.value = null
    await refreshAfterSave()
  } catch (e) {
    const v = describeError(e, ['reason', 'usage_hours', 'usage_area_m2', 'rate_basis', 'unit_rate_amount', 'ownership_type'])
    formFields.value = v.fields
    formError.value = v.banner
    if (v.closed && selectedLogId.value) lockedLogs.add(selectedLogId.value)
    if (v.closed) editingId.value = null
    if (v.closed) usageError.value = v.banner
  } finally {
    busy.value = false
  }
}
function startEdit(u: UsageRecord) {
  status.value = ''
  warnings.value = []
  formError.value = ''
  formFields.value = {}
  editingId.value = u.equipment_usage_id
}
const unitText = (u: UsageRecord) => (u.unit_rate_amount === undefined ? '-' : money(u.unit_rate_amount))
</script>

<template>
  <div class="eq-page">
    <h1>장비 사용이력·비용 현황</h1>
    <p class="eq-lead">작형의 장비 사용과 장비비를 보유·임차, 단가 기준, 장비 종류별로 확인하고, 마감 전 기록은 사유와 함께 정정합니다.</p>
    <p v-if="status" class="eq-status" role="status">{{ status }}</p>
    <BaseBanner v-for="w in warnings" :key="w" tone="warning">{{ w }}</BaseBanner>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <form class="eq-filter" aria-label="장비 조회 조건" @submit.prevent="applyFilter">
      <div class="form-field">
        <label class="form-label" for="eq-f-cycle">작형</label>
        <select id="eq-f-cycle" v-model="filter.cycle" class="form-control">
          <option value="">작형 선택</option>
          <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="eq-f-type">장비 분류</label>
        <select id="eq-f-type" v-model="filter.equipment" class="form-control" :disabled="!perms.master || types.length === 0">
          <option value="">전체 장비</option>
          <optgroup v-for="c in classes" :key="c.detail_id" :label="c.detail_name">
            <option :value="`class:${c.detail_id}`">{{ c.detail_name }} (전체)</option>
            <option v-for="k in kindsOf(c.detail_id)" :key="k.detail_id" :value="`code:${k.detail_code}`">{{ k.detail_name }}</option>
          </optgroup>
        </select>
      </div>
      <div class="eq-actions">
        <BaseButton type="submit">조회</BaseButton>
        <BaseButton weight="outline" @click="resetFilter">초기화</BaseButton>
      </div>
    </form>
    <p v-if="!perms.master" class="eq-hint">기준정보 조회 권한이 없어 장비 분류 선택을 쓸 수 없습니다. 장비는 분류 없이 종류별로 표시됩니다.</p>

    <p v-if="!applied.cycle" class="eq-empty">작형을 선택하고 조회해 주세요.</p>
    <p v-else-if="loading" class="eq-empty" aria-busy="true">불러오는 중입니다.</p>

    <template v-if="summary">
      <p class="eq-context">작형: {{ summary.crop_cycle_id }}</p>
      <section class="eq-section" aria-label="장비비 현황">
        <h2>장비비 현황</h2>
        <dl class="eq-cards">
          <div class="eq-card"><dt>사용 건수</dt><dd>{{ formatNumber(summary.totals.usage_count) }}건</dd></div>
          <div class="eq-card"><dt>사용시간</dt><dd>{{ formatNumber(summary.totals.usage_hours) }}시간</dd></div>
          <div class="eq-card"><dt>작업면적(㎡)</dt><dd>{{ formatNumber(summary.totals.usage_area_m2) }}㎡</dd></div>
          <div v-if="perms.money" class="eq-card"><dt>장비비 합계</dt><dd>{{ formatNumber(summary.totals.total_cost_amount) }}원</dd></div>
        </dl>
        <div class="eq-basis">
          <h3>계산 기준</h3>
          <ul>
            <li v-for="(f, k) in BASIS_FORMULA" :key="k">{{ basisLabel(k) }}: {{ f }}</li>
          </ul>
          <p class="eq-hint">금액은 소수 둘째 자리에서 반올림합니다. 단가가 없으면 장비비는 0으로 기록되고 경고가 표시됩니다. 취소된 사용은 집계에서 빠집니다.</p>
        </div>
        <div class="eq-two">
          <table class="eq-table" role="table" aria-label="보유·임차 구분">
            <thead role="rowgroup">
              <tr role="row"><th role="columnheader" scope="col">구분</th><th role="columnheader" scope="col" class="num">사용 건수</th><th role="columnheader" scope="col" class="num">사용시간</th><th role="columnheader" scope="col" class="num">작업면적(㎡)</th><th v-if="perms.money" role="columnheader" scope="col" class="num">장비비</th></tr>
            </thead>
            <tbody role="rowgroup">
              <tr v-for="o in summary.by_ownership" :key="o.ownership_type" role="row">
                <td role="cell" data-label="구분">{{ ownershipLabel(o.ownership_type) }}</td>
                <td role="cell" data-label="사용 건수" class="num">{{ formatNumber(o.usage_count) }}</td>
                <td role="cell" data-label="사용시간" class="num">{{ formatNumber(o.usage_hours) }}</td>
                <td role="cell" data-label="작업면적(㎡)" class="num">{{ formatNumber(o.usage_area_m2) }}</td>
                <td v-if="perms.money" role="cell" data-label="장비비" class="num">{{ formatNumber(o.total_cost_amount) }} ({{ shareOf(o.total_cost_amount, summary.totals.total_cost_amount) }}%)</td>
              </tr>
              <tr v-if="summary.by_ownership.length === 0" role="row"><td role="cell" colspan="5">사용 이력이 없습니다.</td></tr>
            </tbody>
          </table>
          <table class="eq-table" role="table" aria-label="단가 기준별">
            <thead role="rowgroup">
              <tr role="row"><th role="columnheader" scope="col">단가 기준</th><th role="columnheader" scope="col" class="num">사용 건수</th><th role="columnheader" scope="col" class="num">사용시간</th><th role="columnheader" scope="col" class="num">작업면적(㎡)</th><th v-if="perms.money" role="columnheader" scope="col" class="num">장비비</th></tr>
            </thead>
            <tbody role="rowgroup">
              <tr v-for="b in summary.by_rate_basis" :key="b.rate_basis" role="row">
                <td role="cell" data-label="단가 기준">{{ basisLabel(b.rate_basis) }}</td>
                <td role="cell" data-label="사용 건수" class="num">{{ formatNumber(b.usage_count) }}</td>
                <td role="cell" data-label="사용시간" class="num">{{ formatNumber(b.usage_hours) }}</td>
                <td role="cell" data-label="작업면적(㎡)" class="num">{{ formatNumber(b.usage_area_m2) }}</td>
                <td v-if="perms.money" role="cell" data-label="장비비" class="num">{{ formatNumber(b.total_cost_amount) }}</td>
              </tr>
              <tr v-if="summary.by_rate_basis.length === 0" role="row"><td role="cell" colspan="5">단가 기준이 있는 사용이 없습니다.</td></tr>
            </tbody>
          </table>
        </div>
        <div class="eq-actions">
          <BaseButton v-if="perms.costCreate" weight="outline" :disabled="true" title="비용 등록 화면(SCR-COST-02)은 아직 제공되지 않습니다.">비용 추가</BaseButton>
          <span v-if="perms.costCreate" class="eq-hint">비용 등록(SCR-COST-02)·비용 현황(SCR-COST-01) 화면은 아직 제공되지 않습니다.</span>
        </div>
      </section>

      <section class="eq-section" aria-label="보유 장비 비용">
        <h2>보유 장비 비용</h2>
        <p class="eq-hint">보유 장비의 감가상각·연료·수리·보험 비용은 후속 단계(FR-EQUIP-03)에서 제공됩니다. 지금 장비비는 작업일지의 사용 기록에서만 계산됩니다.</p>
      </section>

      <div class="eq-split">
        <section class="eq-section" aria-label="장비 종류별 사용">
          <h2>장비 종류별 사용</h2>
          <p v-if="rows.length === 0" class="eq-empty">사용 이력이 없습니다.</p>
          <div v-for="g in groups" :key="g.key" class="eq-group">
            <h3>{{ g.name }}<template v-if="perms.money"> (합계 {{ formatNumber(g.total_cost_amount) }}원)</template></h3>
            <table class="eq-table" role="table" :aria-label="`${g.name} 장비`">
              <thead role="rowgroup">
                <tr role="row"><th role="columnheader" scope="col">장비</th><th role="columnheader" scope="col" class="num">사용 건수</th><th role="columnheader" scope="col" class="num">사용시간</th><th role="columnheader" scope="col" class="num">작업면적(㎡)</th><th v-if="perms.money" role="columnheader" scope="col" class="num">장비비</th></tr>
              </thead>
              <tbody role="rowgroup">
                <tr v-for="r in g.rows" :key="r.equipment_code ?? r.equipment_name" role="row" :class="{ 'is-selected': (r.equipment_code ?? r.equipment_name) === openCode }">
                  <td role="cell" data-label="장비"><button type="button" class="eq-link" :aria-current="(r.equipment_code ?? r.equipment_name) === openCode ? 'true' : undefined" @click="openCode = r.equipment_code ?? r.equipment_name">{{ r.equipment_name }}</button></td>
                  <td role="cell" data-label="사용 건수" class="num">{{ formatNumber(r.usage_count) }}</td>
                  <td role="cell" data-label="사용시간" class="num">{{ formatNumber(r.usage_hours) }}</td>
                  <td role="cell" data-label="작업면적(㎡)" class="num">{{ formatNumber(r.usage_area_m2) }}</td>
                  <td v-if="perms.money" role="cell" data-label="장비비" class="num">{{ formatNumber(r.total_cost_amount) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <section v-if="openRow" class="eq-section eq-panel" aria-label="장비 사용 상세">
          <h2>{{ openRow.equipment_name }}</h2>
          <dl class="eq-dl">
            <dt>분류</dt>
            <dd>{{ openClassName }}</dd>
            <dt>사용 건수</dt>
            <dd>{{ formatNumber(openRow.usage_count) }}건</dd>
            <dt>사용시간</dt>
            <dd>{{ formatNumber(openRow.usage_hours) }}시간</dd>
            <dt>작업면적(㎡)</dt>
            <dd>{{ formatNumber(openRow.usage_area_m2) }}㎡</dd>
            <template v-if="perms.money">
              <dt>장비비</dt>
              <dd>{{ formatNumber(openRow.total_cost_amount) }}원</dd>
            </template>
          </dl>
          <p class="eq-hint">읽기 전용입니다. 개별 사용 기록은 아래 사용 이력에서 작업일지별로 확인하고 정정합니다.</p>
        </section>
      </div>

      <section class="eq-section" aria-label="장비 사용 이력">
        <h2>장비 사용 이력</h2>
        <div class="form-field eq-pick">
          <label class="form-label" for="eq-log">작업일지</label>
          <select id="eq-log" v-model="selectedLogId" class="form-control" :disabled="!perms.logs" @change="loadUsages">
            <option value="">작업일지를 선택하세요</option>
            <option v-for="l in logs" :key="l.work_log_id" :value="l.work_log_id">{{ logLabel(l) }}</option>
          </select>
        </div>
        <p v-if="!perms.logs" class="eq-hint">작업일지 조회 권한이 없어 개별 사용 이력은 볼 수 없습니다. 위의 집계는 그대로 확인할 수 있습니다.</p>
        <ClosedAwareBanner v-if="usageError" :text="usageError" />
        <p v-if="usageLoading" class="eq-empty" aria-busy="true">불러오는 중입니다.</p>
        <p v-else-if="selectedLogId && usages.length === 0 && !usageError" class="eq-empty">사용 이력이 없습니다.</p>
        <table v-if="usages.length > 0" class="eq-table" role="table" aria-label="사용 이력 목록">
          <thead role="rowgroup">
            <tr role="row">
              <th role="columnheader" scope="col">장비</th><th role="columnheader" scope="col">구분</th><th role="columnheader" scope="col" class="num">사용시간</th><th role="columnheader" scope="col" class="num">작업면적(㎡)</th>
              <th role="columnheader" scope="col">단가 기준</th><th v-if="perms.money" role="columnheader" scope="col" class="num">단가</th><th v-if="perms.money" role="columnheader" scope="col" class="num">장비비</th>
              <th role="columnheader" scope="col">상태</th><th role="columnheader" scope="col"><span class="eq-sr">작업</span></th>
            </tr>
          </thead>
          <tbody role="rowgroup">
            <tr v-for="u in usages" :key="u.equipment_usage_id" role="row" :class="{ 'is-cancelled': u.is_cancelled }">
              <td role="cell" data-label="장비">{{ u.equipment_name }}</td>
              <td role="cell" data-label="구분">{{ ownershipLabel(u.ownership_type) }}</td>
              <td role="cell" data-label="사용시간" class="num">{{ money(u.usage_hours) }}</td>
              <td role="cell" data-label="작업면적(㎡)" class="num">{{ money(u.usage_area_m2) }}</td>
              <td role="cell" data-label="단가 기준">{{ basisLabel(u.rate_basis) }}</td>
              <td v-if="perms.money" role="cell" data-label="단가" class="num">{{ unitText(u) }}</td>
              <td v-if="perms.money" role="cell" data-label="장비비" class="num">{{ money(u.total_cost_amount) }}</td>
              <td role="cell" data-label="상태"><span v-if="u.is_cancelled" class="eq-badge eq-badge--cancel">취소</span><span v-else>사용</span></td>
              <td role="cell" data-label="작업">
                <template v-if="actionOf(u).visible">
                  <button v-if="actionOf(u).enabled" type="button" class="btn btn--outline btn--neutral btn--sm" @click="startEdit(u)">정정</button>
                  <button v-else type="button" class="btn btn--outline btn--neutral btn--sm" disabled :title="actionOf(u).reason">정정</button>
                </template>
              </td>
            </tr>
          </tbody>
        </table>
        <p v-for="r in disabledReasons" :key="r" class="eq-hint">{{ r }}</p>
        <UsageCorrectionForm v-if="editing" :key="editing.equipment_usage_id" :usage="editing" :show-money="perms.money" :busy="busy" :error="formError" :field-errors="formFields" @submit="save" @back="editingId = null" />
      </section>
    </template>
  </div>
</template>
