<script setup lang="ts">
// @trace FR-MASTER-01 FR-MASTER-08 (표준 작업코드: 작업영역 15종 · 생육단계 10종 참조)
// SCR-MASTER-03 표준작업코드 관리 (PC). Spec: screen design Core v1.33 + API Core v1.26 section 1; ADR-0004/0047/0115.
// Left list + right panel (ADR-0115). 작업영역·생육단계 pick lists show only values usable for NEW input (active, not DEPRECATED);
// names of stopped references still show in the list. 사용 중지 = PATCH is_active=false with a reason (no delete, ADR-0019).
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { isApiError } from '@/api'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import { useAccessStore } from '@/shell/access'
import FormSelect from '../components/FormSelect.vue'
import MasterLayout from '../components/MasterLayout.vue'
import MasterReasonDialog from '../components/MasterReasonDialog.vue'
import { createWorkCode, listAllByGroup, listWorkCodes, updateWorkCode } from '../api'
import { emptyWorkCode, isSelectable, serverError, validateWorkCode, workCodeCreateBody, workCodePatch, type FormErrors, type WorkCodeForm } from '../rules'
import type { CodeDetail, WorkCode } from '../types'

type Panel = { mode: 'view'; id: string } | { mode: 'create' } | { mode: 'edit'; id: string } | null

const access = useAccessStore()
const canManage = computed(() => access.can('CODE_MASTER_MANAGE'))

const codes = ref<WorkCode[]>([])
const areas = ref<CodeDetail[]>([])
const stages = ref<CodeDetail[]>([])
const loading = ref(true)
const loadError = ref('')
const status = ref('')
const saving = ref(false)
const showInactive = ref(false)
const panel = ref<Panel>(null)
const form = reactive<WorkCodeForm>(emptyWorkCode())
const errors = ref<FormErrors>({})
const formError = ref('')
const dialogTarget = ref<WorkCode | null>(null)
const dialogError = ref('')
const headingRef = ref<HTMLElement | null>(null)

const rows = computed(() => (showInactive.value ? codes.value : codes.value.filter((c) => c.is_active)))
const selected = computed(() => {
  const p = panel.value
  return p && p.mode !== 'create' ? (codes.value.find((c) => c.work_code_id === p.id) ?? null) : null
})
const nameOf = (list: CodeDetail[], id: string | null) => list.find((d) => d.detail_id === id)?.detail_name ?? '-'
const toOptions = (list: CodeDetail[]) => list.filter(isSelectable).map((d) => ({ value: d.detail_id, label: d.detail_name }))
const areaOptions = computed(() => toOptions(areas.value))
const stageOptions = computed(() => toOptions(stages.value))

