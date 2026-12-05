<script setup lang="ts">
// @trace FR-WORK-05 FR-WORK-06 FR-WORK-07 FR-WORK-08 FR-WORK-09 FR-WORK-10 FR-AUTH-04 FR-AUTH-25
// SCR-WORK-01 작업일지 조회/수정(관리자) (PC, DOM-05). Spec: screen design Core v1.33 + API Core v1.26 section 5, ADR-0115 pattern: labelled
// filter on top, 좌(목록)·우(상세 패널). Every action of a log lives in the detail panel (정정, 기록 취소, 이력 보기, 사진 보기, 충돌 해결, 투입 정정),
// none in the rows, and there is no create button (input happens on SCR-WORK-M-01). No permission = hidden; not possible now = visible but
// disabled with the reason (ADR-0057/0061). A closed period is learned from the server's CLOSED_PERIOD (no read API for it yet) and then
// guides to the reopen request. The server is the final judge of every rule. No sales price, payment or profit exists on this screen;
// usage amounts are shown only with COST_VIEW.
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { assigneeText, loadAssignments, nameBook } from '@/features/work_plan/lookups'
import { statusLabel as planStatusLabel } from '@/features/work_plan/rules'
import type { Candidate } from '@/features/work_plan/types'
import { cancelLog, getLog, listCycles, listLogs, listPhotos, patchLog, resolveConflict } from '../api'
import ConflictPanel from '../components/ConflictPanel.vue'
import PhotoReviewModal from '../components/PhotoReviewModal.vue'
import ReasonForm from '../components/ReasonForm.vue'
import UsagePanel from '../components/UsagePanel.vue'
import WorkLogEditForm from '../components/WorkLogEditForm.vue'
import { describeError, loadMessage } from '../errors'
import { SYNC_FILTER, achievementText, cascadeText, conflictFieldNames, formatDateTime, logActions, quantityText, syncLabel } from '../rules'
import type { CycleOption, WorkLog } from '../types'
import '../work_log_admin.css'

const access = useAccessStore()
const route = useRoute()

const cycles = ref<CycleOption[]>([])
const logs = ref<WorkLog[]>([])
const assignments = ref<Candidate[]>([])
const selected = ref<WorkLog | null>(null)
const selectedId = ref<string | null>(null)
const photoCount = ref<number | null>(null)
const loading = ref(true)
const loadError = ref('')
const detailError = ref('')
const status = ref('')
const sub = ref<null | 'edit' | 'cancel'>(null)
const busy = ref(false)
const formError = ref('')
const formFields = ref<Record<string, string>>({})
const conflictError = ref('')
const photosOpen = ref(false)
const usageVersion = ref(0)
const lockedIds = reactive(new Set<string>())
const photoBtn = ref<HTMLButtonElement | null>(null)
const panelRef = ref<HTMLElement | null>(null)

// Deep link of the review queue (SCR-WORK-M-02 hands over to SCR-WORK-01, ADR-0146): /work-logs?sync_status=SYNC_FAILED
const querySync = typeof route.query.sync_status === 'string' && SYNC_FILTER.some(([v]) => v === route.query.sync_status) ? route.query.sync_status : ''
const filter = reactive({ cycle: '', date: '', sync: querySync, cancelled: false })
const applied = reactive({ cycle: '', date: '', sync: querySync, cancelled: false })

// ---- permissions (UI convenience; the API enforces) -----------------------------------------------------------
const perms = computed(() => ({
  update: access.can('WORK_LOG_UPDATE'),
  create: access.can('WORK_LOG_CREATE'),
  cycles: access.can('CROP_CYCLE_VIEW'),
  assign: access.can('FIELD_ASSIGN'),
  money: access.can('COST_VIEW'),
  materialView: access.can('MATERIAL_VIEW'),
  materialEdit: access.can('MATERIAL_CREATE'),
  laborView: access.can('LABOR_VIEW'),
  laborEdit: access.can('LABOR_CREATE'),
  equipmentView: access.can('EQUIPMENT_VIEW'),
  equipmentEdit: access.can('EQUIPMENT_CREATE'),
  farmHours: access.can('ACCOUNT_MANAGE') || access.can('LABOR_MANAGE'),
  hoursViaSettings: !access.can('ACCOUNT_MANAGE') && access.can('LABOR_MANAGE'),
  cancelledView: access.can('WORK_PLAN_UPDATE'),
}))
const meId = computed(() => access.me?.user.app_user_id ?? null)
const farmName = computed(() => access.activeFarm?.farm_name ?? '')

