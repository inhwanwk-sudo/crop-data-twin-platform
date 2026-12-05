<script setup lang="ts">
// @trace FR-CYCLE-01 FR-CYCLE-03 FR-CYCLE-06 FR-CYCLE-08
// SCR-CYCLE-01 작형 목록 (PC, DOM-03). Spec: screen design Core v1.33 + API Core v1.26 section 3, ADR-0115 pattern: 좌(목록)·우(상세
// 패널). Failed and cancelled cycles stay in the list (no delete, FR-CYCLE-06). The identifier (ADR-0050) appears in the panel
// only. Roles: CROP_CYCLE_VIEW to enter; 작형 만들기 by CROP_CYCLE_CREATE; the panel's actions by CROP_CYCLE_UPDATE; 조회 전용
// (CONSULTANT) sees them disabled with the reason, other roles do not see them. FIELD_WORKER gets assigned cycles only (server)
// and no target revenue (the server sends none; nothing price-like is requested here).
import { computed, nextTick, reactive, ref, watch } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import FormSelect from '@/features/master/components/FormSelect.vue'
import { useAccessStore } from '@/shell/access'
import { getHistory, listCycles } from '../api'
import CycleActions from '../components/CycleActions.vue'
import CycleStatusBadge from '../components/CycleStatusBadge.vue'
import { describeCycleError } from '../errors'
import { emptyBook, fieldName, loadNameBook, namesOf, provisional, type NameBook } from '../lookups'
import { cycleTitle, formatNumber } from '../rules'
import { STATUSES, STATUS_LABEL, type CycleRecord, type CycleStatus } from '../types'
import '../crop_cycle.css'

const access = useAccessStore()
const cycles = ref<CycleRecord[]>([])
const book = ref<NameBook>(emptyBook())
const loading = ref(true)
const loadError = ref('')
const status = ref('')
const filter = reactive({ status: '' as CycleStatus | '', field_id: '', crop_id: '' })
const applied = reactive({ status: '' as CycleStatus | '', field_id: '', crop_id: '' })
const selectedId = ref<string | null>(null)
const lastReason = ref<string | null>(null)
const panelRef = ref<HTMLElement | null>(null)

const READ_ONLY_REASON = '조회 전용 역할은 작형을 등록·수정할 수 없습니다.'

// ---- permissions (UI convenience; the API enforces) -----------------------------------------------------------
const canCreate = computed(() => access.can('CROP_CYCLE_CREATE'))
const canUpdate = computed(() => access.can('CROP_CYCLE_UPDATE'))
const canMaster = computed(() => access.can('CODE_MASTER_VIEW'))
const canField = computed(() => access.can('FIELD_VIEW'))
const readOnlyRole = computed(() => access.activeRoles.includes('CONSULTANT') && !canCreate.value && !canUpdate.value)

const filtered = computed(() => applied.status !== '' || applied.field_id !== '' || applied.crop_id !== '')
const rows = computed(() => [...cycles.value].sort((a, b) => b.season_year - a.season_year || b.crop_cycle_id.localeCompare(a.crop_cycle_id)))
const selected = computed(() => cycles.value.find((c) => c.crop_cycle_id === selectedId.value) ?? null)
const title = (c: CycleRecord) => cycleTitle(c, namesOf(c, book.value))
const statusOptions = STATUSES.map((s) => ({ value: s, label: STATUS_LABEL[s] }))
const fieldOptions = computed(() => [...book.value.fields.values()].sort((a, b) => a.field_code.localeCompare(b.field_code, 'en', { numeric: true })).map((f) => ({ value: f.field_id, label: `${f.name} (${f.field_code})` })))
const cropOptions = computed(() => [...book.value.crops.values()].filter((c) => !c.cancelled_at).map((c) => ({ value: c.crop_id, label: c.name })))
const plotText = (c: CycleRecord) => (c.plot_code ? `구획 ${c.plot_code}` : '-')
const fieldText = (c: CycleRecord) => fieldName(c.field_id, book.value) ?? '-'
const periodText = (c: CycleRecord) => (c.planned_start_date || c.end_date ? `${c.planned_start_date ?? '?'} ~ ${c.end_date ?? '?'}` : '-')
const finished = computed(() => selected.value !== null && ['CLOSED', 'CANCELLED', 'FAILED'].includes(selected.value.status))

