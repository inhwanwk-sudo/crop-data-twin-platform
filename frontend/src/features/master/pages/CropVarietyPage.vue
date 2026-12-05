<script setup lang="ts">
// @trace FR-MASTER-01 FR-MASTER-02 FR-MASTER-09
// SCR-MASTER-02 작물/품종 관리 (PC). Spec: screen design Core v1.33 + API Core v1.26 section 1; ADR-0019/0057/0115/0159.
// Left: crops. Right (ADR-0115 panel): the selected crop with its varieties; row buttons are gone, actions live in the panel.
// 신뢰등급(A/B/C)·검토상태 are always shown with the value; DRAFT = 잠정 badge, an unverified/C grade is marked 낮음 (PD-15).
// Crop codes and variety codes are parts of crop_cycle_id: no hyphen, immutable after creation here (locked on edit).
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { isApiError } from '@/api'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import { useAccessStore } from '@/shell/access'
import FormSelect from '../components/FormSelect.vue'
import MasterLayout from '../components/MasterLayout.vue'
import MasterReasonDialog from '../components/MasterReasonDialog.vue'
import ReviewBadge from '../components/ReviewBadge.vue'
import { cancelCrop, cancelVariety, createCrop, createVariety, listAllByGroup, listCrops, listVarieties, updateCrop, updateVariety } from '../api'
import {
  CONFIDENCE_LEVELS, CROP_CODES, HYPHEN_HELP, OPEN_REVIEW_STATUSES, REVIEW_LABEL, confidenceLabel, cropCreateBody, cropPatch, emptyCrop,
  emptyVariety, isLowConfidence, isSelectable, serverError, validateCrop, validateVariety, varietyCreateBody, varietyPatch,
  type CropForm, type FormErrors, type VarietyForm,
} from '../rules'
import type { CodeDetail, Crop, Variety } from '../types'

type Mode = 'view' | 'crop-create' | 'crop-edit' | 'variety-create' | 'variety-edit'

const access = useAccessStore()
const canManage = computed(() => access.can('CODE_MASTER_MANAGE'))

const crops = ref<Crop[]>([])
const cropCategories = ref<CodeDetail[]>([])
const varieties = ref<Variety[]>([])
const selectedCropId = ref('')
const selectedVarietyId = ref('')
const mode = ref<Mode>('view')
const loading = ref(true)
const loadError = ref('')
const status = ref('')
const saving = ref(false)
const headingRef = ref<HTMLElement | null>(null)
const cropForm = reactive<CropForm>(emptyCrop())
const varForm = reactive<VarietyForm>(emptyVariety())
const errors = ref<FormErrors>({})
const formError = ref('')
const dialog = ref<{ kind: 'crop' | 'variety'; id: string; label: string } | null>(null)
const dialogError = ref('')

const selectedCrop = computed(() => crops.value.find((c) => c.crop_id === selectedCropId.value) ?? null)
const selectedVariety = computed(() => varieties.value.find((v) => v.variety_id === selectedVarietyId.value) ?? null)
const categoryName = (id: string | null) => cropCategories.value.find((d) => d.detail_id === id)?.detail_name ?? '-'
const categoryOptions = computed(() => cropCategories.value.filter(isSelectable).map((d) => ({ value: d.detail_id, label: d.detail_name })))
const gradeOptions = CONFIDENCE_LEVELS.map((c) => ({ value: c, label: confidenceLabel(c) }))
const reviewOptions = OPEN_REVIEW_STATUSES.map((s) => ({ value: s, label: REVIEW_LABEL[s] }))
const showPanel = computed(() => selectedCrop.value !== null || mode.value === 'crop-create')

async function focusHeading() {
  await nextTick()
  headingRef.value?.focus()
}
function failLoad(e: unknown, fallback: string) {
  loadError.value = isApiError(e) && e.message ? e.message : fallback
}
async function loadCrops() {
  loading.value = true
  loadError.value = ''
  try {
    ;[crops.value, cropCategories.value] = await Promise.all([listCrops(), listAllByGroup('CROP_CATEGORY')])
  } catch (e) {
    failLoad(e, '목록을 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.')
  } finally {
    loading.value = false
  }
}
async function loadVarieties() {
  varieties.value = []
  if (!selectedCropId.value) return
  try {
    varieties.value = await listVarieties(selectedCropId.value)
  } catch (e) {
    failLoad(e, '품종을 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.')
  }
}
onMounted(loadCrops)