// ---- derived --------------------------------------------------------------------------------------------------
const book = computed(() => nameBook(assignments.value))
function nameOf(id: string | null): string {
  if (!id) return '작성자 미상'
  if (id === meId.value) return access.displayName || '나'
  return book.value.has(id) ? assigneeText(book.value, id) : '작성자(이름 확인 불가)'
}
const cycleStatus = (id: string) => cycles.value.find((c) => c.crop_cycle_id === id)?.status ?? ''
const closed = computed(() => !!selected.value && (lockedIds.has(selected.value.work_log_id) || cycleStatus(selected.value.crop_cycle_id) === 'CLOSED'))
const actions = computed(() => (selected.value ? logActions(selected.value, { canUpdate: perms.value.update, closed: closed.value }) : null))
const disabledReasons = computed(() => {
  const a = actions.value
  if (!a) return []
  return [...new Set([a.edit, a.cancel, a.resolve].filter((s) => s.visible && !s.enabled && s.reason).map((s) => s.reason))]
})
const conflictFields = computed(() => conflictFieldNames(selected.value?.sync_conflict_data ?? null))
const contextText = computed(() => `영농경영계정: ${farmName.value}${applied.cycle ? ` · 작형: ${applied.cycle}` : ''}`)
const planText = (l: WorkLog) => (l.plan_comparison ? `${l.plan_comparison.planned_date ?? ''} 계획 (${planStatusLabel(l.plan_comparison.plan_status)})`.trim() : '계획 외 작업')
const rows = computed<Array<[string, string]>>(() => {
  const l = selected.value
  if (!l) return []
  const c = l.plan_comparison
  return [
    ['작형', l.crop_cycle_id],
    ['작업코드', l.work_code ? `${l.work_code}${l.work_name ? ` (${l.work_name})` : ''}` : '-'],
    ['작업일', l.log_date],
    ['작업계획', planText(l)],
    ['계획 작업량', c ? quantityText(c.target_quantity, c.target_unit) : '-'],
    ['실적 작업량', quantityText(l.actual_qty, l.actual_unit)],
    ['계획 대비 실적', achievementText(c)],
    ['작성자', nameOf(l.user_id)],
    ['동기화 상태', syncLabel(l.sync_status)],
    ['작업내용', l.details ?? '-'],
    ['분류', l.category ?? '-'],
  ]
})
const usageCan = computed(() => ({
  money: perms.value.money,
  materialView: perms.value.materialView,
  materialEdit: perms.value.materialEdit,
  laborView: perms.value.laborView,
  laborEdit: perms.value.laborEdit,
  equipmentView: perms.value.equipmentView,
  equipmentEdit: perms.value.equipmentEdit,
  farmHours: perms.value.farmHours,
  hoursViaSettings: perms.value.hoursViaSettings,
}))

// ---- loading --------------------------------------------------------------------------------------------------
let loadToken = 0
async function loadLogs() {
  const farm = access.activeFarmId
  if (!farm) return
  const mine = ++loadToken
  loading.value = true
  loadError.value = ''
  try {
    const list = await listLogs({ farmBusinessId: farm, cropCycleId: applied.cycle, logDate: applied.date, syncStatus: applied.sync, includeCancelled: perms.value.cancelledView && applied.cancelled })
    if (mine !== loadToken) return
    logs.value = list
    if (selectedId.value && selected.value && !selected.value.cancelled_at && !list.some((l) => l.work_log_id === selectedId.value)) closePanel()
    if (perms.value.assign) {
      const ids = new Set(list.map((l) => l.crop_cycle_id))
      const withField = cycles.value.filter((c) => c.field_id).map((c) => ({ crop_cycle_id: c.crop_cycle_id, field_id: c.field_id as string, status: c.status }))
      const more = await loadAssignments(withField, ids)
      if (mine === loadToken) assignments.value = more
    }
  } catch (e) {
    if (mine === loadToken) loadError.value = loadMessage(e, '작업일지 목록')
  } finally {
    if (mine === loadToken) loading.value = false
  }
}

function replaceRow(l: WorkLog) {
  const i = logs.value.findIndex((x) => x.work_log_id === l.work_log_id)
  if (l.cancelled_at) {
    if (i >= 0) logs.value.splice(i, 1)
  } else if (i >= 0) logs.value[i] = l
}
function resetSub() {
  sub.value = null
  formError.value = ''
  formFields.value = {}
  conflictError.value = ''
}
function closePanel() {
  selectedId.value = null
  selected.value = null
  photosOpen.value = false
  resetSub()
}