let loadToken = 0
async function load() {
  const farm = access.activeFarmId
  if (!farm) return
  const mine = ++loadToken
  loading.value = true
  loadError.value = ''
  try {
    const list = await listCycles(farm, { status: applied.status, field_id: applied.field_id, crop_id: applied.crop_id })
    const names = await loadNameBook({ master: canMaster.value, fields: canField.value, farmId: farm }, list)
    if (mine !== loadToken) return
    cycles.value = list
    book.value = names
    if (selectedId.value && !list.some((c) => c.crop_cycle_id === selectedId.value)) selectedId.value = null
  } catch (e) {
    if (mine === loadToken) loadError.value = describeCycleError(e, []).banner
  } finally {
    if (mine === loadToken) loading.value = false
  }
}
watch(
  () => access.activeFarmId,
  () => {
    selectedId.value = null
    void load()
  },
  { immediate: true },
)

function applyFilter() {
  Object.assign(applied, filter)
  status.value = ''
  void load()
}
function resetFilter() {
  Object.assign(filter, { status: '', field_id: '', crop_id: '' })
  applyFilter()
}

let reasonToken = 0
async function loadLastReason(c: CycleRecord) {
  const mine = ++reasonToken
  lastReason.value = null
  if (!['CLOSED', 'CANCELLED', 'FAILED'].includes(c.status)) return
  try {
    const rowsH = await getHistory(c.crop_cycle_id)
    const last = [...rowsH].reverse().find((h) => h.new_status === c.status)
    if (mine === reasonToken) lastReason.value = last?.reason ?? null
  } catch {
    if (mine === reasonToken) lastReason.value = null
  }
}

async function select(c: CycleRecord) {
  status.value = ''
  selectedId.value = c.crop_cycle_id
  void loadLastReason(c)
  await nextTick()
  panelRef.value?.querySelector<HTMLElement>('[data-panel-heading]')?.focus()
}

function onChanged(updated: CycleRecord, message: string) {
  const i = cycles.value.findIndex((c) => c.crop_cycle_id === updated.crop_cycle_id)
  if (i >= 0) cycles.value.splice(i, 1, updated)
  status.value = message
  void loadLastReason(updated)
}
async function onRefresh() {
  await load()
  if (selected.value) void loadLastReason(selected.value)
}
</script>

