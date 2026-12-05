<script setup lang="ts">
// @trace FR-FIELD-04 FR-AUTH-02
// SCR-FIELD-02 필지 임대차 계약 관리 (PC, DOM-02). Spec: screen design Core v1.33 + API Core v1.26 section 2 (ADR-0115 pattern).
// Entry: the detail panel of a leased field in SCR-FIELD-01. Everything needs FIELD_LEASE_MANAGE (route guard; the API
// enforces again). 계약 등록은 임대 필지만 활성, 수정은 갱신 여부·종료일만(API PATCH), 취소는 사유 필수(삭제 아님).
// 기간이 지난 행은 '기간 종료' 배지, 취소된 계약은 읽기 전용이며 '취소 포함'으로만 보인다.
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import { useAccessStore } from '@/shell/access'
import InlineReason from '../components/InlineReason.vue'
import { cancelLease, createLease, listFields, listLeases, patchLease } from '../api'
import { describeError } from '../errors'
import {
  OWNERSHIP_LABEL,
  buildLeaseBody,
  buildLeasePatch,
  emptyLeaseForm,
  formFromLease,
  formatNumber,
  isPeriodOver,
  validateLeaseForm,
  type LeaseForm,
  type LeaseFormErrors,
} from '../rules'
import type { FieldRecord, LeaseRecord } from '../types'
import '../field.css'

const route = useRoute()
const access = useAccessStore()
const fieldId = computed(() => String(route.params.fieldId ?? ''))
const field = ref<FieldRecord | null>(null)
const leases = ref<LeaseRecord[]>([])
const loading = ref(true)
const loadError = ref('')
const includeCancelled = ref(false)
const status = ref('')
const selectedId = ref<string | null>(null)
const panel = ref<'none' | 'view' | 'create' | 'edit'>('none')
const cancelling = ref(false)
const form = reactive<LeaseForm>(emptyLeaseForm())
const clientErrors = ref<LeaseFormErrors>({})
const serverErrors = ref<Record<string, string>>({})
const banner = ref('')
const reasonError = ref('')
const busy = ref(false)
const panelRef = ref<HTMLElement | null>(null)
const now = new Date()

const selected = computed(() => leases.value.find((l) => l.lease_contract_id === selectedId.value) ?? null)
const leased = computed(() => field.value?.ownership_type === 'LEASED')
const NOT_LEASED = '임대 필지(소유형태 임대)에만 계약을 등록할 수 있습니다.'
const contextText = computed(() =>
  field.value ? `필지 ${field.value.field_code} ${field.value.name} (${field.value.ownership_type ? OWNERSHIP_LABEL[field.value.ownership_type] : '-'})` : '',
)

let token = 0
async function load() {
  const farm = access.activeFarmId
  if (!farm || !fieldId.value) return
  const mine = ++token
  loading.value = true
  loadError.value = ''
  try {
    const [fields, list] = await Promise.all([listFields(farm, true), listLeases(fieldId.value, includeCancelled.value)])
    if (mine !== token) return
    field.value = fields.find((f) => f.field_id === fieldId.value) ?? null
    if (!field.value) loadError.value = '필지를 찾을 수 없습니다.'
    leases.value = list
    if (selectedId.value && !list.some((l) => l.lease_contract_id === selectedId.value)) {
      selectedId.value = null
      panel.value = 'none'
    }
  } catch (e) {
    if (mine === token) loadError.value = describeError(e, []).banner
  } finally {
    if (mine === token) loading.value = false
  }
}
watch([() => access.activeFarmId, fieldId, includeCancelled], () => void load(), { immediate: true })

async function focusHeading() {
  await nextTick()
  panelRef.value?.querySelector<HTMLElement>('[data-panel-heading]')?.focus()
}
function clearMessages() {
  status.value = ''
  banner.value = ''
  clientErrors.value = {}
  serverErrors.value = {}
  reasonError.value = ''
  cancelling.value = false
}
function select(l: LeaseRecord) {
  clearMessages()
  selectedId.value = l.lease_contract_id
  panel.value = 'view'
  void focusHeading()
}
function startCreate() {
  clearMessages()
  Object.assign(form, emptyLeaseForm())
  panel.value = 'create'
  void focusHeading()
}
function startEdit() {
  if (!selected.value) return
  clearMessages()
  Object.assign(form, formFromLease(selected.value))
  panel.value = 'edit'
  void focusHeading()
}
function closeForm() {
  clearMessages()
  panel.value = selected.value ? 'view' : 'none'
}

const err = (k: keyof LeaseForm) => clientErrors.value[k] ?? serverErrors.value[k]
const state = (k: keyof LeaseForm) => (err(k) ? 'error' : 'default')
const KEYS = ['lessor_name', 'contract_start_date', 'contract_end_date', 'rent_amount', 'is_renewed', 'reason']