function resetForm() {
  errors.value = {}
  formError.value = ''
}
function showCrop(c: Crop) {
  selectedCropId.value = c.crop_id
  selectedVarietyId.value = ''
  mode.value = 'view'
  resetForm()
  void loadVarieties()
  void focusHeading()
}
function showVariety(v: Variety) {
  selectedVarietyId.value = v.variety_id
  mode.value = 'view'
  resetForm()
}
function startCropCreate() {
  Object.assign(cropForm, emptyCrop())
  resetForm()
  status.value = ''
  selectedCropId.value = ''
  selectedVarietyId.value = ''
  varieties.value = []
  mode.value = 'crop-create'
  void focusHeading()
}
function startCropEdit(c: Crop) {
  Object.assign(cropForm, { crop_code: c.crop_code, name: c.name, category_detail_id: c.category_detail_id ?? '' })
  resetForm()
  status.value = ''
  mode.value = 'crop-edit'
  void focusHeading()
}
function startVarietyCreate() {
  Object.assign(varForm, emptyVariety())
  resetForm()
  status.value = ''
  selectedVarietyId.value = ''
  mode.value = 'variety-create'
}
function startVarietyEdit(v: Variety) {
  Object.assign(varForm, { variety_code: v.variety_code, variety_name: v.variety_name, confidence_level: v.confidence_level ?? '', review_status: v.review_status })
  resetForm()
  status.value = ''
  mode.value = 'variety-edit'
}
function cancelForm() {
  resetForm()
  mode.value = 'view'
}

function applyError(e: unknown, known: string[]) {
  const s = serverError(isApiError(e) ? e : null, known)
  errors.value = s.fields
  formError.value = s.message
  if (isApiError(e) && (e.status === 404 || e.status === 409)) void loadCrops().then(loadVarieties)
}

async function saveCrop() {
  status.value = ''
  formError.value = ''
  const create = mode.value === 'crop-create'
  errors.value = validateCrop(cropForm, create ? 'create' : 'edit')
  if (Object.keys(errors.value).length > 0) return
  saving.value = true
  try {
    if (create) {
      await createCrop(cropCreateBody(cropForm))
      status.value = '작물을 등록했습니다.'
      mode.value = 'view'
    } else {
      const patch = cropPatch(selectedCrop.value!, cropForm)
      if (Object.keys(patch).length === 0) {
        status.value = '변경된 내용이 없습니다.'
        mode.value = 'view'
        return
      }
      await updateCrop(selectedCropId.value, patch)
      status.value = '작물을 수정했습니다.'
      mode.value = 'view'
    }
    await loadCrops()
  } catch (e) {
    applyError(e, ['crop_code', 'name', 'category_detail_id'])
  } finally {
    saving.value = false
  }
}

async function saveVariety() {
  status.value = ''
  formError.value = ''
  const create = mode.value === 'variety-create'
  errors.value = validateVariety(varForm, create ? 'create' : 'edit')
  if (Object.keys(errors.value).length > 0) return
  saving.value = true
  try {
    if (create) {
      await createVariety(selectedCropId.value, varietyCreateBody(varForm))
      status.value = '품종을 등록했습니다.'
    } else {
      const patch = varietyPatch(selectedVariety.value!, varForm)
      if (Object.keys(patch).length === 0) {
        status.value = '변경된 내용이 없습니다.'
        mode.value = 'view'
        return
      }
      await updateVariety(selectedVarietyId.value, patch)
      status.value = '품종을 수정했습니다.'
    }
    mode.value = 'view'
    await loadVarieties()
  } catch (e) {
    applyError(e, ['variety_code', 'variety_name', 'confidence_level', 'review_status'])
  } finally {
    saving.value = false
  }
}

async function confirmStop(reason: string) {
  const d = dialog.value
  if (!d) return
  saving.value = true
  dialogError.value = ''
  try {
    if (d.kind === 'crop') await cancelCrop(d.id, reason)
    else await cancelVariety(d.id, reason)
    dialog.value = null
    status.value = d.kind === 'crop' ? '작물을 사용 종료했습니다.' : '품종을 사용 종료했습니다.'
    if (d.kind === 'crop') await loadCrops()
    else await loadVarieties()
  } catch (e) {
    const s = serverError(isApiError(e) ? e : null, [])
    dialogError.value = s.message || s.fields.reason || '요청을 처리하지 못했습니다.'
    if (isApiError(e) && (e.status === 404 || e.status === 409)) void loadCrops().then(loadVarieties)
  } finally {
    saving.value = false
  }
}