let detailToken = 0
async function refreshDetail(id: string) {
  const mine = ++detailToken
  const farm = access.activeFarmId
  try {
    const d = await getLog(id, farm)
    if (mine !== detailToken) return
    selected.value = d
    replaceRow(d)
    detailError.value = ''
  } catch (e) {
    if (mine === detailToken) detailError.value = loadMessage(e, '작업일지 상세')
  }
}
async function refreshPhotoCount(id: string) {
  try {
    const p = await listPhotos(id, access.activeFarmId)
    if (selectedId.value === id) photoCount.value = p.length
  } catch {
    if (selectedId.value === id) photoCount.value = null
  }
}
async function select(id: string) {
  const row = logs.value.find((l) => l.work_log_id === id) ?? null
  selectedId.value = id
  selected.value = row
  photoCount.value = null
  photosOpen.value = false
  status.value = ''
  detailError.value = ''
  resetSub()
  await Promise.all([refreshDetail(id), refreshPhotoCount(id)])
  await nextTick()
  panelRef.value?.querySelector<HTMLElement>('[data-panel-heading]')?.focus()
}

async function init() {
  const farm = access.activeFarmId
  if (!farm) return
  if (perms.value.cycles) {
    try {
      cycles.value = await listCycles(farm)
    } catch {
      cycles.value = []
    }
  }
  await loadLogs()
  const want = typeof route.query.log === 'string' ? route.query.log : ''
  if (want) await select(want)
}
watch(() => access.activeFarmId, () => void init(), { immediate: true })

function applyFilter() {
  Object.assign(applied, filter)
  status.value = ''
  void loadLogs()
}
function resetFilter() {
  Object.assign(filter, { cycle: '', date: '', sync: '', cancelled: false })
  applyFilter()
}

// ---- actions --------------------------------------------------------------------------------------------------
function toggle(kind: 'edit' | 'cancel') {
  status.value = ''
  formError.value = ''
  formFields.value = {}
  sub.value = sub.value === kind ? null : kind
}
function lockIfClosed(kind: string) {
  if (kind === 'closed' && selected.value) lockedIds.add(selected.value.work_log_id)
}
async function saveEdit(body: Record<string, unknown>) {
  const l = selected.value
  if (!l) return
  busy.value = true
  formError.value = ''
  formFields.value = {}
  try {
    const d = await patchLog(l.work_log_id, body, access.activeFarmId)
    selected.value = d
    replaceRow(d)
    status.value = '작업일지를 정정했습니다.'
    sub.value = null
  } catch (e) {
    const v = describeError(e, ['details', 'category', 'reason'])
    formFields.value = v.fields
    formError.value = v.banner
    lockIfClosed(v.kind)
    if (v.kind === 'concurrent') await refreshDetail(l.work_log_id)
  } finally {
    busy.value = false
  }
}
const reasonError = ref('')
async function confirmCancel(reason: string) {
  const l = selected.value
  if (!l) return
  busy.value = true
  formError.value = ''
  reasonError.value = ''
  try {
    const r = await cancelLog(l.work_log_id, reason, l.updated_at, access.activeFarmId)
    selected.value = r.log
    replaceRow(r.log)
    status.value = `작업일지를 취소했습니다. ${cascadeText(r.cascade)}`
    sub.value = null
    photoCount.value = 0
    usageVersion.value += 1
  } catch (e) {
    const v = describeError(e, ['reason'])
    reasonError.value = v.fields.reason ?? ''
    formError.value = v.banner
    lockIfClosed(v.kind)
    if (v.kind === 'concurrent') await refreshDetail(l.work_log_id)
  } finally {
    busy.value = false
  }
}
async function resolve(resolution: 'KEEP_LOCAL' | 'KEEP_SERVER', reason: string) {
  const l = selected.value
  if (!l) return
  busy.value = true
  conflictError.value = ''
  try {
    const d = await resolveConflict(l.work_log_id, resolution, reason, l.updated_at, access.activeFarmId)
    selected.value = d
    replaceRow(d)
    status.value = '동기화 충돌을 해결했습니다.'
    usageVersion.value += 1
  } catch (e) {
    const v = describeError(e, ['resolution', 'reason'])
    conflictError.value = v.banner || Object.values(v.fields).join(' ')
    lockIfClosed(v.kind)
    if (v.kind === 'concurrent') await refreshDetail(l.work_log_id)
  } finally {
    busy.value = false
  }
}
function onClosedPeriod() {
  if (selected.value) lockedIds.add(selected.value.work_log_id)
}
function closePhotos() {
  photosOpen.value = false
  void nextTick(() => photoBtn.value?.focus())
}
const syncClass = (l: WorkLog) => l.sync_status === 'SYNC_FAILED' || l.sync_conflict_data !== null
</script>