async function save() {
  clientErrors.value = validateLeaseForm(form, panel.value === 'edit' ? 'edit' : 'create', panel.value === 'edit' ? (selected.value ?? undefined) : undefined)
  serverErrors.value = {}
  banner.value = ''
  if (Object.keys(clientErrors.value).length > 0) return
  busy.value = true
  try {
    if (panel.value === 'create') {
      await createLease(fieldId.value, buildLeaseBody(form))
      status.value = '계약을 등록했습니다.'
      panel.value = 'none'
    } else if (selected.value) {
      const patch = buildLeasePatch(selected.value, form)
      if (Object.keys(patch).length === 0) {
        status.value = '변경된 내용이 없습니다.'
        panel.value = 'view'
        return
      }
      await patchLease(selected.value.lease_contract_id, patch)
      status.value = '계약을 수정했습니다.'
      panel.value = 'view'
    }
    await load()
  } catch (e) {
    const v = describeError(e, KEYS)
    serverErrors.value = v.fields
    banner.value = v.banner
  } finally {
    busy.value = false
  }
}

async function confirmCancel(reason: string) {
  if (!selected.value) return
  busy.value = true
  banner.value = ''
  reasonError.value = ''
  try {
    await cancelLease(selected.value.lease_contract_id, reason)
    status.value = '계약을 취소했습니다.'
    cancelling.value = false
    panel.value = 'none'
    selectedId.value = null
    await load()
  } catch (e) {
    const v = describeError(e, ['reason'])
    reasonError.value = v.fields.reason ?? ''
    banner.value = v.banner
  } finally {
    busy.value = false
  }
}

const stateText = (l: LeaseRecord) => (l.cancelled_at ? '취소됨' : isPeriodOver(l.contract_end_date, now) ? '기간 종료' : '유효')
</script>

