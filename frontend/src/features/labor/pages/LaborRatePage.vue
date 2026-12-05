<script setup lang="ts">
// @trace FR-LABOR-04 FR-LABOR-06 FR-LABOR-07 FR-LABOR-02 FR-LABOR-03 FR-LABOR-01
// SCR-LABOR-01 인력 표준단가 관리 (PC, DOM-07). Spec: screen design Core v1.33 + API Core v1.26 section 7, ADR-0115 pattern: labelled filter,
// 좌(유형별 단가 이력 목록)·우(상세 패널). A rate is never edited: 단가 추가 registers a new version and the server closes the previous one
// (ADR-0054 pattern C, FR-LABOR-06); 적용 종료 (reason required) lives in the detail panel. LABOR_MANAGE only; the server is the final judge.
import { computed, nextTick, reactive, ref, watch } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { createRate, endRate, listRates } from '../api'
import HoursPanel from '../components/HoursPanel.vue'
import LaborGuide from '../components/LaborGuide.vue'
import { describeError } from '../errors'
import {
  DEFAULT_HOURS_PER_DAY,
  RATE_STATE_LABEL,
  RATE_TYPES,
  buildEndBody,
  buildRateBody,
  endAction,
  formatWon,
  laborTypeLabel,
  rateState,
  startNotice,
  todayKst,
  validateEnd,
  validateRateForm,
} from '../rules'
import type { RateRecord } from '../types'
import '../labor.css'

const access = useAccessStore()
const today = todayKst()
const rates = ref<RateRecord[]>([])
const loading = ref(true)
const loadError = ref('')
const status = ref('')
const perDay = ref(DEFAULT_HOURS_PER_DAY)
const selectedId = ref<string | null>(null)
const panelRef = ref<HTMLElement | null>(null)

const filter = reactive({ type: '', state: '' })
const applied = reactive({ type: '', state: '' })

// add form
const addOpen = ref(false)
const form = reactive({ labor_type: '', standard_daily_rate: '', effective_start_date: '' })
const addErrors = ref<Record<string, string>>({})
const addBanner = ref('')
const busy = ref(false)

// end form
const endOpen = ref(false)
const endForm = reactive({ reason: '', end_date: '' })
const endErrors = ref<Record<string, string>>({})
const endBanner = ref('')

const canManage = computed(() => access.can('LABOR_MANAGE'))
const selected = computed(() => rates.value.find((r) => r.labor_rate_id === selectedId.value) ?? null)
const action = computed(() => (selected.value ? endAction(selected.value, today, canManage.value) : null))
const shown = computed(() => (applied.state ? rates.value.filter((r) => (applied.state === 'current' ? ['current', 'ending'].includes(rateState(r, today)) : rateState(r, today) === applied.state)) : rates.value))
const notice = computed(() => startNotice(form, rates.value))
const showNotice = computed(() => notice.value.kind === 'close-prev' || notice.value.kind === 'bounded')
const nameOf = (r: RateRecord) => `${laborTypeLabel(r.labor_type)} ${r.effective_start_date}`
const stateOf = (r: RateRecord) => rateState(r, today)

async function load() {
  const farm = access.activeFarmId
  if (!farm) return
  loading.value = true
  loadError.value = ''
  try {
    rates.value = await listRates(farm, applied.type)
    if (selectedId.value && !rates.value.some((r) => r.labor_rate_id === selectedId.value)) closePanel()
  } catch (e) {
    loadError.value = describeError(e, []).banner
  } finally {
    loading.value = false
  }
}
watch(
  () => access.activeFarmId,
  () => {
    closePanel()
    void load()
  },
  { immediate: true },
)