async function focusHeading() {
  await nextTick()
  headingRef.value?.focus()
}
async function load() {
  loading.value = true
  loadError.value = ''
  try {
    ;[codes.value, areas.value, stages.value] = await Promise.all([listWorkCodes(), listAllByGroup('WORK_AREA'), listAllByGroup('GROWTH_STAGE')])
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
}
function startCreate() {
  Object.assign(form, emptyWorkCode())
  reset()
  status.value = ''
  panel.value = { mode: 'create' }
  void focusHeading()
}
function startEdit(c: WorkCode) {
  Object.assign(form, { work_code: c.work_code, work_name: c.work_name, work_area_detail_id: c.work_area_detail_id ?? '', growth_stage_detail_id: c.growth_stage_detail_id ?? '' })
  reset()
  status.value = ''
  panel.value = { mode: 'edit', id: c.work_code_id }
  void focusHeading()
}
function show(c: WorkCode) {
  panel.value = { mode: 'view', id: c.work_code_id }
  reset()
  void focusHeading()
}
function cancel() {
  const p = panel.value
  panel.value = p && p.mode === 'edit' ? { mode: 'view', id: p.id } : null
  reset()
}

async function save() {
  status.value = ''
  formError.value = ''
  const p = panel.value
  if (!p || p.mode === 'view') return
  errors.value = validateWorkCode(form)
  if (Object.keys(errors.value).length > 0) return
  saving.value = true
  try {
    if (p.mode === 'create') {
      await createWorkCode(workCodeCreateBody(form))
      status.value = '작업코드를 등록했습니다.'
      panel.value = null
    } else {
      const patch = workCodePatch(selected.value!, form)
      if (Object.keys(patch).length === 0) {
        status.value = '변경된 내용이 없습니다.'
        panel.value = { mode: 'view', id: p.id }
        return
      }
      await updateWorkCode(p.id, patch)
      status.value = '작업코드를 수정했습니다.'
      panel.value = { mode: 'view', id: p.id }
    }
    await load()
  } catch (e) {
    const s = serverError(isApiError(e) ? e : null, ['work_code', 'work_name', 'work_area_detail_id', 'growth_stage_detail_id'])
    errors.value = s.fields
    formError.value = s.message
    if (isApiError(e) && (e.status === 404 || e.status === 409)) void load()
  } finally {
    saving.value = false
  }
}

async function confirmStop(reason: string) {
  const t = dialogTarget.value
  if (!t) return
  saving.value = true
  dialogError.value = ''
  try {
    await updateWorkCode(t.work_code_id, { is_active: false, reason })
    dialogTarget.value = null
    status.value = '작업코드를 사용 중지했습니다.'
    if (!showInactive.value) panel.value = null
    await load()
  } catch (e) {
    const s = serverError(isApiError(e) ? e : null, [])
    dialogError.value = s.message || s.fields.reason || '요청을 처리하지 못했습니다.'
    if (isApiError(e) && (e.status === 404 || e.status === 409)) void load()
  } finally {
    saving.value = false
  }
}

const fieldState = (k: string) => (errors.value[k] ? 'error' : 'default')
const formTitle = computed(() => (panel.value?.mode === 'create' ? '작업코드 등록' : '작업코드 수정'))
</script>

<template>
  <MasterLayout title="표준작업코드 관리" lead="표준 작업코드(작업영역·생육단계)를 등록하고 관리합니다. 삭제는 없으며 사용 중지 사유가 기록됩니다.">
    <p v-if="!canManage" class="master-note">조회 전용입니다. 등록·수정은 기준정보 관리 권한(농장 대표·시스템 관리자)이 필요합니다.</p>
    <p v-if="status" class="master-status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <div class="master-split">
      <section class="master-list" aria-label="작업코드 목록" tabindex="0">
        <div class="master-toolbar">
          <label class="master-check"><input v-model="showInactive" type="checkbox" />사용 중지 항목 포함</label>
          <BaseButton v-if="canManage" @click="startCreate">작업코드 추가</BaseButton>
        </div>
        <p v-if="loading" class="master-empty" aria-busy="true">불러오는 중입니다.</p>
        <p v-else-if="rows.length === 0" class="master-empty">등록된 항목이 없습니다.</p>
        <table v-else class="master-table">
          <thead>
            <tr>
              <th scope="col">작업코드</th>
              <th scope="col">작업명</th>
              <th scope="col">작업영역</th>
              <th scope="col">생육단계</th>
              <th scope="col">사용여부</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="c in rows" :key="c.work_code_id" :class="{ 'is-selected': selected?.work_code_id === c.work_code_id, 'is-inactive': !c.is_active }">
              <td data-label="작업코드">
                <button type="button" class="master-link" :aria-current="selected?.work_code_id === c.work_code_id ? 'true' : undefined" @click="show(c)">{{ c.work_code }}</button>
              </td>
              <td data-label="작업명">{{ c.work_name }}</td>
              <td data-label="작업영역">{{ nameOf(areas, c.work_area_detail_id) }}</td>
              <td data-label="생육단계">{{ nameOf(stages, c.growth_stage_detail_id) }}</td>
              <td data-label="사용여부">{{ c.is_active ? '사용' : '사용 중지' }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section v-if="panel" class="master-detail" aria-label="작업코드 상세" tabindex="0">
        <template v-if="panel.mode === 'view' && selected">
          <h2 ref="headingRef" tabindex="-1">{{ selected.work_name }}</h2>
          <dl class="master-dl">
            <dt>작업코드</dt>
            <dd>{{ selected.work_code }}</dd>
            <dt>작업명</dt>
            <dd>{{ selected.work_name }}</dd>
            <dt>작업영역</dt>
            <dd>{{ nameOf(areas, selected.work_area_detail_id) }}</dd>
            <dt>생육단계</dt>
            <dd>{{ nameOf(stages, selected.growth_stage_detail_id) }}</dd>
            <dt>사용여부</dt>
            <dd>{{ selected.is_active ? '사용' : '사용 중지' }}</dd>
          </dl>
          <div v-if="canManage && selected.is_active" class="master-actions">
            <BaseButton weight="outline" intent="danger" @click="dialogTarget = selected">사용 중지</BaseButton>
            <BaseButton @click="startEdit(selected)">수정</BaseButton>
          </div>
        </template>

        <form v-else-if="panel.mode !== 'view'" class="master-form" novalidate @submit.prevent="save">
          <h2 ref="headingRef" tabindex="-1">{{ formTitle }}</h2>
          <BaseBanner v-if="formError" tone="danger">{{ formError }}</BaseBanner>
          <BaseInput id="f-work-code" v-model="form.work_code" label="작업코드" required :state="fieldState('work_code')" :error-message="errors.work_code" helper-text="다른 작업코드와 겹치면 안 됩니다. 작업계획·일지가 쓰는 코드의 값은 바꿀 수 없습니다." />
          <BaseInput id="f-work-name" v-model="form.work_name" label="작업명" required :state="fieldState('work_name')" :error-message="errors.work_name" />
          <FormSelect id="f-work-area" v-model="form.work_area_detail_id" label="작업영역" required :options="areaOptions" placeholder="선택" :error-message="errors.work_area_detail_id" />
          <FormSelect id="f-work-stage" v-model="form.growth_stage_detail_id" label="생육단계" required :options="stageOptions" placeholder="선택" :error-message="errors.growth_stage_detail_id" />
          <div class="master-form__actions">
            <BaseButton weight="outline" @click="cancel">취소</BaseButton>
            <BaseButton type="submit" :loading="saving">저장</BaseButton>
          </div>
        </form>
      </section>
    </div>

    <MasterReasonDialog
      :open="dialogTarget !== null"
      :title="`작업코드 사용 중지 — ${dialogTarget?.work_code ?? ''}`"
      confirm-label="사용 중지"
      :busy="saving"
      :error="dialogError"
      @confirm="confirmStop"
      @cancel="dialogTarget = null"
    />
  </MasterLayout>
</template>
