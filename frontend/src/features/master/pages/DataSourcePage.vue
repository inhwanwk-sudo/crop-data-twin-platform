<script setup lang="ts">
// @trace FR-MASTER-03 FR-DATASRC-01 FR-DATASRC-02
// SCR-MASTER-04 외부데이터 소스 관리 (PC). Spec: screen design Core v1.33 + Extended v1.15, API Extended v1.10 section 7; ADR-0002/0056/0115, DATA_SOURCE_LICENSE_POLICY. Registers where a public dataset
// comes from and under which license; MANUAL entry only, nothing is synced from any source. Since WO-427 (FR-DATASRC-01) the MVP-Extended fields are ACTIVE and required: 이용범위, 확인일 (PastOnly),
// 제한사항. The review status has four values shown as a badge with its text (검토 대기 / 제한 사용 / 사용 가능 / 사용 금지, FR-DATASRC-02); default PENDING_REVIEW (ADR-0056). A re-check ("수정") is a
// PATCH with the CHANGED fields: the dialog shows before/after and needs a reason; 사용 금지 needs a reason too (never a delete, ADR-0019). Online only: offline the save is blocked with the reason
// and the input stays; after an unanswered attempt the retry first looks for what the attempt may have stored, so nothing is registered or changed twice.
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { isApiError } from '@/api'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import ChangeConfirmDialog from '@/features/market_risk/components/ChangeConfirmDialog.vue'
import DateField from '@/features/market_risk/components/DateField.vue'
import SourceBadge from '@/features/market_risk/components/SourceBadge.vue'
import { OFFLINE_REASON } from '@/features/market_risk/errors'
import { useOnline } from '@/features/market_risk/online'
import { todayKst } from '@/features/market_risk/rules'
import '@/features/market_risk/market_risk.css'
import { useAccessStore } from '@/shell/access'
import FormSelect from '../components/FormSelect.vue'
import MasterLayout from '../components/MasterLayout.vue'
import { createSource, listSources, patchSource } from '../api'
import {
  SOURCE_STATUSES,
  SOURCE_STATUS_LABEL,
  emptySourceExt,
  serverError,
  sourceChangeRows,
  sourceCreateBodyExt,
  sourceEditFormOf,
  sourcePatchOf,
  validateSourceEdit,
  validateSourceExt,
  type FormErrors,
  type SourceEditForm,
  type SourceFormExt,
} from '../rules'
import type { DataSource } from '../types'

type Panel = { mode: 'view'; id: string } | { mode: 'create' } | { mode: 'edit'; id: string } | null

const access = useAccessStore()
const online = useOnline()
const canManage = computed(() => access.can('DATA_SOURCE_MANAGE'))
const today = todayKst()

const sources = ref<DataSource[]>([])
const loading = ref(true)
const loadError = ref('')
const status = ref('')
const saving = ref(false)
const panel = ref<Panel>(null)
const form = reactive<SourceFormExt>(emptySourceExt())
const editForm = reactive<SourceEditForm>({ license_type: '', usage_scope: '', checked_at: '', restriction_note: '', review_status: 'PENDING_REVIEW' })
const errors = ref<FormErrors>({})
const formError = ref('')
const info = ref('')
const submitted = ref(false)
const networkFailed = ref(false)
const knownIds = ref<Set<string> | null>(null)
const headingRef = ref<HTMLElement | null>(null)

// dialogs: re-check (before/after + reason) and 사용 금지 (reason)
const checkOpen = ref(false)
const checkPatch = ref<Record<string, unknown>>({})
const checkBusy = ref(false)
const checkError = ref('')
const checkNetwork = ref(false)
const banOpen = ref(false)
const banBusy = ref(false)
const banError = ref('')
const banNetwork = ref(false)

const selected = computed(() => (panel.value && (panel.value.mode === 'view' || panel.value.mode === 'edit') ? (sources.value.find((s) => s.source_id === (panel.value as { id: string }).id) ?? null) : null))
const statusOptions = SOURCE_STATUSES.map((s) => ({ value: s, label: SOURCE_STATUS_LABEL[s] }))
const clientErrors = computed(() => (panel.value?.mode === 'edit' ? validateSourceEdit(editForm, today) : validateSourceExt(form, today)))
const shown = computed<FormErrors>(() => ({ ...errors.value, ...(submitted.value ? clientErrors.value : {}) }))
const rows = computed(() => (selected.value ? sourceChangeRows(selected.value, checkPatch.value) : []))
const fieldState = (k: string) => (shown.value[k] ? 'error' : 'default')