function closePanel() {
  selectedId.value = null
  endOpen.value = false
}
function applyFilter() {
  Object.assign(applied, filter)
  status.value = ''
  closePanel()
  void load()
}
function resetFilter() {
  Object.assign(filter, { type: '', state: '' })
  applyFilter()
}
async function select(id: string) {
  status.value = ''
  endOpen.value = false
  endBanner.value = ''
  endErrors.value = {}
  Object.assign(endForm, { reason: '', end_date: '' })
  selectedId.value = id
  await nextTick()
  panelRef.value?.querySelector<HTMLElement>('[data-panel-heading]')?.focus()
}
function openAdd() {
  status.value = ''
  addOpen.value = true
  addErrors.value = {}
  addBanner.value = ''
}
function closeAdd() {
  addOpen.value = false
  addErrors.value = {}
  addBanner.value = ''
}

async function submitAdd() {
  const farm = access.activeFarmId
  if (!farm) return
  addBanner.value = ''
  addErrors.value = validateRateForm(form, rates.value)
  if (Object.keys(addErrors.value).length > 0) return
  busy.value = true
  const before = { labor_type: form.labor_type, start: form.effective_start_date }
  try {
    await createRate(buildRateBody(farm, form))
    await load()
    const prev = rates.value
      .filter((r) => r.labor_type === before.labor_type && r.effective_start_date < before.start)
      .sort((a, b) => b.effective_start_date.localeCompare(a.effective_start_date))[0]
    status.value = `표준일당을 등록했습니다.${prev?.effective_end_date ? ` 직전 단가의 적용종료일이 ${prev.effective_end_date}로 설정되었습니다.` : ''}`
    Object.assign(form, { labor_type: '', standard_daily_rate: '', effective_start_date: '' })
    closeAdd()
  } catch (e) {
    const v = describeError(e, ['labor_type', 'standard_daily_rate', 'effective_start_date'], 'effective_start_date')
    addErrors.value = v.fields
    addBanner.value = v.banner
  } finally {
    busy.value = false
  }
}