<template>
  <div class="wl-page">
    <h1>작업일지</h1>
    <p class="wl-lead">작형 범위의 작업일지를 조회하고 사유와 함께 정정·취소하며, 동기화 충돌을 검토합니다. 새 작업일지는 모바일 입력 화면에서만 등록합니다.</p>
    <p class="wl-context">{{ contextText }}</p>
    <p v-if="status" class="wl-status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">
      {{ loadError }}
      <button type="button" class="btn btn--outline btn--neutral btn--sm" @click="loadLogs">다시 시도</button>
    </BaseBanner>

    <form class="wl-filter" aria-label="작업일지 조회 조건" @submit.prevent="applyFilter">
      <div class="form-field">
        <label class="form-label" for="wl-f-cycle">작형</label>
        <select id="wl-f-cycle" v-model="filter.cycle" class="form-control">
          <option value="">전체 작형</option>
          <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="wl-f-date">작업일</label>
        <input id="wl-f-date" v-model="filter.date" type="date" class="form-control" />
      </div>
      <div class="form-field">
        <label class="form-label" for="wl-f-sync">동기화 상태</label>
        <select id="wl-f-sync" v-model="filter.sync" class="form-control">
          <option v-for="[v, l] in SYNC_FILTER" :key="v" :value="v">{{ l }}</option>
        </select>
      </div>
      <div v-if="perms.cancelledView" class="form-field">
        <label class="form-label" for="wl-f-cancelled">
          <input id="wl-f-cancelled" v-model="filter.cancelled" type="checkbox" />
          취소 포함
        </label>
      </div>
      <div class="wl-actions">
        <BaseButton type="submit">조회</BaseButton>
        <BaseButton weight="outline" @click="resetFilter">초기화</BaseButton>
      </div>
    </form>

    <div class="wl-split">
      <div class="wl-main">
        <div class="wl-bar">
          <span class="wl-hint">{{ logs.length }}건 ({{ applied.cancelled && perms.cancelledView ? '취소된 기록 포함, 취소 행은 읽기 전용' : '취소된 기록은 목록에 나오지 않습니다' }})</span>
        </div>
        <section class="wl-list" aria-label="작업일지 목록">
          <p v-if="loading" class="wl-empty" aria-busy="true">불러오는 중입니다.</p>
          <p v-else-if="logs.length === 0 && !loadError" class="wl-empty">조건에 맞는 작업일지가 없습니다.</p>
          <table v-else-if="logs.length > 0" role="table" class="wl-table">
            <thead>
              <tr role="row">
                <th role="columnheader" scope="col">작업일</th>
                <th role="columnheader" scope="col">작업</th>
                <th role="columnheader" scope="col">작형</th>
                <th role="columnheader" scope="col">작성자</th>
                <th role="columnheader" scope="col" class="num">실적 작업량</th>
                <th role="columnheader" scope="col">상태</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="l in logs" :key="l.work_log_id" role="row" :class="{ 'is-selected': l.work_log_id === selectedId, 'is-conflict': syncClass(l) }">
                <td role="cell" data-label="작업일">{{ l.log_date }}</td>
                <td role="cell" data-label="작업">
                  <button type="button" class="wl-link" :aria-current="l.work_log_id === selectedId ? 'true' : undefined" @click="select(l.work_log_id)">{{ l.work_name ?? l.work_code ?? '작업' }}</button>
                </td>
                <td role="cell" data-label="작형">{{ l.crop_cycle_id }}</td>
                <td role="cell" data-label="작성자">{{ nameOf(l.user_id) }}</td>
                <td role="cell" data-label="실적 작업량" class="num">{{ quantityText(l.actual_qty, l.actual_unit) }}</td>
                <td role="cell" data-label="상태">
                  <span class="wl-badge" :class="{ 'wl-badge--warn': syncClass(l) }">{{ syncLabel(l.sync_status) }}</span>
                  <span v-if="l.out_of_plan" class="wl-badge">계획 외</span>
                  <span v-if="l.cancelled_at" class="wl-badge wl-badge--warn">취소됨</span>
                </td>
              </tr>
            </tbody>
          </table>
        </section>
      </div>

      <section v-if="selected && actions" ref="panelRef" class="wl-panel" aria-label="작업일지 상세">
        <h2 tabindex="-1" data-panel-heading>{{ selected.work_name ?? selected.work_code ?? '작업일지' }} · {{ selected.log_date }}</h2>
        <BaseBanner v-if="detailError" tone="danger">
          {{ detailError }}
          <button type="button" class="btn btn--outline btn--neutral btn--sm" @click="refreshDetail(selected.work_log_id)">다시 시도</button>
        </BaseBanner>
        <p v-if="selected.cancelled_at" class="wl-status" role="note">취소됨 · {{ formatDateTime(selected.cancelled_at) }} · 사유: {{ selected.cancel_reason }}</p>
        <dl class="wl-dl">
          <template v-for="[t, v] in rows" :key="t">
            <dt>{{ t }}</dt>
            <dd>{{ v }}</dd>
          </template>
        </dl>

        <div class="wl-actions">
          <template v-if="actions.edit.visible">
            <button type="button" class="btn btn--filled btn--neutral btn--md" :disabled="!actions.edit.enabled" :title="actions.edit.reason || undefined" :aria-expanded="actions.edit.enabled ? (sub === 'edit' ? 'true' : 'false') : undefined" @click="toggle('edit')">정정</button>
          </template>
          <template v-if="actions.cancel.visible">
            <button type="button" class="btn btn--outline btn--danger btn--md" :disabled="!actions.cancel.enabled" :title="actions.cancel.reason || undefined" :aria-expanded="actions.cancel.enabled ? (sub === 'cancel' ? 'true' : 'false') : undefined" @click="toggle('cancel')">기록 취소</button>
          </template>
          <BaseButton weight="outline" :to="`/work-logs/${selected.work_log_id}/history`">이력 보기</BaseButton>
          <button ref="photoBtn" type="button" class="btn btn--outline btn--neutral btn--md" aria-haspopup="dialog" @click="photosOpen = true">사진 보기{{ photoCount === null ? '' : ` (${photoCount})` }}</button>
        </div>
        <p v-for="r in disabledReasons" :key="r" class="wl-hint">{{ r }}</p>

        <WorkLogEditForm
          v-if="sub === 'edit'"
          :key="`edit-${selected.work_log_id}`"
          :log="selected"
          :conflict-fields="conflictFields"
          :busy="busy"
          :error="formError"
          :field-errors="formFields"
          @submit="saveEdit"
          @back="toggle('edit')"
        />
        <ReasonForm
          v-if="sub === 'cancel'"
          :key="`cancel-${selected.work_log_id}`"
          id="wl-cancel-reason"
          form-label="작업일지 기록 취소"
          label="취소 사유"
          confirm-label="기록 취소 확정"
          note="기록 취소는 삭제가 아닙니다. 사유가 기록되고 기본 목록에서 숨겨집니다. 이 일지에 연결된 자재·인력·장비 투입과 비용, 재고 차감, 사진도 함께 취소됩니다."
          :busy="busy"
          :error="formError"
          :reason-error="reasonError"
          @confirm="confirmCancel"
          @back="toggle('cancel')"
        />

        <ConflictPanel v-if="selected.sync_conflict_data && actions.resolve.visible" :data="selected.sync_conflict_data" :action="actions.resolve" :busy="busy" :error="conflictError" @resolve="resolve" />

        <UsagePanel
          :key="`${selected.work_log_id}-${usageVersion}`"
          :work-log-id="selected.work_log_id"
          :farm-id="access.activeFarmId ?? ''"
          :closed="closed"
          :frozen="!!selected.cancelled_at"
          :can="usageCan"
          @closed-period="onClosedPeriod"
          @status="(m: string) => (status = m)"
        />
      </section>
    </div>

    <PhotoReviewModal
      v-if="photosOpen && selected"
      :work-log-id="selected.work_log_id"
      :farm-id="access.activeFarmId"
      :log-user-id="selected.user_id"
      :me-id="meId"
      :log-cancelled="!!selected.cancelled_at"
      :closed="closed"
      :can-edit="perms.create"
      :names="nameOf"
      @close="closePhotos"
      @changed="(n: number) => (photoCount = n)"
      @closed-period="onClosedPeriod"
    />
  </div>
</template>