const fieldState = (k: string) => (errors.value[k] ? 'error' : 'default')
const cropFormTitle = computed(() => (mode.value === 'crop-create' ? '작물 등록' : '작물 수정'))
const varFormTitle = computed(() => (mode.value === 'variety-create' ? '품종 등록' : '품종 수정'))
const cropCodeHelp = `허용 값: ${CROP_CODES.join(' / ')}. ${HYPHEN_HELP}`
</script>

<template>
  <MasterLayout title="작물·품종 관리" lead="작물과 품종을 등록하고 품종의 신뢰등급·검토상태를 관리합니다. 삭제는 없으며 사용 종료 사유가 기록됩니다.">
    <p v-if="!canManage" class="master-note">조회 전용입니다. 등록·수정은 기준정보 관리 권한(농장 대표·시스템 관리자)이 필요합니다.</p>
    <p v-if="status" class="master-status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <div class="master-split">
      <section class="master-list" aria-label="작물 목록" tabindex="0">
        <div class="master-toolbar">
          <span />
          <BaseButton v-if="canManage" @click="startCropCreate">작물 추가</BaseButton>
        </div>
        <p v-if="loading" class="master-empty" aria-busy="true">불러오는 중입니다.</p>
        <p v-else-if="crops.length === 0" class="master-empty">등록된 항목이 없습니다.</p>
        <table v-else class="master-table">
          <thead>
            <tr>
              <th scope="col">작물코드</th>
              <th scope="col">작물명</th>
              <th scope="col">작물 대분류</th>
              <th scope="col">상태</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="c in crops" :key="c.crop_id" :class="{ 'is-selected': selectedCropId === c.crop_id, 'is-inactive': !!c.cancelled_at }">
              <td data-label="작물코드">
                <button type="button" class="master-link" :aria-current="selectedCropId === c.crop_id ? 'true' : undefined" @click="showCrop(c)">{{ c.crop_code }}</button>
              </td>
              <td data-label="작물명">{{ c.name }}</td>
              <td data-label="작물 대분류">{{ categoryName(c.category_detail_id) }}</td>
              <td data-label="상태">{{ c.cancelled_at ? '사용 종료' : '사용' }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section v-if="showPanel" class="master-detail" aria-label="작물 상세" tabindex="0">
        <form v-if="mode === 'crop-create' || mode === 'crop-edit'" class="master-form" novalidate @submit.prevent="saveCrop">
          <h2 ref="headingRef" tabindex="-1">{{ cropFormTitle }}</h2>
          <BaseBanner v-if="formError" tone="danger">{{ formError }}</BaseBanner>
          <BaseInput
            id="f-crop-code"
            v-model="cropForm.crop_code"
            label="작물코드"
            required
            :state="mode === 'crop-edit' ? 'locked' : fieldState('crop_code')"
            :error-message="errors.crop_code"
            :locked-message="mode === 'crop-edit' ? '작물코드는 작형 ID에 들어가므로 변경할 수 없습니다.' : undefined"
            :helper-text="mode === 'crop-create' ? cropCodeHelp : undefined"
          />
          <BaseInput id="f-crop-name" v-model="cropForm.name" label="작물명" required :state="fieldState('name')" :error-message="errors.name" />
          <FormSelect id="f-crop-category" v-model="cropForm.category_detail_id" label="작물 대분류" required :options="categoryOptions" placeholder="선택" :error-message="errors.category_detail_id" />
          <div class="master-form__actions">
            <BaseButton weight="outline" @click="cancelForm">취소</BaseButton>
            <BaseButton type="submit" :loading="saving">저장</BaseButton>
          </div>
        </form>

        <template v-else-if="selectedCrop">
          <h2 ref="headingRef" tabindex="-1">{{ selectedCrop.name }}</h2>
          <dl class="master-dl">
            <dt>작물코드</dt>
            <dd>{{ selectedCrop.crop_code }}</dd>
            <dt>작물명</dt>
            <dd>{{ selectedCrop.name }}</dd>
            <dt>작물 대분류</dt>
            <dd>{{ categoryName(selectedCrop.category_detail_id) }}</dd>
            <dt>상태</dt>
            <dd>{{ selectedCrop.cancelled_at ? `사용 종료 (${selectedCrop.cancel_reason ?? '사유 없음'})` : '사용' }}</dd>
          </dl>
          <div v-if="canManage && !selectedCrop.cancelled_at" class="master-actions">
            <BaseButton weight="outline" intent="danger" @click="dialog = { kind: 'crop', id: selectedCrop.crop_id, label: selectedCrop.crop_code }">작물 사용 종료</BaseButton>
            <BaseButton @click="startCropEdit(selectedCrop)">작물 수정</BaseButton>
          </div>

          <section aria-label="품종 목록">
            <h3>품종</h3>
            <div v-if="canManage && !selectedCrop.cancelled_at" class="master-actions">
              <BaseButton @click="startVarietyCreate">품종 추가</BaseButton>
            </div>
            <p v-if="varieties.length === 0" class="master-empty">등록된 항목이 없습니다.</p>
            <table v-else class="master-table">
              <thead>
                <tr>
                  <th scope="col">품종코드</th>
                  <th scope="col">품종명</th>
                  <th scope="col">신뢰등급</th>
                  <th scope="col">검토상태</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="v in varieties" :key="v.variety_id" :class="{ 'is-selected': selectedVarietyId === v.variety_id, 'is-inactive': v.review_status === 'DEPRECATED' }">
                  <td data-label="품종코드">
                    <button type="button" class="master-link" :aria-current="selectedVarietyId === v.variety_id ? 'true' : undefined" @click="showVariety(v)">{{ v.variety_code }}</button>
                  </td>
                  <td data-label="품종명">{{ v.variety_name }}</td>
                  <td data-label="신뢰등급">
                    {{ confidenceLabel(v.confidence_level) }}
                    <span v-if="isLowConfidence(v.confidence_level) && v.confidence_level === null" class="master-badge master-badge--low">낮음</span>
                  </td>
                  <td data-label="검토상태"><ReviewBadge :status="v.review_status" /></td>
                </tr>
              </tbody>
            </table>
          </section>

          <form v-if="mode === 'variety-create' || mode === 'variety-edit'" class="master-form" novalidate @submit.prevent="saveVariety">
            <h3>{{ varFormTitle }}</h3>
            <BaseBanner v-if="formError" tone="danger">{{ formError }}</BaseBanner>
            <BaseInput
              id="f-variety-code"
              v-model="varForm.variety_code"
              label="품종코드"
              required
              :state="mode === 'variety-edit' ? 'locked' : fieldState('variety_code')"
              :error-message="errors.variety_code"
              :locked-message="mode === 'variety-edit' ? '품종코드는 변경할 수 없습니다.' : undefined"
              :helper-text="mode === 'variety-create' ? HYPHEN_HELP : undefined"
            />
            <BaseInput id="f-variety-name" v-model="varForm.variety_name" label="품종명" required :state="fieldState('variety_name')" :error-message="errors.variety_name" />
            <FormSelect id="f-variety-grade" v-model="varForm.confidence_level" label="신뢰등급" required :options="gradeOptions" placeholder="선택" :error-message="errors.confidence_level" helper-text="미확인 품종은 낮은 등급(C)으로 등록합니다." />
            <FormSelect id="f-variety-review" v-model="varForm.review_status" label="검토상태" required :options="reviewOptions" :error-message="errors.review_status" />
            <div class="master-form__actions">
              <BaseButton weight="outline" @click="cancelForm">취소</BaseButton>
              <BaseButton type="submit" :loading="saving">저장</BaseButton>
            </div>
          </form>

          <template v-else-if="selectedVariety">
            <h3>{{ selectedVariety.variety_name }}</h3>
            <dl class="master-dl">
              <dt>품종코드</dt>
              <dd>{{ selectedVariety.variety_code }}</dd>
              <dt>신뢰등급</dt>
              <dd>{{ confidenceLabel(selectedVariety.confidence_level) }}</dd>
              <dt>검토상태</dt>
              <dd><ReviewBadge :status="selectedVariety.review_status" /></dd>
            </dl>
            <div v-if="canManage && selectedVariety.review_status !== 'DEPRECATED'" class="master-actions">
              <BaseButton weight="outline" intent="danger" @click="dialog = { kind: 'variety', id: selectedVariety.variety_id, label: selectedVariety.variety_code }">품종 사용 종료</BaseButton>
              <BaseButton @click="startVarietyEdit(selectedVariety)">품종 수정</BaseButton>
            </div>
          </template>
        </template>
      </section>
    </div>

    <MasterReasonDialog
      :open="dialog !== null"
      :title="`${dialog?.kind === 'crop' ? '작물' : '품종'} 사용 종료 — ${dialog?.label ?? ''}`"
      confirm-label="사용 종료"
      :busy="saving"
      :error="dialogError"
      @confirm="confirmStop"
      @cancel="dialog = null"
    />
  </MasterLayout>
</template>