function toggleEnd() {
  endOpen.value = !endOpen.value
  endErrors.value = {}
  endBanner.value = ''
}
async function submitEnd() {
  const r = selected.value
  if (!r) return
  endBanner.value = ''
  endErrors.value = validateEnd(endForm, r)
  if (Object.keys(endErrors.value).length > 0) return
  busy.value = true
  try {
    await endRate(r.labor_rate_id, buildEndBody(endForm))
    endOpen.value = false
    Object.assign(endForm, { reason: '', end_date: '' })
    await load()
    status.value = '적용을 종료했습니다. 과거 작업일지의 인건비는 그대로입니다.'
  } catch (e) {
    const v = describeError(e, ['reason', 'end_date'])
    endErrors.value = v.fields
    endBanner.value = v.banner
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="lb-page">
    <h1>인력 표준단가 관리</h1>
    <p class="lb-lead">자가·가족·고용 인력의 표준일당(경영원가 산출용)과 하루 환산 시간을 관리합니다. 외주(도급)는 표준일당 대상이 아닙니다. 단가를 바꾸려면 새 적용시작일의 단가를 추가하세요.</p>
    <p v-if="status" class="lb-status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <HoursPanel @hours="perDay = $event" @status="status = $event" />
    <LaborGuide :per-day="perDay" />

    <form class="lb-filter" aria-label="표준단가 조회 조건" @submit.prevent="applyFilter">
      <div class="form-field">
        <label class="form-label" for="lb-f-type">인력 유형</label>
        <select id="lb-f-type" v-model="filter.type" class="form-control">
          <option value="">전체</option>
          <option v-for="t in RATE_TYPES" :key="t" :value="t">{{ laborTypeLabel(t) }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="lb-f-state">상태</label>
        <select id="lb-f-state" v-model="filter.state" class="form-control">
          <option value="">전체</option>
          <option value="current">적용 중</option>
          <option value="scheduled">적용 예정</option>
          <option value="ended">종료</option>
        </select>
      </div>
      <div class="lb-actions">
        <BaseButton type="submit">조회</BaseButton>
        <BaseButton weight="outline" @click="resetFilter">초기화</BaseButton>
      </div>
    </form>

    <div class="lb-split">
      <div class="lb-main">
        <div class="lb-bar">
          <span class="lb-hint">{{ shown.length }}건</span>
          <BaseButton v-if="canManage" :aria-expanded="addOpen ? 'true' : 'false'" @click="openAdd">단가 추가</BaseButton>
        </div>

        <section v-if="addOpen" class="lb-form" aria-label="단가 추가">
          <h2>단가 추가</h2>
          <form class="lb-fields" novalidate @submit.prevent="submitAdd">
            <fieldset>
              <legend>인력 유형</legend>
              <label v-for="t in RATE_TYPES" :key="t" class="lb-radio">
                <input v-model="form.labor_type" type="radio" name="lb-labor-type" :value="t" :aria-describedby="addErrors.labor_type ? 'lb-type-error' : undefined" />
                {{ laborTypeLabel(t) }}
              </label>
            </fieldset>
            <p v-if="addErrors.labor_type" id="lb-type-error" class="form-error-msg">{{ addErrors.labor_type }}</p>
            <div class="form-field">
              <label class="form-label form-label--required" for="lb-rate">표준일당(원)</label>
              <input id="lb-rate" v-model="form.standard_daily_rate" class="form-control" :class="{ 'is-error': !!addErrors.standard_daily_rate }" type="text" inputmode="numeric" autocomplete="off" aria-required="true" :aria-invalid="addErrors.standard_daily_rate ? 'true' : undefined" :aria-describedby="addErrors.standard_daily_rate ? 'lb-rate-error' : undefined" />
              <p v-if="addErrors.standard_daily_rate" id="lb-rate-error" class="form-error-msg">{{ addErrors.standard_daily_rate }}</p>
            </div>
            <div class="form-field">
              <label class="form-label form-label--required" for="lb-start">적용시작일</label>
              <input id="lb-start" v-model="form.effective_start_date" class="form-control" :class="{ 'is-error': !!addErrors.effective_start_date }" type="date" aria-required="true" :aria-invalid="addErrors.effective_start_date ? 'true' : undefined" :aria-describedby="addErrors.effective_start_date ? 'lb-start-error' : undefined" />
              <p v-if="addErrors.effective_start_date" id="lb-start-error" class="form-error-msg">{{ addErrors.effective_start_date }}</p>
            </div>
            <p v-if="showNotice" class="lb-notice">{{ notice.text }}</p>
            <ClosedAwareBanner v-if="addBanner" :text="addBanner" />
            <div class="lb-actions lb-actions--end">
              <BaseButton weight="outline" @click="closeAdd">돌아가기</BaseButton>
              <BaseButton type="submit" :loading="busy">등록</BaseButton>
            </div>
          </form>
        </section>

        <section class="lb-list" aria-label="표준단가 목록">
          <p v-if="loading" class="lb-empty" aria-busy="true">불러오는 중입니다.</p>
          <p v-else-if="shown.length === 0 && !loadError" class="lb-empty">
            표준 일당이 없습니다.
            <BaseButton v-if="canManage" weight="outline" @click="openAdd">단가 추가</BaseButton>
          </p>
          <table v-else-if="shown.length > 0" class="lb-table" role="table">
            <thead>
              <tr role="row">
                <th role="columnheader" scope="col">인력 유형</th>
                <th role="columnheader" scope="col" class="num">표준일당</th>
                <th role="columnheader" scope="col">적용시작일</th>
                <th role="columnheader" scope="col">적용종료일</th>
                <th role="columnheader" scope="col">상태</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in shown" :key="r.labor_rate_id" role="row" :class="{ 'is-selected': r.labor_rate_id === selectedId, 'is-ended': stateOf(r) === 'ended' }">
                <td role="cell" data-label="인력 유형">
                  <button type="button" class="lb-link" :aria-current="r.labor_rate_id === selectedId ? 'true' : undefined" @click="select(r.labor_rate_id)">{{ nameOf(r) }}</button>
                </td>
                <td role="cell" data-label="표준일당" class="num">{{ formatWon(r.standard_daily_rate) }}</td>
                <td role="cell" data-label="적용시작일">{{ r.effective_start_date }}</td>
                <td role="cell" data-label="적용종료일">{{ r.effective_end_date ?? '-' }}</td>
                <td role="cell" data-label="상태">
                  <span class="lb-badge" :class="{ 'lb-badge--on': stateOf(r) === 'current', 'lb-badge--warn': stateOf(r) === 'ending' || stateOf(r) === 'scheduled' }">{{ RATE_STATE_LABEL[stateOf(r)] }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </section>
      </div>

      <section v-if="selected && action" ref="panelRef" class="lb-panel" aria-label="표준단가 상세">
        <h2 tabindex="-1" data-panel-heading>{{ laborTypeLabel(selected.labor_type) }} 표준일당</h2>
        <dl class="lb-dl">
          <dt>인력 유형</dt>
          <dd>{{ laborTypeLabel(selected.labor_type) }}</dd>
          <dt>표준일당</dt>
          <dd>{{ formatWon(selected.standard_daily_rate) }}</dd>
          <dt>적용시작일</dt>
          <dd>{{ selected.effective_start_date }}</dd>
          <dt>적용종료일</dt>
          <dd>{{ selected.effective_end_date ?? '-' }}</dd>
          <dt>상태</dt>
          <dd>{{ RATE_STATE_LABEL[stateOf(selected)] }}</dd>
        </dl>
        <p class="lb-hint">기존 단가는 수정할 수 없습니다. 단가를 바꾸려면 단가 추가로 새 적용시작일의 단가를 등록하세요. 과거 작업일지의 인건비는 바뀌지 않습니다.</p>

        <div v-if="action.visible" class="lb-actions">
          <BaseButton intent="danger" weight="outline" :disabled="!action.enabled" :title="action.reason || undefined" :aria-expanded="action.enabled ? (endOpen ? 'true' : 'false') : undefined" @click="toggleEnd">적용 종료</BaseButton>
        </div>
        <p v-if="action.visible && !action.enabled" class="lb-hint">{{ action.reason }}</p>

        <form v-if="endOpen && action.enabled" class="lb-inline" novalidate @submit.prevent="submitEnd">
          <p class="lb-hint">적용 종료는 삭제가 아닙니다. 사유가 기록되고 과거 기록은 그대로 보존됩니다.</p>
          <div class="form-field">
            <label class="form-label form-label--required" for="lb-end-reason">종료 사유</label>
            <textarea id="lb-end-reason" v-model="endForm.reason" class="form-control" :class="{ 'is-error': !!endErrors.reason }" rows="3" aria-required="true" :aria-invalid="endErrors.reason ? 'true' : undefined" :aria-describedby="endErrors.reason ? 'lb-end-reason-error' : undefined" />
            <p v-if="endErrors.reason" id="lb-end-reason-error" class="form-error-msg">{{ endErrors.reason }}</p>
          </div>
          <div class="form-field">
            <label class="form-label" for="lb-end-date">종료일(비우면 오늘)</label>
            <input id="lb-end-date" v-model="endForm.end_date" class="form-control" :class="{ 'is-error': !!endErrors.end_date }" type="date" :aria-invalid="endErrors.end_date ? 'true' : undefined" :aria-describedby="endErrors.end_date ? 'lb-end-date-error' : undefined" />
            <p v-if="endErrors.end_date" id="lb-end-date-error" class="form-error-msg">{{ endErrors.end_date }}</p>
          </div>
          <ClosedAwareBanner v-if="endBanner" :text="endBanner" />
          <div class="lb-actions lb-actions--end">
            <BaseButton weight="outline" @click="toggleEnd">돌아가기</BaseButton>
            <BaseButton type="submit" intent="danger" :loading="busy">적용 종료 확정</BaseButton>
          </div>
        </form>
      </section>
    </div>
  </div>
</template>
