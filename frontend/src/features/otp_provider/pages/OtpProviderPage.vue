<script setup lang="ts">
// @trace FR-AUTH-27
// SCR-MASTER-05 OTP 발송 사업자 관리 (PC, SYS_ADMIN only, no farm context). PC standard shell: change history (left) + detail
// panel (right); no row buttons, every action lives in the panel (ADR-0115). A sender change is a NEW row with a new start date
// (the previous active row ends in the same request, ADR-0054 pattern C); the sender name cannot be edited; nothing is deleted.
// The active row's notice is what the sign-up screen shows. Without an active row a warning banner is shown.
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import '@/features/account/account.css'
import { createProvider, listProviders, patchProvider } from '../api'
import {
  createBody,
  editBody,
  emptyCreate,
  mapSaveError,
  validateCreate,
  validateEdit,
  validateEnd,
  type CreateForm,
  type EditForm,
  type EndForm,
  type FormErrors,
  type OtpProvider,
} from '../rules'

type Panel = { mode: 'view'; id: string } | { mode: 'create' } | { mode: 'edit'; id: string } | { mode: 'end'; id: string } | null

const rows = ref<OtpProvider[]>([])
const loading = ref(true)
const loadError = ref('')
const panel = ref<Panel>(null)
const status = ref('')
const formError = ref('')
const errors = ref<FormErrors>({})
const saving = ref(false)
const headingRef = ref<HTMLElement | null>(null)
const createForm = reactive<CreateForm>(emptyCreate())
const editForm = reactive<EditForm>({ entrustment_notice: '', notice_version: '', reason: '' })
const endForm = reactive<EndForm>({ effective_end_date: '', reason: '' })

const selected = computed(() => {
  const p = panel.value
  return p && p.mode !== 'create' ? (rows.value.find((r) => r.provider_id === p.id) ?? null) : null
})
const hasActive = computed(() => rows.value.some((r) => r.is_active))

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    rows.value = await listProviders()
  } catch {
    loadError.value = '사업자 목록을 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.'
  } finally {
    loading.value = false
  }
}
onMounted(load)

async function focusHeading() {
  await nextTick()
  headingRef.value?.focus()
}
function clearMessages() {
  status.value = ''
  formError.value = ''
  errors.value = {}
}

function showDetail(r: OtpProvider) {
  clearMessages()
  panel.value = { mode: 'view', id: r.provider_id }
  void focusHeading()
}
function startCreate() {
  clearMessages()
  Object.assign(createForm, emptyCreate())
  panel.value = { mode: 'create' }
  void focusHeading()
}
function startEdit() {
  const r = selected.value
  if (!r) return
  clearMessages()
  Object.assign(editForm, { entrustment_notice: r.entrustment_notice, notice_version: r.notice_version, reason: '' })
  panel.value = { mode: 'edit', id: r.provider_id }
  void focusHeading()
}
function startEnd() {
  const r = selected.value
  if (!r) return
  clearMessages()
  Object.assign(endForm, { effective_end_date: '', reason: '' })
  panel.value = { mode: 'end', id: r.provider_id }
  void focusHeading()
}
function cancelForm() {
  const p = panel.value
  clearMessages()
  panel.value = p && p.mode !== 'create' ? { mode: 'view', id: p.id } : null
}

async function submitRequest(run: () => Promise<OtpProvider>, done: (saved: OtpProvider) => string) {
  saving.value = true
  formError.value = ''
  try {
    const saved = await run()
    const text = done(saved)
    await load()
    panel.value = { mode: 'view', id: saved.provider_id }
    status.value = text
    void focusHeading()
  } catch (e) {
    const f = mapSaveError(e)
    errors.value = f.fields
    formError.value = f.message
    if (f.reload) await load()
  } finally {
    saving.value = false
  }
}

async function saveCreate() {
  errors.value = validateCreate(createForm)
  if (Object.keys(errors.value).length > 0) return
  const hadActive = hasActive.value
  await submitRequest(
    () => createProvider(createBody(createForm)),
    () => (hadActive ? '사업자를 변경 등록했습니다. 직전 사업자의 적용이 자동 종료되었습니다.' : '사업자를 등록했습니다.'),
  )
}

async function saveEdit() {
  const r = selected.value
  if (!r) return
  errors.value = validateEdit(editForm, r)
  if (Object.keys(errors.value).length > 0) return
  await submitRequest(() => patchProvider(r.provider_id, editBody(editForm, r)), () => '고지를 수정했습니다.')
}

async function saveEnd() {
  const r = selected.value
  if (!r) return
  errors.value = validateEnd(endForm, r.effective_start_date)
  if (Object.keys(errors.value).length > 0) return
  await submitRequest(
    () => patchProvider(r.provider_id, { effective_end_date: endForm.effective_end_date, reason: endForm.reason.trim() }),
    () => '적용을 종료했습니다.',
  )
}

const err = (k: string) => errors.value[k]
const st = (k: string) => (errors.value[k] ? 'error' : 'default')
</script>

