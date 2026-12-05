<script setup lang="ts">
// @trace FR-MASTER-01 FR-MASTER-04 FR-MASTER-05 FR-MASTER-06 FR-MASTER-07 FR-MASTER-08 FR-MASTER-10
// SCR-MASTER-01 기준정보 코드 관리 (PC). Spec: screen design Core v1.33 + API Core v1.26 section 1; ADR-0112/0113/0115/0116/0159.
// Tabs 대분류 관리 / 상세코드 관리, each a list (left) + detail/form panel (right). The detail tab is scoped by a 대분류 filter.
// Rules: codes are immutable once created (FR-MASTER-05), no delete (ADR-0019: 사용 중지 with a reason), DRAFT values wear the
// 잠정 badge (PD-15), hyphen guidance for crop_cycle_id parts (ADR-0159). Buttons need CODE_MASTER_MANAGE, otherwise hidden.
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { isApiError } from '@/api'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import { useAccessStore } from '@/shell/access'
import FormSelect from '../components/FormSelect.vue'
import MasterLayout from '../components/MasterLayout.vue'
import MasterReasonDialog from '../components/MasterReasonDialog.vue'
import ReviewBadge from '../components/ReviewBadge.vue'
import { createCategory, createDetail, detailHistory, listCategories, listDetails, updateCategory, updateDetail } from '../api'
import {
  CULTIVATION_GROUP, HYPHEN_HELP, PROVISIONAL_GROUPS, REVIEW_LABEL, REVIEW_STATUSES, actionLabel, categoryCreateBody, categoryPatch,
  confidenceLabel, detailCreateBody, detailPatch, detailRows, emptyCategory, emptyDetail, historyChanges, isSelectable, serverError,
  validateCategory, validateDetail, type CategoryForm, type DetailForm, type FormErrors,
} from '../rules'
import type { AuditEntry, CodeCategory, CodeDetail } from '../types'

type Tab = 'category' | 'detail'
type Panel = { mode: 'view'; id: string } | { mode: 'create' } | { mode: 'edit'; id: string } | null

const access = useAccessStore()
const canManage = computed(() => access.can('CODE_MASTER_MANAGE'))

const tab = ref<Tab>('category')
const categories = ref<CodeCategory[]>([])
const loading = ref(true)
const loadError = ref('')
const status = ref('')
const saving = ref(false)
const headingRef = ref<HTMLElement | null>(null)

// category tab
const catPanel = ref<Panel>(null)
const catForm = reactive<CategoryForm>(emptyCategory())
const catErrors = ref<FormErrors>({})
const catFormError = ref('')

// detail tab
const categoryId = ref('')
const details = ref<CodeDetail[]>([])
const detailsLoading = ref(false)
const showInactive = ref(false)
const detPanel = ref<Panel>(null)
const detForm = reactive<DetailForm>(emptyDetail())
const detErrors = ref<FormErrors>({})
const detFormError = ref('')
const history = ref<AuditEntry[] | null>(null)
const historyError = ref(false)
const dialogTarget = ref<CodeDetail | null>(null)
const dialogError = ref('')

const TAB_LABEL: Record<Tab, string> = { category: '대분류 관리', detail: '상세코드 관리' }

const categoryOptions = computed(() => categories.value.map((c) => ({ value: c.category_id, label: `${c.category_name} (${c.category_group})` })))
const currentCategory = computed(() => categories.value.find((c) => c.category_id === categoryId.value) ?? null)
const rows = computed(() => detailRows(showInactive.value ? details.value : details.value.filter(isSelectable)))
const selectedCat = computed(() => {
  const p = catPanel.value
  return p && p.mode !== 'create' ? (categories.value.find((c) => c.category_id === p.id) ?? null) : null
})
const selectedDet = computed(() => {
  const p = detPanel.value
  return p && p.mode !== 'create' ? (details.value.find((d) => d.detail_id === p.id) ?? null) : null
})
const provisionalGroup = computed(() => !!currentCategory.value && PROVISIONAL_GROUPS.has(currentCategory.value.category_group))
const isCultivation = computed(() => currentCategory.value?.category_group === CULTIVATION_GROUP)
const parentOptions = computed(() => details.value.filter(isSelectable).map((d) => ({ value: d.detail_id, label: `${d.detail_name} (${d.detail_code})` })))
const nameOf = (id: string | null) => details.value.find((d) => d.detail_id === id)?.detail_name ?? ''