async function focusHeading() {
  await nextTick()
  headingRef.value?.focus()
}
async function load() {
  loading.value = true
  loadError.value = ''
  try {
    sources.value = await listSources()
  } catch (e) {
    loadError.value = isApiError(e) && e.message ? e.message : '목록을 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.'
  } finally {
    loading.value = false
  }
}
onMounted(load)

function reset() {
  errors.value = {}
  formError.value = ''
  info.value = ''
  submitted.value = false
  networkFailed.value = false
  knownIds.value = null
}
function startCreate() {
  Object.assign(form, emptySourceExt())
  reset()
  status.value = ''
  panel.value = { mode: 'create' }
  void focusHeading()
}
function show(s: DataSource) {
  reset()
  panel.value = { mode: 'view', id: s.source_id }
  void focusHeading()
}
function startEdit(s: DataSource) {
  Object.assign(editForm, sourceEditFormOf(s))
  reset()
  status.value = ''
  panel.value = { mode: 'edit', id: s.source_id }
  void focusHeading()
}
function cancel() {
  const id = panel.value && panel.value.mode === 'edit' ? panel.value.id : null
  reset()
  panel.value = id ? { mode: 'view', id } : null
}

const sameSource = (s: DataSource): boolean => s.source_org === form.source_org.trim() && s.source_name === form.source_name.trim() && (s.source_url ?? '') === form.source_url.trim()
async function save() {
  status.value = ''
  formError.value = ''
  submitted.value = true
  if (Object.keys(clientErrors.value).length > 0) return
  if (!online.value) return
  saving.value = true
  try {
    if (knownIds.value === null) knownIds.value = new Set(sources.value.map((s) => s.source_id))
    if (networkFailed.value) {
      // an unanswered attempt may have been stored: look before sending again
      const fresh = await listSources()
      sources.value = fresh
      if (fresh.some((s) => !knownIds.value?.has(s.source_id) && sameSource(s))) {
        finishCreate()
        return
      }
    }
    await createSource(sourceCreateBodyExt(form))
    finishCreate()
    await load()
  } catch (e) {
    const s = serverError(isApiError(e) ? e : null, ['source_org', 'source_name', 'source_url', 'license_type', 'usage_scope', 'checked_at', 'restriction_note', 'review_status'])
    errors.value = s.fields
    formError.value = s.message
    networkFailed.value = !isApiError(e) || e.status === 0
    if (networkFailed.value) formError.value = '저장하지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요. 입력한 내용은 그대로 남아 있습니다.'
  } finally {
    saving.value = false
  }
}
function finishCreate() {
  status.value = '데이터 소스를 등록했습니다.'
  panel.value = null
  reset()
}

function review() {
  submitted.value = true
  info.value = ''
  if (!selected.value || Object.keys(clientErrors.value).length > 0) return
  const p = sourcePatchOf(selected.value, editForm)
  if (Object.keys(p).length === 0) {
    info.value = '변경한 내용이 없습니다.'
    return
  }
  checkPatch.value = p
  checkError.value = ''
  checkNetwork.value = false
  checkOpen.value = true
}
/** The source already holds every intended value: the earlier, unanswered attempt was applied. */
function holds(s: DataSource, p: Record<string, unknown>): boolean {
  const cur = s as unknown as Record<string, unknown>
  return Object.entries(p).every(([k, v]) => String(cur[k] ?? '').slice(0, k === 'checked_at' ? 10 : undefined) === String(v))
}
async function confirmCheck(reason: string) {
  const s = selected.value
  if (!s) return
  checkBusy.value = true
  checkError.value = ''
  try {
    if (checkNetwork.value) {
      const fresh = await listSources()
      sources.value = fresh
      const now = fresh.find((x) => x.source_id === s.source_id)
      if (now && holds(now, checkPatch.value)) {
        doneCheck(s.source_id)
        return
      }
    }
    await patchSource(s.source_id, checkPatch.value, reason)
    await load()
    doneCheck(s.source_id)
  } catch (e) {
    const v = serverError(isApiError(e) ? e : null, ['reason'])
    checkNetwork.value = !isApiError(e) || e.status === 0
    checkError.value = checkNetwork.value ? '저장하지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요. 입력한 내용은 그대로 남아 있습니다.' : v.fields.reason || v.message
  } finally {
    checkBusy.value = false
  }
}
function doneCheck(id: string) {
  checkOpen.value = false
  status.value = '재확인 결과를 기록했습니다.'
  reset()
  panel.value = { mode: 'view', id }
}
function openBan() {
  banError.value = ''
  banNetwork.value = false
  banOpen.value = true
}
async function confirmBan(reason: string) {
  const s = selected.value
  if (!s) return
  banBusy.value = true
  banError.value = ''
  try {
    if (banNetwork.value) {
      const fresh = await listSources()
      sources.value = fresh
      if (fresh.find((x) => x.source_id === s.source_id)?.review_status === 'PROHIBITED') {
        doneBan()
        return
      }
    }
    await patchSource(s.source_id, { review_status: 'PROHIBITED' }, reason)
    await load()
    doneBan()
  } catch (e) {
    const v = serverError(isApiError(e) ? e : null, ['reason'])
    banNetwork.value = !isApiError(e) || e.status === 0
    banError.value = banNetwork.value ? '저장하지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요. 입력한 내용은 그대로 남아 있습니다.' : v.fields.reason || v.message
  } finally {
    banBusy.value = false
  }
}
function doneBan() {
  banOpen.value = false
  status.value = '출처를 사용 금지로 바꿨습니다. 새 선택 목록에서는 빠지고 과거 기록은 그대로 남습니다.'
}
</script>