<template>
  <div class="cyc-page">
    <h1>작형 관리</h1>
    <p class="cyc-lead">작형을 상태별로 찾고 다음 단계로 넘깁니다. 실패·중단한 작형도 삭제하지 않고 목록에 남습니다.</p>
    <p v-if="status" class="cyc-status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <form class="cyc-filter" aria-label="작형 조회 조건" @submit.prevent="applyFilter">
      <FormSelect id="cyc-f-status" v-model="filter.status" label="상태" placeholder="전체" :options="statusOptions" />
      <FormSelect v-if="canField" id="cyc-f-field" v-model="filter.field_id" label="필지" placeholder="전체" :options="fieldOptions" />
      <FormSelect v-if="canMaster" id="cyc-f-crop" v-model="filter.crop_id" label="작물" placeholder="전체" :options="cropOptions" />
      <div class="cyc-buttons">
        <BaseButton type="submit">조회</BaseButton>
        <BaseButton weight="outline" @click="resetFilter">초기화</BaseButton>
      </div>
    </form>

    <div class="cyc-split">
      <section class="cyc-list" aria-label="작형 목록">
        <div class="cyc-list__bar">
          <span class="cyc-hint">{{ rows.length }}개 작형</span>
          <div v-if="canCreate || readOnlyRole" class="cyc-buttons">
            <BaseButton v-if="canCreate" to="/crop-cycles/new">작형 만들기</BaseButton>
            <BaseButton v-else disabled title="조회 전용 역할은 작형을 등록·수정할 수 없습니다." aria-describedby="cyc-create-hint">작형 만들기</BaseButton>
          </div>
        </div>
        <p v-if="readOnlyRole" id="cyc-create-hint" class="cyc-hint">{{ READ_ONLY_REASON }}</p>

        <p v-if="loading" class="cyc-empty" aria-busy="true">불러오는 중입니다.</p>
        <p v-else-if="rows.length === 0 && !loadError" class="cyc-empty">
          {{ filtered ? '조건에 맞는 작형이 없습니다.' : canCreate ? '등록된 작형이 없습니다. [작형 만들기]로 시작하세요.' : '등록된 작형이 없습니다.' }}
        </p>
        <table v-else-if="rows.length > 0" class="cyc-table">
          <thead>
            <tr>
              <th scope="col">작형</th>
              <th scope="col">필지</th>
              <th scope="col">구획</th>
              <th scope="col">상태</th>
              <th scope="col" class="num">목표수확량(kg)</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="c in rows" :key="c.crop_cycle_id" :class="{ 'is-selected': c.crop_cycle_id === selectedId }">
              <td data-label="작형">
                <button type="button" class="cyc-link" :aria-current="c.crop_cycle_id === selectedId ? 'true' : undefined" @click="select(c)">{{ title(c) }}</button>
              </td>
              <td data-label="필지">{{ fieldText(c) }}</td>
              <td data-label="구획">{{ plotText(c) }}</td>
              <td data-label="상태"><CycleStatusBadge :status="c.status" /></td>
              <td data-label="목표수확량(kg)" class="num">{{ formatNumber(c.target_harvest_qty) }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section v-if="selected" ref="panelRef" class="cyc-panel" aria-label="작형 상세">
        <h2 tabindex="-1" data-panel-heading>{{ title(selected) }}</h2>
        <dl class="cyc-dl">
          <dt>작형 식별자</dt>
          <dd><code class="cyc-id">{{ selected.crop_cycle_id }}</code></dd>
          <dt>필지</dt>
          <dd>{{ fieldText(selected) }}</dd>
          <dt>구획</dt>
          <dd>{{ plotText(selected) }}</dd>
          <dt>상태</dt>
          <dd><CycleStatusBadge :status="selected.status" /></dd>
          <dt>재배방식</dt>
          <dd>
            {{ namesOf(selected, book).cultivation ?? selected.cultivation_type }}
            <span v-if="provisional(selected.cultivation_type_review_status)" class="cyc-badge cyc-badge--draft">잠정</span>
          </dd>
          <dt>품종</dt>
          <dd>
            {{ namesOf(selected, book).variety ?? selected.variety_code ?? '미지정' }}
            <span v-if="provisional(selected.variety_review_status)" class="cyc-badge cyc-badge--draft">잠정</span>
          </dd>
          <dt>재배 기간</dt>
          <dd>{{ periodText(selected) }}</dd>
          <dt>재배면적(㎡)</dt>
          <dd>{{ formatNumber(selected.cultivation_area_m2) }}</dd>
          <dt>목표수확량(kg)</dt>
          <dd>{{ formatNumber(selected.target_harvest_qty) }}</dd>
          <template v-if="selected.target_revenue_amount !== undefined">
            <dt>목표수익(원)</dt>
            <dd>{{ formatNumber(selected.target_revenue_amount) }}</dd>
          </template>
          <template v-if="finished">
            <dt>마지막 변경 사유</dt>
            <dd>{{ lastReason ?? '-' }}</dd>
          </template>
        </dl>
        <CycleActions variant="panel" :cycle="selected" :can-update="canUpdate" :read-only-role="readOnlyRole" @changed="onChanged" @refresh="onRefresh" />
      </section>
    </div>
  </div>
</template>