async function focusHeading() {
  await nextTick()
  headingRef.value?.focus()
}

async function loadCategories() {
  loading.value = true
  loadError.value = ''
  try {
    categories.value = await listCategories()
  } catch (e) {
    loadError.value = isApiError(e) && e.message ? e.message : '목록을 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.'
  } finally {
    loading.value = false
  }
}
async function loadDetails() {
  details.value = []
  if (!categoryId.value) return
  detailsLoading.value = true
  try {
    details.value = await listDetails(categoryId.value)
  } catch (e) {
    loadError.value = isApiError(e) && e.message ? e.message : '상세코드를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.'
  } finally {
    detailsLoading.value = false
  }
}
async function loadHistory(id: string) {
  history.value = null
  historyError.value = false
  try {
    const list = await detailHistory(id)
    if (detPanel.value && detPanel.value.mode !== 'create' && detPanel.value.id === id) history.value = list
  } catch {
    historyError.value = true
  }
}
onMounted(loadCategories)
watch(categoryId, () => {
  detPanel.value = null
  void loadDetails()
})

function setTab(next: Tab) {
  tab.value = next
  status.value = ''
  catPanel.value = null
  detPanel.value = null
}
function onTabKey(e: KeyboardEvent) {
  if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return
  const next: Tab = tab.value === 'category' ? 'detail' : 'category'
  setTab(next)
  void nextTick(() => document.getElementById(`codes-tab-${next}`)?.focus())
}

function apply(e: unknown, known: string[], errors: { value: FormErrors }, formError: { value: string }) {
  const s = serverError(isApiError(e) ? e : null, known)
  if (s.fields.category_code) {
    s.fields.category_group = s.fields.category_code
    delete s.fields.category_code
  }
  errors.value = s.fields
  formError.value = s.message
  if (isApiError(e) && (e.status === 404 || e.status === 409)) void (tab.value === 'category' ? loadCategories() : loadDetails())
}

// ---- 대분류 ---------------------------------------------------------------------------------------------------------
function startCatCreate() {
  Object.assign(catForm, emptyCategory())
  catErrors.value = {}
  catFormError.value = ''
  status.value = ''
  catPanel.value = { mode: 'create' }
  void focusHeading()
}
function startCatEdit(c: CodeCategory) {
  Object.assign(catForm, { category_group: c.category_group, category_name: c.category_name, description: c.description ?? '', is_active: c.is_active, reason: '' })
  catErrors.value = {}
  catFormError.value = ''
  status.value = ''
  catPanel.value = { mode: 'edit', id: c.category_id }
  void focusHeading()
}
function showCat(c: CodeCategory) {
  catPanel.value = { mode: 'view', id: c.category_id }
  void focusHeading()
}
function closeCat() {
  const p = catPanel.value
  catPanel.value = p && p.mode === 'edit' ? { mode: 'view', id: p.id } : null
  catErrors.value = {}
  catFormError.value = ''
}
async function saveCat() {
  status.value = ''
  catFormError.value = ''
  const p = catPanel.value
  if (!p || p.mode === 'view') return
  const before = selectedCat.value
  catErrors.value = validateCategory(catForm, p.mode, before?.is_active ?? true)
  if (Object.keys(catErrors.value).length > 0) return
  saving.value = true
  try {
    if (p.mode === 'create') {
      await createCategory(categoryCreateBody(catForm))
      status.value = '대분류를 등록했습니다.'
      catPanel.value = null
    } else {
      const patch = categoryPatch(before!, catForm)
      if (Object.keys(patch).length === 0) {
        status.value = '변경된 내용이 없습니다.'
        catPanel.value = { mode: 'view', id: p.id }
        return
      }
      await updateCategory(p.id, patch)
      status.value = '대분류를 수정했습니다.'
      catPanel.value = { mode: 'view', id: p.id }
    }
    await loadCategories()
  } catch (e) {
    apply(e, ['category_group', 'category_code', 'category_name', 'description', 'is_active', 'reason'], catErrors, catFormError)
  } finally {
    saving.value = false
  }
}