<template>
  <div class="acc-page">
    <h1>OTP 발송 사업자 관리</h1>
    <p class="acc-lead">문자 OTP 발송 사업자와 개인정보 처리 위탁 고지를 관리합니다. 현재 적용 중인 고지가 회원가입 화면에 표시됩니다. 삭제는 없으며 변경은 새 적용 시작일 행으로 등록합니다.</p>
    <p v-if="status" class="acc-status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>
    <BaseBanner v-else-if="!loading && !hasActive" tone="warning">적용 중인 OTP 발송 사업자가 없습니다. 회원가입 화면의 위탁 고지가 표시되지 않습니다.</BaseBanner>

    <div class="acc-split">
      <section class="acc-list" aria-label="사업자 변경 이력">
        <div class="acc-list__bar">
          <BaseButton @click="startCreate">사업자 변경 등록</BaseButton>
        </div>
        <p v-if="loading" class="acc-empty" aria-busy="true">불러오는 중입니다.</p>
        <p v-else-if="rows.length === 0" class="acc-empty">등록된 사업자가 없습니다. [사업자 변경 등록]으로 첫 사업자를 등록하세요.</p>
        <table v-else class="acc-table">
          <thead>
            <tr>
              <th scope="col">사업자명</th>
              <th scope="col">고지 버전</th>
              <th scope="col">적용 시작일</th>
              <th scope="col">적용 종료일</th>
              <th scope="col">상태</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in rows" :key="r.provider_id" :class="{ 'is-selected': selected?.provider_id === r.provider_id }">
              <td data-label="사업자명">
                <button type="button" class="acc-link" :aria-current="selected?.provider_id === r.provider_id ? 'true' : undefined" @click="showDetail(r)">{{ r.provider_name }}</button>
              </td>
              <td data-label="고지 버전">{{ r.notice_version }}</td>
              <td data-label="적용 시작일">{{ r.effective_start_date }}</td>
              <td data-label="적용 종료일">{{ r.effective_end_date ?? '-' }}</td>
              <td data-label="상태"><span class="acc-badge" :class="r.is_active ? 'acc-badge--on' : ''">{{ r.is_active ? '적용 중' : '종료' }}</span></td>
            </tr>
          </tbody>
        </table>
      </section>

      <section v-if="panel?.mode === 'view' && selected" class="acc-panel" aria-label="사업자 상세">
        <h2 ref="headingRef" tabindex="-1">{{ selected.provider_name }}</h2>
        <dl class="acc-view">
          <dt>사업자명</dt>
          <dd>{{ selected.provider_name }}</dd>
          <dt>위탁 업무</dt>
          <dd>{{ selected.entrusted_task ?? '-' }}</dd>
          <dt>위탁 고지 문구</dt>
          <dd class="acc-pre">{{ selected.entrustment_notice }}</dd>
          <dt>고지 버전</dt>
          <dd>{{ selected.notice_version }}</dd>
          <dt>적용 시작일</dt>
          <dd>{{ selected.effective_start_date }}</dd>
          <dt>적용 종료일</dt>
          <dd>{{ selected.effective_end_date ?? '-' }}</dd>
          <dt>상태</dt>
          <dd>{{ selected.is_active ? '적용 중' : '종료' }}</dd>
        </dl>
        <BaseBanner v-if="formError" tone="danger">{{ formError }}</BaseBanner>
        <div class="acc-panel__actions">
          <BaseButton :disabled="!selected.is_active" aria-describedby="otp-ended-reason" @click="startEdit">고지 수정</BaseButton>
          <BaseButton weight="outline" :disabled="!selected.is_active" aria-describedby="otp-ended-reason" @click="startEnd">적용 종료</BaseButton>
        </div>
        <p v-if="!selected.is_active" id="otp-ended-reason" class="acc-hint">종료된 이력은 조회만 할 수 있습니다</p>
      </section>

      <form v-else-if="panel?.mode === 'create'" class="acc-panel acc-panel__form" aria-label="사업자 변경 등록" novalidate @submit.prevent="saveCreate">
        <h2 ref="headingRef" tabindex="-1">사업자 변경 등록</h2>
        <BaseBanner v-if="formError" tone="danger">{{ formError }}</BaseBanner>
        <BaseInput id="otp-name" v-model="createForm.provider_name" label="사업자명" required :state="st('provider_name')" :error-message="err('provider_name')" helper-text="등록 후에는 수정할 수 없습니다. 사업자 변경은 새 행으로 등록합니다." />
        <BaseInput id="otp-task" v-model="createForm.entrusted_task" label="위탁 업무" :state="st('entrusted_task')" :error-message="err('entrusted_task')" />
        <div class="form-field">
          <label class="form-label form-label--required" for="otp-notice">위탁 고지 문구</label>
          <textarea id="otp-notice" v-model="createForm.entrustment_notice" class="form-control acc-textarea" rows="4" aria-required="true" :class="{ 'is-error': !!err('entrustment_notice') }" :aria-invalid="err('entrustment_notice') ? 'true' : undefined" :aria-describedby="err('entrustment_notice') ? 'otp-notice-error' : undefined" />
          <p v-if="err('entrustment_notice')" id="otp-notice-error" class="form-error-msg">{{ err('entrustment_notice') }}</p>
        </div>
        <BaseInput id="otp-version" v-model="createForm.notice_version" label="고지 버전" required :state="st('notice_version')" :error-message="err('notice_version')" />
        <div class="form-field">
          <label class="form-label form-label--required" for="otp-start">적용 시작일</label>
          <input id="otp-start" v-model="createForm.effective_start_date" type="date" class="form-control" aria-required="true" :class="{ 'is-error': !!err('effective_start_date') }" :aria-invalid="err('effective_start_date') ? 'true' : undefined" :aria-describedby="err('effective_start_date') ? 'otp-start-error' : 'otp-start-help'" />
          <p v-if="err('effective_start_date')" id="otp-start-error" class="form-error-msg">{{ err('effective_start_date') }}</p>
          <p v-else id="otp-start-help" class="form-helper">직전 사업자의 적용 시작일 이후여야 하며, 직전 활성 행은 자동으로 종료됩니다.</p>
        </div>
        <div class="acc-panel__actions">
          <BaseButton weight="outline" @click="cancelForm">취소</BaseButton>
          <BaseButton type="submit" :loading="saving">등록</BaseButton>
        </div>
      </form>

      <form v-else-if="panel?.mode === 'edit' && selected" class="acc-panel acc-panel__form" aria-label="고지 수정" novalidate @submit.prevent="saveEdit">
        <h2 ref="headingRef" tabindex="-1">고지 수정 — {{ selected.provider_name }}</h2>
        <BaseBanner v-if="formError" tone="danger">{{ formError }}</BaseBanner>
        <div class="form-field">
          <label class="form-label form-label--required" for="otp-e-notice">위탁 고지 문구</label>
          <textarea id="otp-e-notice" v-model="editForm.entrustment_notice" class="form-control acc-textarea" rows="4" aria-required="true" :class="{ 'is-error': !!err('entrustment_notice') }" :aria-invalid="err('entrustment_notice') ? 'true' : undefined" :aria-describedby="err('entrustment_notice') ? 'otp-e-notice-error' : undefined" />
          <p v-if="err('entrustment_notice')" id="otp-e-notice-error" class="form-error-msg">{{ err('entrustment_notice') }}</p>
        </div>
        <BaseInput id="otp-e-version" v-model="editForm.notice_version" label="고지 버전" required :state="st('notice_version')" :error-message="err('notice_version')" helper-text="문구가 바뀌면 새 버전을 입력합니다." />
        <div class="form-field">
          <label class="form-label form-label--required" for="otp-e-reason">사유</label>
          <textarea id="otp-e-reason" v-model="editForm.reason" class="form-control acc-textarea" rows="2" aria-required="true" :class="{ 'is-error': !!err('reason') }" :aria-invalid="err('reason') ? 'true' : undefined" :aria-describedby="err('reason') ? 'otp-e-reason-error' : undefined" />
          <p v-if="err('reason')" id="otp-e-reason-error" class="form-error-msg">{{ err('reason') }}</p>
        </div>
        <div class="acc-panel__actions">
          <BaseButton weight="outline" @click="cancelForm">취소</BaseButton>
          <BaseButton type="submit" :loading="saving">저장</BaseButton>
        </div>
      </form>

      <form v-else-if="panel?.mode === 'end' && selected" class="acc-panel acc-panel__form" aria-label="적용 종료" novalidate @submit.prevent="saveEnd">
        <h2 ref="headingRef" tabindex="-1">적용 종료 — {{ selected.provider_name }}</h2>
        <p class="acc-hint">종료해도 이력은 남으며 삭제되지 않습니다. 활성 사업자가 없으면 가입 화면의 위탁 고지가 숨겨집니다.</p>
        <BaseBanner v-if="formError" tone="danger">{{ formError }}</BaseBanner>
        <div class="form-field">
          <label class="form-label form-label--required" for="otp-end-date">적용 종료일</label>
          <input id="otp-end-date" v-model="endForm.effective_end_date" type="date" class="form-control" aria-required="true" :class="{ 'is-error': !!err('effective_end_date') }" :aria-invalid="err('effective_end_date') ? 'true' : undefined" :aria-describedby="err('effective_end_date') ? 'otp-end-date-error' : undefined" />
          <p v-if="err('effective_end_date')" id="otp-end-date-error" class="form-error-msg">{{ err('effective_end_date') }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="otp-end-reason">사유</label>
          <textarea id="otp-end-reason" v-model="endForm.reason" class="form-control acc-textarea" rows="2" aria-required="true" :class="{ 'is-error': !!err('reason') }" :aria-invalid="err('reason') ? 'true' : undefined" :aria-describedby="err('reason') ? 'otp-end-reason-error' : undefined" />
          <p v-if="err('reason')" id="otp-end-reason-error" class="form-error-msg">{{ err('reason') }}</p>
        </div>
        <div class="acc-panel__actions">
          <BaseButton weight="outline" @click="cancelForm">취소</BaseButton>
          <BaseButton type="submit" :loading="saving">종료 처리</BaseButton>
        </div>
      </form>
    </div>
  </div>
</template>