<template>
  <div class="fld-page">
    <nav class="fld-crumb" aria-label="경로">
      <ol>
        <li><RouterLink to="/fields">필지 관리</RouterLink></li>
        <li aria-current="page">임대차 계약</li>
      </ol>
    </nav>
    <h1>임대차 계약</h1>
    <p v-if="contextText" class="fld-lead">{{ contextText }}</p>
    <p class="fld-lead">임대 필지의 계약 이력(임대인·계약 기간·임차료·갱신 여부)을 관리합니다. 필지마다 여러 계약을 둘 수 있습니다.</p>
    <p v-if="status" class="fld-status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <div class="fld-split">
      <section class="fld-list" aria-label="계약 목록">
        <div class="fld-list__bar">
          <label class="fld-check"><input v-model="includeCancelled" type="checkbox" /> 취소 포함</label>
          <BaseButton :disabled="!field || !leased" :title="field && !leased ? NOT_LEASED : undefined" aria-describedby="lease-create-hint" @click="startCreate">계약 등록</BaseButton>
        </div>
        <p v-if="field && !leased" id="lease-create-hint" class="fld-hint">{{ NOT_LEASED }}</p>

        <p v-if="loading" class="fld-empty" aria-busy="true">불러오는 중입니다.</p>
        <p v-else-if="leases.length === 0 && !loadError" class="fld-empty">임대 계약이 없습니다. 위의 계약 등록 버튼으로 추가하세요.</p>
        <table v-else-if="leases.length > 0" class="fld-table">
          <thead>
            <tr>
              <th scope="col">임대인</th>
              <th scope="col">계약시작일</th>
              <th scope="col">계약종료일</th>
              <th scope="col" class="num">임차료(원)</th>
              <th scope="col">갱신 여부</th>
              <th scope="col">상태</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="l in leases" :key="l.lease_contract_id" :class="{ 'is-selected': l.lease_contract_id === selectedId, 'is-cancelled': !!l.cancelled_at }">
              <td data-label="임대인">
                <button type="button" class="fld-link" :aria-current="l.lease_contract_id === selectedId ? 'true' : undefined" @click="select(l)">{{ l.lessor_name || '(임대인 없음)' }}</button>
              </td>
              <td data-label="계약시작일">{{ l.contract_start_date }}</td>
              <td data-label="계약종료일">{{ l.contract_end_date ?? '-' }}</td>
              <td data-label="임차료(원)" class="num">{{ formatNumber(l.rent_amount) }}</td>
              <td data-label="갱신 여부">{{ l.is_renewed ? '갱신' : '미갱신' }}</td>
              <td data-label="상태"><span class="fld-badge" :class="{ 'fld-badge--warn': stateText(l) === '기간 종료' }">{{ stateText(l) }}</span></td>
            </tr>
          </tbody>
        </table>
      </section>

      <section v-if="panel !== 'none'" ref="panelRef" class="fld-panel" aria-label="계약 상세">
        <form v-if="panel === 'create' || panel === 'edit'" class="fld-form" novalidate @submit.prevent="save">
          <h2 tabindex="-1" data-panel-heading>{{ panel === 'create' ? '계약 등록' : '계약 수정' }}</h2>
          <p v-if="panel === 'edit'" class="fld-hint">수정할 수 있는 항목은 계약종료일과 갱신 여부입니다.</p>
          <BaseBanner v-if="banner" tone="danger">{{ banner }}</BaseBanner>
          <BaseInput id="ls-lessor" v-model="form.lessor_name" label="임대인" required :state="panel === 'edit' ? 'locked' : state('lessor_name')" :error-message="err('lessor_name')" locked-message="등록 후에는 수정할 수 없습니다." autocomplete="off" />
          <div class="form-field">
            <label class="form-label form-label--required" for="ls-start">계약시작일</label>
            <input id="ls-start" v-model="form.contract_start_date" type="date" class="form-control" :class="{ 'is-error': !!err('contract_start_date'), 'is-locked': panel === 'edit' }" :readonly="panel === 'edit'" aria-required="true" :aria-invalid="err('contract_start_date') ? 'true' : undefined" :aria-describedby="err('contract_start_date') ? 'ls-start-error' : undefined" />
            <p v-if="err('contract_start_date')" id="ls-start-error" class="form-error-msg">{{ err('contract_start_date') }}</p>
          </div>
          <div class="form-field">
            <label class="form-label form-label--required" for="ls-end">계약종료일</label>
            <input id="ls-end" v-model="form.contract_end_date" type="date" class="form-control" :class="{ 'is-error': !!err('contract_end_date') }" aria-required="true" :aria-invalid="err('contract_end_date') ? 'true' : undefined" :aria-describedby="err('contract_end_date') ? 'ls-end-error' : undefined" />
            <p v-if="err('contract_end_date')" id="ls-end-error" class="form-error-msg">{{ err('contract_end_date') }}</p>
          </div>
          <BaseInput id="ls-rent" v-model="form.rent_amount" label="임차료(원)" required inputmode="numeric" :state="panel === 'edit' ? 'locked' : state('rent_amount')" :error-message="err('rent_amount')" locked-message="등록 후에는 수정할 수 없습니다." />
          <label class="fld-check"><input v-model="form.is_renewed" type="checkbox" /> 갱신 여부</label>
          <BaseInput v-if="panel === 'edit'" id="ls-reason" v-model="form.reason" label="변경 사유" required :state="state('reason')" :error-message="err('reason')" helper-text="필수. 변경 이력(audit_log)에 사유로 남습니다." autocomplete="off" />
          <div class="fld-actions fld-actions--end">
            <BaseButton weight="outline" @click="closeForm">취소</BaseButton>
            <BaseButton type="submit" :loading="busy">저장</BaseButton>
          </div>
        </form>

        <template v-else-if="panel === 'view' && selected">
          <h2 tabindex="-1" data-panel-heading>{{ selected.lessor_name || '계약' }}</h2>
          <dl class="fld-dl">
            <dt>임대인</dt>
            <dd>{{ selected.lessor_name || '-' }}</dd>
            <dt>계약시작일</dt>
            <dd>{{ selected.contract_start_date }}</dd>
            <dt>계약종료일</dt>
            <dd>{{ selected.contract_end_date ?? '-' }}</dd>
            <dt>임차료(원)</dt>
            <dd>{{ formatNumber(selected.rent_amount) }}</dd>
            <dt>갱신 여부</dt>
            <dd>{{ selected.is_renewed ? '갱신' : '미갱신' }}</dd>
            <dt>상태</dt>
            <dd>{{ selected.cancelled_at ? `취소됨(사유: ${selected.cancel_reason ?? '-'})` : stateText(selected) }}</dd>
          </dl>
          <template v-if="!selected.cancelled_at">
            <div class="fld-actions">
              <BaseButton @click="startEdit">계약 수정</BaseButton>
              <BaseButton weight="outline" intent="danger" :aria-expanded="cancelling ? 'true' : 'false'" @click="cancelling = !cancelling">계약 취소</BaseButton>
            </div>
            <InlineReason
              v-if="cancelling"
              :key="selected.lease_contract_id"
              id="lease-cancel-reason"
              label="계약 취소 사유"
              confirm-label="계약 취소 확정"
              note="계약 취소는 삭제가 아닙니다. 사유가 기록되고 기본 목록에서 숨겨집니다."
              :busy="busy"
              :error="banner"
              :reason-error="reasonError"
              @confirm="confirmCancel"
              @back="cancelling = false"
            />
          </template>
        </template>
      </section>
    </div>
  </div>
</template>