// ---- 상세코드 ---------------------------------------------------------------------------------------------------------
function startDetCreate() {
  Object.assign(detForm, emptyDetail())
  detErrors.value = {}
  detFormError.value = ''
  status.value = ''
  detPanel.value = { mode: 'create' }
  void focusHeading()
}
function startDetEdit(d: CodeDetail) {
  Object.assign(detForm, { detail_code: d.detail_code, detail_name: d.detail_name, parent_detail_id: d.parent_detail_id ?? '', review_status: d.review_status })
  detErrors.value = {}
  detFormError.value = ''
  status.value = ''
  detPanel.value = { mode: 'edit', id: d.detail_id }
  void focusHeading()
}
function showDet(d: CodeDetail) {
  detPanel.value = { mode: 'view', id: d.detail_id }
  void loadHistory(d.detail_id)
  void focusHeading()
}
function closeDet() {
  const p = detPanel.value
  detPanel.value = p && p.mode === 'edit' ? { mode: 'view', id: p.id } : null
  detErrors.value = {}
  detFormError.value = ''
}
async function saveDet() {
  status.value = ''
  detFormError.value = ''
  const p = detPanel.value
  const cat = currentCategory.value
  if (!p || p.mode === 'view' || !cat) return
  detErrors.value = validateDetail(detForm, p.mode, cat.category_group)
  if (Object.keys(detErrors.value).length > 0) return
  saving.value = true
  try {
    if (p.mode === 'create') {
      await createDetail(detailCreateBody(detForm, cat.category_id))
      status.value = '상세코드를 등록했습니다.'
      detPanel.value = null
    } else {
      const patch = detailPatch(selectedDet.value!, detForm)
      if (Object.keys(patch).length === 0) {
        status.value = '변경된 내용이 없습니다.'
        detPanel.value = { mode: 'view', id: p.id }
        return
      }
      await updateDetail(p.id, patch)
      status.value = '상세코드를 수정했습니다.'
      detPanel.value = { mode: 'view', id: p.id }
      void loadHistory(p.id)
    }
    await loadDetails()
  } catch (e) {
    apply(e, ['detail_code', 'detail_name', 'review_status', 'parent_detail_id', 'category_id'], detErrors, detFormError)
  } finally {
    saving.value = false
  }
}
function askStop(d: CodeDetail) {
  dialogError.value = ''
  dialogTarget.value = d
}
async function confirmStop(reason: string) {
  const d = dialogTarget.value
  if (!d) return
  saving.value = true
  dialogError.value = ''
  try {
    await updateDetail(d.detail_id, { is_active: false, reason })
    dialogTarget.value = null
    status.value = '상세코드를 사용 중지했습니다.'
    await loadDetails()
    if (showInactive.value) void loadHistory(d.detail_id)
    else detPanel.value = null
  } catch (e) {
    const s = serverError(isApiError(e) ? e : null, [])
    dialogError.value = s.message || s.fields.reason || '요청을 처리하지 못했습니다.'
    if (isApiError(e) && (e.status === 404 || e.status === 409)) void loadDetails()
  } finally {
    saving.value = false
  }
}

const fieldState = (errors: FormErrors, k: string) => (errors[k] ? 'error' : 'default')
const when = (iso: string) => iso.slice(0, 16).replace('T', ' ')
const catFormTitle = computed(() => (catPanel.value?.mode === 'create' ? '대분류 등록' : '대분류 수정'))
const detFormTitle = computed(() => (detPanel.value?.mode === 'create' ? '상세코드 등록' : '상세코드 수정'))
const reasonNeeded = computed(() => catPanel.value?.mode === 'edit' && !catForm.is_active && (selectedCat.value?.is_active ?? false))
</script>