<template>
  <MasterLayout title="외부데이터 소스 관리" lead="외부 공공데이터의 출처와 라이선스 조건을 등록하고 검토 상태를 관리합니다. 지금은 수동 등록만 하며, 어떤 출처에서도 데이터를 자동으로 가져오지 않습니다.">
    <p v-if="!canManage" class="master-note">조회 전용입니다. 등록은 외부데이터 소스 관리 권한(농장 대표·시스템 관리자)이 필요합니다.</p>
    <p v-if="status" class="master-status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <div class="master-split">
      <section class="master-list" aria-label="데이터 소스 목록" tabindex="0">
        <div class="master-toolbar">
          <span />
          <BaseButton v-if="canManage" @click="startCreate">소스 추가</BaseButton>
        </div>
        <p v-if="loading" class="master-empty" aria-busy="true">불러오는 중입니다.</p>
        <p v-else-if="sources.length === 0" class="master-empty">등록된 항목이 없습니다.</p>
        <table v-else class="master-table">
          <thead>
            <tr>
              <th scope="col">제공기관</th>
              <th scope="col">데이터명</th>
              <th scope="col">라이선스 유형</th>
              <th scope="col">검토상태</th>
              <th scope="col">확인일</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="s in sources" :key="s.source_id" :class="{ 'is-selected': selected?.source_id === s.source_id, 'is-inactive': s.review_status === 'PROHIBITED' }">
              <td data-label="제공기관">{{ s.source_org }}</td>
              <td data-label="데이터명">
                <button type="button" class="master-link" :aria-current="selected?.source_id === s.source_id ? 'true' : undefined" @click="show(s)">{{ s.source_name }}</button>
              </td>
              <td data-label="라이선스 유형">{{ s.license_type ?? '-' }}</td>
              <td data-label="검토상태"><SourceBadge :source="s" /></td>
              <td data-label="확인일">{{ s.checked_at ?? '-' }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section v-if="panel" class="master-detail" aria-label="데이터 소스 상세" tabindex="0">
        <template v-if="panel.mode === 'view' && selected">
          <h2 ref="headingRef" tabindex="-1">{{ selected.source_name }}</h2>
          <BaseBanner v-if="selected.review_status === 'PROHIBITED'" tone="danger">이 출처는 사용 금지입니다. 데이터를 수집하거나 화면에 쓰지 않으며, 새 기록의 출처로 고를 수 없습니다.</BaseBanner>
          <p><SourceBadge :source="selected" /></p>
          <dl class="master-dl">
            <dt>제공기관</dt>
            <dd>{{ selected.source_org }}</dd>
            <dt>데이터명</dt>
            <dd>{{ selected.source_name }}</dd>
            <dt>출처 URL</dt>
            <dd>{{ selected.source_url ?? '-' }}</dd>
            <dt>라이선스 유형</dt>
            <dd>{{ selected.license_type ?? '-' }}</dd>
            <dt>검토상태</dt>
            <dd>{{ SOURCE_STATUS_LABEL[selected.review_status] }}</dd>
            <dt>이용범위</dt>
            <dd>{{ selected.usage_scope ?? '-' }}</dd>
            <dt>확인일</dt>
            <dd>{{ selected.checked_at ?? '-' }}</dd>
            <dt>제한사항</dt>
            <dd>{{ selected.restriction_note ?? '-' }}</dd>
          </dl>
          <div v-if="canManage" class="master-actions">
            <BaseButton v-if="selected.review_status !== 'PROHIBITED'" weight="outline" intent="danger" @click="openBan">사용 금지</BaseButton>
            <BaseButton @click="startEdit(selected)">수정</BaseButton>
          </div>
        </template>

        <form v-else-if="panel.mode === 'edit' && selected && canManage" class="master-form" novalidate @submit.prevent="review">
          <h2 ref="headingRef" tabindex="-1">{{ selected.source_name }} 재확인</h2>
          <p class="master-reason">제공기관·데이터명·출처 URL은 바꿀 수 없습니다. 바꾸는 내용은 변경 전후를 확인하고 사유를 남깁니다.</p>
          <BaseInput id="e-source-license" v-model="editForm.license_type" label="라이선스 유형" required :state="fieldState('license_type')" :error-message="shown.license_type" />
          <BaseInput id="e-source-scope" v-model="editForm.usage_scope" label="이용범위" required :state="fieldState('usage_scope')" :error-message="shown.usage_scope" />
          <DateField id="e-source-checked" v-model="editForm.checked_at" label="확인일" required :max="today" :error-message="shown.checked_at" />
          <BaseInput id="e-source-note" v-model="editForm.restriction_note" label="제한사항" required :state="fieldState('restriction_note')" :error-message="shown.restriction_note" />
          <FormSelect id="e-source-status" v-model="editForm.review_status" label="검토상태" required :options="statusOptions" />
          <p v-if="info" class="master-reason" role="status">{{ info }}</p>
          <div class="master-form__actions">
            <BaseButton weight="outline" @click="cancel">취소</BaseButton>
            <BaseButton type="submit">변경 내용 확인</BaseButton>
          </div>
        </form>

        <form v-else-if="panel.mode === 'create' && canManage" class="master-form" novalidate @submit.prevent="save">
          <h2 ref="headingRef" tabindex="-1">데이터 소스 등록</h2>
          <BaseBanner v-if="formError" tone="danger">{{ formError }}</BaseBanner>
          <BaseInput id="f-source-org" v-model="form.source_org" label="제공기관" required :state="fieldState('source_org')" :error-message="shown.source_org" />
          <BaseInput id="f-source-name" v-model="form.source_name" label="데이터명" required :state="fieldState('source_name')" :error-message="shown.source_name" />
          <BaseInput id="f-source-url" v-model="form.source_url" label="출처 URL" required :state="fieldState('source_url')" :error-message="shown.source_url" />
          <BaseInput id="f-source-license" v-model="form.license_type" label="라이선스 유형" required :state="fieldState('license_type')" :error-message="shown.license_type" helper-text="예: 공공누리 1유형. 약관을 확인한 값을 적습니다." />
          <BaseInput id="f-source-scope" v-model="form.usage_scope" label="이용범위" required :state="fieldState('usage_scope')" :error-message="shown.usage_scope" helper-text="이 출처의 데이터를 어디까지 쓸 수 있는지 적습니다." />
          <DateField id="f-source-checked" v-model="form.checked_at" label="확인일" required :max="today" :error-message="shown.checked_at" helper-text="라이선스를 확인한 날짜입니다." />
          <BaseInput id="f-source-note" v-model="form.restriction_note" label="제한사항" required :state="fieldState('restriction_note')" :error-message="shown.restriction_note" />
          <FormSelect id="f-source-status" v-model="form.review_status" label="검토상태" required :options="statusOptions" :error-message="shown.review_status" helper-text="처음 등록하는 출처는 '검토 대기'가 기본입니다." />
          <p v-if="!online" id="f-source-offline" class="master-reason" role="status">{{ OFFLINE_REASON }}</p>
          <div class="master-form__actions">
            <BaseButton weight="outline" @click="cancel">취소</BaseButton>
            <BaseButton type="submit" :loading="saving" :disabled="!online" :aria-describedby="online ? undefined : 'f-source-offline'">{{ networkFailed ? '다시 시도' : '저장' }}</BaseButton>
          </div>
        </form>
      </section>
    </div>

    <ChangeConfirmDialog
      :open="checkOpen"
      title="정정 사유 확인"
      confirm-label="정정 저장"
      :rows="rows"
      :busy="checkBusy"
      :error="checkError"
      :network="checkNetwork"
      :blocked="online ? '' : OFFLINE_REASON"
      @confirm="confirmCheck"
      @cancel="checkOpen = false"
    />
    <ChangeConfirmDialog
      :open="banOpen"
      title="사용 금지"
      confirm-label="사용 금지"
      danger
      message="삭제가 아니라 사용을 멈추는 처리입니다. 과거 기록은 그대로 남고, 새 기록의 출처 선택 목록에서만 빠집니다. 사유가 변경 이력에 기록됩니다."
      :busy="banBusy"
      :error="banError"
      :network="banNetwork"
      :blocked="online ? '' : OFFLINE_REASON"
      @confirm="confirmBan"
      @cancel="banOpen = false"
    />
  </MasterLayout>
</template>