<template>
  <MasterLayout title="기준정보 코드 관리" lead="대분류와 상세코드를 등록·수정하고 변경 이력을 봅니다. 삭제는 없으며 사용 중지 사유가 기록됩니다.">
    <p v-if="!canManage" class="master-note">조회 전용입니다. 등록·수정은 기준정보 관리 권한(농장 대표·시스템 관리자)이 필요합니다.</p>
    <p v-if="status" class="master-status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <div class="master-tabs" role="tablist" aria-label="코드 관리 구분" @keydown="onTabKey">
      <button
        v-for="t in (['category', 'detail'] as Tab[])"
        :id="`codes-tab-${t}`"
        :key="t"
        type="button"
        role="tab"
        class="master-tabs__tab"
        :aria-selected="tab === t ? 'true' : 'false'"
        aria-controls="codes-tabpanel"
        :tabindex="tab === t ? 0 : -1"
        @click="setTab(t)"
      >
        {{ TAB_LABEL[t] }}
      </button>
    </div>

    <div id="codes-tabpanel" role="tabpanel" :aria-labelledby="`codes-tab-${tab}`" class="master-split">
      <!-- ============ 대분류 관리 ============ -->
      <template v-if="tab === 'category'">
        <section class="master-list" aria-label="대분류 목록" tabindex="0">
          <div class="master-toolbar">
            <span />
            <BaseButton v-if="canManage" @click="startCatCreate">대분류 추가</BaseButton>
          </div>
          <p v-if="loading" class="master-empty" aria-busy="true">불러오는 중입니다.</p>
          <p v-else-if="categories.length === 0" class="master-empty">등록된 항목이 없습니다.</p>
          <table v-else class="master-table">
            <thead>
              <tr>
                <th scope="col">대분류 코드</th>
                <th scope="col">대분류 명칭</th>
                <th scope="col">사용여부</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="c in categories" :key="c.category_id" :class="{ 'is-selected': selectedCat?.category_id === c.category_id, 'is-inactive': !c.is_active }">
                <td data-label="대분류 코드">
                  <button type="button" class="master-link" :aria-current="selectedCat?.category_id === c.category_id ? 'true' : undefined" @click="showCat(c)">{{ c.category_group }}</button>
                </td>
                <td data-label="대분류 명칭">{{ c.category_name }}</td>
                <td data-label="사용여부">{{ c.is_active ? '사용' : '미사용' }}</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section v-if="catPanel" class="master-detail" aria-label="대분류 상세" tabindex="0">
          <template v-if="catPanel.mode === 'view' && selectedCat">
            <h2 ref="headingRef" tabindex="-1">{{ selectedCat.category_name }}</h2>
            <dl class="master-dl">
              <dt>대분류 코드</dt>
              <dd>{{ selectedCat.category_group }}</dd>
              <dt>대분류 명칭</dt>
              <dd>{{ selectedCat.category_name }}</dd>
              <dt>설명</dt>
              <dd>{{ selectedCat.description ?? '-' }}</dd>
              <dt>사용여부</dt>
              <dd>{{ selectedCat.is_active ? '사용' : '미사용' }}</dd>
            </dl>
            <div v-if="canManage" class="master-actions">
              <BaseButton @click="startCatEdit(selectedCat)">수정</BaseButton>
            </div>
          </template>

          <form v-else-if="catPanel.mode !== 'view'" class="master-form" novalidate @submit.prevent="saveCat">
            <h2 ref="headingRef" tabindex="-1">{{ catFormTitle }}</h2>
            <BaseBanner v-if="catFormError" tone="danger">{{ catFormError }}</BaseBanner>
            <BaseInput
              id="f-cat-group"
              v-model="catForm.category_group"
              label="대분류 코드"
              required
              :state="catPanel.mode === 'edit' ? 'locked' : fieldState(catErrors, 'category_group')"
              :error-message="catErrors.category_group"
              :locked-message="catPanel.mode === 'edit' ? '대분류 코드는 변경할 수 없습니다(불변 식별자).' : undefined"
              :helper-text="catPanel.mode === 'create' ? '등록 후에는 바꿀 수 없습니다.' : undefined"
            />
            <BaseInput id="f-cat-name" v-model="catForm.category_name" label="대분류 명칭" required :state="fieldState(catErrors, 'category_name')" :error-message="catErrors.category_name" />
            <div class="form-field">
              <label class="form-label" for="f-cat-desc">설명</label>
              <textarea id="f-cat-desc" v-model="catForm.description" class="form-control master-textarea" rows="3" />
            </div>
            <fieldset v-if="catPanel.mode === 'edit'" class="master-radios">
              <legend>사용여부</legend>
              <label><input v-model="catForm.is_active" type="radio" name="cat-active" :value="true" />사용</label>
              <label><input v-model="catForm.is_active" type="radio" name="cat-active" :value="false" />미사용</label>
            </fieldset>
            <div v-if="reasonNeeded" class="form-field">
              <label class="form-label form-label--required" for="f-cat-reason">사유</label>
              <textarea
                id="f-cat-reason"
                v-model="catForm.reason"
                class="form-control master-textarea"
                rows="2"
                aria-required="true"
                :aria-invalid="catErrors.reason ? 'true' : undefined"
                :aria-describedby="catErrors.reason ? 'f-cat-reason-error' : undefined"
              />
              <p v-if="catErrors.reason" id="f-cat-reason-error" class="form-error-msg">{{ catErrors.reason }}</p>
            </div>
            <div class="master-form__actions">
              <BaseButton weight="outline" @click="closeCat">취소</BaseButton>
              <BaseButton type="submit" :loading="saving">저장</BaseButton>
            </div>
          </form>
        </section>
      </template>

      <!-- ============ 상세코드 관리 ============ -->
      <template v-else>
        <section class="master-list" aria-label="상세코드 목록" tabindex="0">
          <div class="master-toolbar">
            <div class="master-toolbar__filters">
              <FormSelect id="f-filter-category" v-model="categoryId" label="대분류" :options="categoryOptions" placeholder="대분류를 선택하세요" />
              <label class="master-check"><input v-model="showInactive" type="checkbox" />사용 중지 항목 포함</label>
            </div>
            <div>
              <BaseButton v-if="canManage" :disabled="!categoryId" @click="startDetCreate">상세코드 추가</BaseButton>
              <p v-if="canManage && !categoryId" class="master-reason">대분류를 먼저 선택해 주세요.</p>
            </div>
          </div>
          <BaseBanner v-if="provisionalGroup" tone="warning">
            이 대분류({{ currentCategory?.category_name }})의 값은 현장 검증 전 잠정값입니다. '잠정' 표시가 있는 값은 확정값이 아닙니다.
          </BaseBanner>
          <p v-if="!categoryId" class="master-empty">대분류를 선택하면 해당 상세코드가 표시됩니다.</p>
          <p v-else-if="detailsLoading" class="master-empty" aria-busy="true">불러오는 중입니다.</p>
          <p v-else-if="rows.length === 0" class="master-empty">등록된 항목이 없습니다.</p>
          <table v-else class="master-table">
            <thead>
              <tr>
                <th scope="col">상세코드</th>
                <th scope="col">상세코드명</th>
                <th scope="col">신뢰등급</th>
                <th scope="col">검토상태</th>
                <th scope="col">사용여부</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="r in rows"
                :key="r.detail_id"
                :data-depth="r.depth"
                :class="{ 'is-selected': selectedDet?.detail_id === r.detail_id, 'is-inactive': !r.is_active }"
              >
                <td data-label="상세코드">
                  <span class="master-indent" :style="{ paddingLeft: `${r.depth * 20}px` }">
                    <button type="button" class="master-link" :aria-current="selectedDet?.detail_id === r.detail_id ? 'true' : undefined" @click="showDet(r)">{{ r.detail_code }}</button>
                  </span>
                </td>
                <td data-label="상세코드명">{{ r.detail_name }}</td>
                <td data-label="신뢰등급">{{ confidenceLabel(r.confidence_level) }}</td>
                <td data-label="검토상태"><ReviewBadge :status="r.review_status" /></td>
                <td data-label="사용여부">{{ r.is_active ? '사용' : '사용 중지' }}</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section v-if="detPanel" class="master-detail" aria-label="상세코드 상세" tabindex="0">
          <template v-if="detPanel.mode === 'view' && selectedDet">
            <h2 ref="headingRef" tabindex="-1">{{ selectedDet.detail_name }}</h2>
            <dl class="master-dl">
              <dt>소속 대분류</dt>
              <dd>{{ currentCategory?.category_name }} ({{ currentCategory?.category_group }})</dd>
              <template v-if="selectedDet.parent_detail_id">
                <dt>상위 상세코드</dt>
                <dd>{{ nameOf(selectedDet.parent_detail_id) }}</dd>
              </template>
              <dt>상세코드</dt>
              <dd>{{ selectedDet.detail_code }}</dd>
              <dt>상세코드명</dt>
              <dd>{{ selectedDet.detail_name }}</dd>
              <dt>신뢰등급</dt>
              <dd>{{ confidenceLabel(selectedDet.confidence_level) }}</dd>
              <dt>검토상태</dt>
              <dd><ReviewBadge :status="selectedDet.review_status" /></dd>
              <dt>사용여부</dt>
              <dd>{{ selectedDet.is_active ? '사용' : '사용 중지' }}</dd>
            </dl>
            <div v-if="canManage && selectedDet.is_active" class="master-actions">
              <BaseButton weight="outline" intent="danger" @click="askStop(selectedDet)">사용 중지</BaseButton>
              <BaseButton @click="startDetEdit(selectedDet)">수정</BaseButton>
            </div>

            <section class="master-history-box" aria-label="변경 이력">
              <h3>변경 이력</h3>
              <p v-if="historyError" class="form-error-msg" role="alert">변경 이력을 불러오지 못했습니다.</p>
              <p v-else-if="history === null" aria-busy="true" class="master-reason">불러오는 중입니다.</p>
              <p v-else-if="history.length === 0" class="master-reason">기록된 변경 이력이 없습니다.</p>
              <ol v-else class="master-history">
                <li v-for="h in history" :key="h.audit_log_id">
                  <strong>{{ actionLabel(h.action_type) }}</strong>
                  <span class="master-history__meta"> · {{ when(h.performed_at) }}<template v-if="h.actor_role"> · {{ h.actor_role }}</template></span>
                  <div v-for="line in historyChanges(h)" :key="line">{{ line }}</div>
                  <div v-if="h.reason">사유: {{ h.reason }}</div>
                </li>
              </ol>
            </section>
          </template>

          <form v-else-if="detPanel.mode !== 'view'" class="master-form" novalidate @submit.prevent="saveDet">
            <h2 ref="headingRef" tabindex="-1">{{ detFormTitle }}</h2>
            <BaseBanner v-if="detFormError" tone="danger">{{ detFormError }}</BaseBanner>
            <div class="form-field">
              <span class="form-label">소속 대분류</span>
              <span>{{ currentCategory?.category_name }} ({{ currentCategory?.category_group }})</span>
              <span class="form-helper">상세코드 목록의 대분류 선택값이 자동으로 쓰입니다.</span>
            </div>
            <FormSelect
              v-if="detPanel.mode === 'create'"
              id="f-detail-parent"
              v-model="detForm.parent_detail_id"
              label="상위 상세코드"
              :options="parentOptions"
              placeholder="없음(최상위)"
              helper-text="계층이 있는 대분류에서만 선택합니다(선택 사항)."
            />
            <BaseInput
              id="f-detail-code"
              v-model="detForm.detail_code"
              label="상세코드"
              required
              :state="detPanel.mode === 'edit' ? 'locked' : fieldState(detErrors, 'detail_code')"
              :error-message="detErrors.detail_code"
              :locked-message="detPanel.mode === 'edit' ? '상세코드는 변경할 수 없습니다(불변 식별자). 표시명만 수정할 수 있습니다.' : undefined"
              :helper-text="detPanel.mode === 'create' ? (isCultivation ? HYPHEN_HELP : '등록 후에는 바꿀 수 없습니다.') : undefined"
            />
            <BaseInput id="f-detail-name" v-model="detForm.detail_name" label="상세코드명" required :state="fieldState(detErrors, 'detail_name')" :error-message="detErrors.detail_name" />
            <FormSelect
              v-if="detPanel.mode === 'edit'"
              id="f-detail-review"
              v-model="detForm.review_status"
              label="검토상태"
              :options="REVIEW_STATUSES.map((s) => ({ value: s, label: REVIEW_LABEL[s] }))"
              :error-message="detErrors.review_status"
            />
            <p v-else class="master-reason">새 상세코드는 '잠정'(DRAFT) 상태로 등록됩니다. 등록 후 검토상태를 바꿀 수 있습니다.</p>
            <div class="master-form__actions">
              <BaseButton weight="outline" @click="closeDet">취소</BaseButton>
              <BaseButton type="submit" :loading="saving">저장</BaseButton>
            </div>
          </form>
        </section>
      </template>
    </div>

    <MasterReasonDialog
      :open="dialogTarget !== null"
      :title="`상세코드 사용 중지 — ${dialogTarget?.detail_code ?? ''}`"
      confirm-label="사용 중지"
      :busy="saving"
      :error="dialogError"
      @confirm="confirmStop"
      @cancel="dialogTarget = null"
    />
  </MasterLayout>
</template>
