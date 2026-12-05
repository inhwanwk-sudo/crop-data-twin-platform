<script setup lang="ts">
// @trace FR-PLAN-01 FR-PLAN-02 FR-PLAN-05
// SCR-PLAN-02 작업계획 등록/수정/재할당 (PC, DOM-04). One screen, three modes (ADR-0142, no modal in this project):
//   register: every field            -> POST /work-plans
//   edit    : 예정일·목표작업량·변경 사유 only (the rest read-only)            -> PATCH /work-plans/{id}
//   reassign: 새 담당자·재할당 사유 only (work_plan only, work_log untouched, ADR-0051) -> POST /work-plans/{id}/reassign
// The assignee candidates are the people assigned to the cycle (no candidate endpoint exists); the server decides on save
// (422 not_a_candidate, 409 for an executed plan, 409 CLOSED_PERIOD -> reopen guidance). Offline: PC not supported (spec).
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { createPlan, listCycles, listHistory, listPlans, listWorkCodes, patchPlan, reassignPlan } from '../api'
import PlanHistory from '../components/PlanHistory.vue'
import { describeError } from '../errors'
import { setFlash } from '../flash'
import { assigneeText, candidateLabel, candidatesOf, loadAssignments, nameBook } from '../lookups'
import {
  buildCreateBody,
  buildPatchBody,
  buildReassignBody,
  editFormOf,
  emptyRegisterForm,
  formatNumber,
  isOpen,
  quantityText,
  statusLabel,
  validateEdit,
  validateReassign,
  validateRegister,
  type EditForm,
  type FormMode,
  type ReassignForm,
  type RegisterForm,
} from '../rules'
import type { Candidate, CycleOption, HistoryRecord, PlanRecord, WorkCodeOption } from '../types'
import '../work_plan.css'

const props = defineProps<{ mode: FormMode }>()
const access = useAccessStore()
const route = useRoute()
const router = useRouter()

const planId = typeof route.params.planId === 'string' ? route.params.planId : ''
const queryCycle = typeof route.query.crop_cycle_id === 'string' ? route.query.crop_cycle_id : ''

const cycles = ref<CycleOption[]>([])
const workCodes = ref<WorkCodeOption[]>([])
const assignments = ref<Candidate[]>([])
const plan = ref<PlanRecord | null>(null)
const history = ref<HistoryRecord[]>([])
const historyLoading = ref(false)
const historyError = ref('')
const loading = ref(true)
const loadBanner = ref('')
const notFound = ref(false)
const busy = ref(false)
const banner = ref('')
const serverErrors = ref<Record<string, string>>({})
const clientErrors = ref<Record<string, string>>({})
const headingRef = ref<HTMLElement | null>(null)

const reg = reactive<RegisterForm>(emptyRegisterForm(queryCycle))
const edit = reactive<EditForm>({ planned_date: '', target_quantity: '', reason: '' })
const re = reactive<ReassignForm>({ new_assignee_id: '', reason: '' })

const book = computed(() => nameBook(assignments.value))
const nameOf = (id: string | null) => assigneeText(book.value, id)
const REGISTERABLE = new Set(['PLANNED', 'IN_PROGRESS', 'HARVESTED'])
const cycleOptions = computed(() => cycles.value.filter((c) => REGISTERABLE.has(c.status) || c.crop_cycle_id === reg.crop_cycle_id))
const activeCycle = computed(() => (props.mode === 'register' ? reg.crop_cycle_id : (plan.value?.crop_cycle_id ?? queryCycle)))
const candidates = computed(() => {
  const list = candidatesOf(assignments.value, activeCycle.value)
  return props.mode === 'reassign' ? list.filter((c) => c.app_user_id !== plan.value?.assignee_id) : list
})
const noCandidateNote = computed(() =>
  activeCycle.value && candidates.value.length === 0 && !loading.value ? '이 작형에 배정된 담당자가 없습니다. 필지 관리에서 담당자를 먼저 배정해 주세요.' : '',
)
const editable = computed(() => (props.mode === 'register' ? true : plan.value ? isOpen(plan.value.status) : false))
const title = computed(() => (props.mode === 'register' ? '작업계획 등록' : props.mode === 'edit' ? '작업계획 수정(일정 변경)' : '담당자 재할당'))
const submitLabel = computed(() => (props.mode === 'register' ? '계획 등록' : props.mode === 'edit' ? '일정 변경 저장' : '담당자 변경 확정'))
const backLink = computed(() => (activeCycle.value ? `/work-plans?crop_cycle_id=${encodeURIComponent(activeCycle.value)}` : '/work-plans'))
const err = (k: string): string | undefined => clientErrors.value[k] ?? serverErrors.value[k]
const state = (k: string) => (err(k) ? 'is-error' : '')
const describedBy = (k: string) => (err(k) ? `wp-${k}-error` : undefined)

async function refreshAssignments(cycleId: string) {
  if (!cycleId) return
  assignments.value = await loadAssignments(cycles.value, [cycleId])
}

async function loadHistory() {
  const farm = access.activeFarmId
  if (!farm || !planId) return
  historyLoading.value = true
  historyError.value = ''
  try {
    history.value = await listHistory(planId, farm)
  } catch (e) {
    history.value = []
    historyError.value = describeError(e, []).banner
  } finally {
    historyLoading.value = false
  }
}

async function init() {
  const farm = access.activeFarmId
  if (!farm) return
  loading.value = true
  loadBanner.value = ''
  try {
    if (access.can('CROP_CYCLE_VIEW')) {
      try {
        cycles.value = await listCycles(farm)
      } catch {
        cycles.value = []
      }
    }
    if (props.mode === 'register') {
      try {
        workCodes.value = await listWorkCodes()
      } catch {
        loadBanner.value = '작업코드 목록을 불러오지 못했습니다. 작업코드 조회 권한을 확인해 주세요.'
      }
      await refreshAssignments(reg.crop_cycle_id)
    } else {
      const list = await listPlans({ farmBusinessId: farm, cropCycleId: queryCycle })
      plan.value = list.find((p) => p.work_plan_id === planId) ?? null
      notFound.value = plan.value === null
      if (plan.value) {
        Object.assign(edit, editFormOf(plan.value))
        await refreshAssignments(plan.value.crop_cycle_id)
        void loadHistory()
      }
    }
  } catch (e) {
    loadBanner.value = describeError(e, []).banner
  } finally {
    loading.value = false
    await nextTick()
    headingRef.value?.focus()
  }
}
watch(() => access.activeFarmId, () => void init(), { immediate: true })

watch(
  () => reg.crop_cycle_id,
  async (id) => {
    reg.assignee_id = ''
    await refreshAssignments(id)
  },
)

const KNOWN: Record<FormMode, string[]> = {
  register: ['crop_cycle_id', 'work_code_id', 'planned_date', 'target_quantity', 'target_unit', 'expected_cost_amount', 'assignee_id'],
  edit: ['planned_date', 'target_quantity', 'reason'],
  reassign: ['new_assignee_id', 'reason'],
}

async function submit() {
  serverErrors.value = {}
  banner.value = ''
  const farm = access.activeFarmId
  if (!farm) return
  if (props.mode === 'register') clientErrors.value = validateRegister(reg)
  else if (plan.value && props.mode === 'edit') clientErrors.value = validateEdit(plan.value, edit)
  else if (plan.value) clientErrors.value = validateReassign(plan.value, re)
  if (Object.keys(clientErrors.value).length > 0) return
  busy.value = true
  try {
    if (props.mode === 'register') {
      await createPlan(farm, buildCreateBody(reg))
      setFlash('계획을 등록했습니다.')
    } else if (plan.value && props.mode === 'edit') {
      await patchPlan(plan.value.work_plan_id, buildPatchBody(plan.value, edit))
      setFlash('일정을 변경했습니다.')
    } else if (plan.value) {
      await reassignPlan(plan.value.work_plan_id, buildReassignBody(re))
      setFlash('담당자를 변경했습니다.')
    }
    await router.push(backLink.value)
  } catch (e) {
    const v = describeError(e, KNOWN[props.mode])
    serverErrors.value = v.fields
    banner.value = v.banner
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="wp-page wp-page--form">
    <h1 ref="headingRef" tabindex="-1">{{ title }}</h1>
    <p class="wp-context">{{ activeCycle ? `작형: ${activeCycle}` : '신규 계획' }}</p>
    <BaseBanner v-if="loadBanner" tone="danger">{{ loadBanner }}</BaseBanner>
    <BaseBanner v-if="notFound && !loading" tone="danger">작업계획을 찾을 수 없습니다. 목록에서 다시 선택해 주세요.</BaseBanner>

    <div class="wp-form-split">
      <form v-if="(mode === 'register' || plan) && !loading" class="wp-form" novalidate :aria-label="title" @submit.prevent="submit">
        <ClosedAwareBanner v-if="banner" :text="banner" />

        <!-- register: the plan is new, every field is an input -->
        <template v-if="mode === 'register'">
          <div class="form-field">
            <label class="form-label form-label--required" for="wp-crop_cycle_id">작형</label>
            <select id="wp-crop_cycle_id" v-model="reg.crop_cycle_id" class="form-control" :class="state('crop_cycle_id')" aria-required="true" :aria-invalid="err('crop_cycle_id') ? 'true' : undefined" :aria-describedby="describedBy('crop_cycle_id')">
              <option value="">선택</option>
              <option v-for="c in cycleOptions" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
            </select>
            <p v-if="err('crop_cycle_id')" id="wp-crop_cycle_id-error" class="form-error-msg">{{ err('crop_cycle_id') }}</p>
          </div>
          <div class="form-field">
            <label class="form-label form-label--required" for="wp-work_code_id">작업코드</label>
            <select id="wp-work_code_id" v-model="reg.work_code_id" class="form-control" :class="state('work_code_id')" aria-required="true" :aria-invalid="err('work_code_id') ? 'true' : undefined" :aria-describedby="describedBy('work_code_id')">
              <option value="">선택</option>
              <option v-for="w in workCodes" :key="w.work_code_id" :value="w.work_code_id">{{ w.work_name }}</option>
            </select>
            <p v-if="err('work_code_id')" id="wp-work_code_id-error" class="form-error-msg">{{ err('work_code_id') }}</p>
          </div>
          <div class="form-field">
            <label class="form-label form-label--required" for="wp-planned_date">예정일</label>
            <input id="wp-planned_date" v-model="reg.planned_date" type="date" class="form-control" :class="state('planned_date')" aria-required="true" :aria-invalid="err('planned_date') ? 'true' : undefined" :aria-describedby="describedBy('planned_date')" />
            <p v-if="err('planned_date')" id="wp-planned_date-error" class="form-error-msg">{{ err('planned_date') }}</p>
          </div>
          <div class="wp-row">
            <div class="form-field">
              <label class="form-label form-label--required" for="wp-target_quantity">목표작업량</label>
              <input id="wp-target_quantity" v-model="reg.target_quantity" type="text" inputmode="decimal" autocomplete="off" class="form-control" :class="state('target_quantity')" aria-required="true" :aria-invalid="err('target_quantity') ? 'true' : undefined" :aria-describedby="describedBy('target_quantity')" />
              <p v-if="err('target_quantity')" id="wp-target_quantity-error" class="form-error-msg">{{ err('target_quantity') }}</p>
            </div>
            <div class="form-field">
              <label class="form-label" for="wp-target_unit">단위</label>
              <input id="wp-target_unit" v-model="reg.target_unit" type="text" autocomplete="off" class="form-control" :class="state('target_unit')" :aria-invalid="err('target_unit') ? 'true' : undefined" :aria-describedby="describedBy('target_unit')" />
              <p v-if="err('target_unit')" id="wp-target_unit-error" class="form-error-msg">{{ err('target_unit') }}</p>
            </div>
          </div>
          <div class="form-field">
            <label class="form-label" for="wp-expected_cost_amount">예상비용(원)</label>
            <input id="wp-expected_cost_amount" v-model="reg.expected_cost_amount" type="text" inputmode="numeric" autocomplete="off" class="form-control" :class="state('expected_cost_amount')" :aria-invalid="err('expected_cost_amount') ? 'true' : undefined" :aria-describedby="describedBy('expected_cost_amount')" />
            <p v-if="err('expected_cost_amount')" id="wp-expected_cost_amount-error" class="form-error-msg">{{ err('expected_cost_amount') }}</p>
          </div>
          <div class="form-field">
            <label class="form-label form-label--required" for="wp-assignee_id">담당자</label>
            <select id="wp-assignee_id" v-model="reg.assignee_id" class="form-control" :class="state('assignee_id')" aria-required="true" :aria-invalid="err('assignee_id') ? 'true' : undefined" :aria-describedby="describedBy('assignee_id')">
              <option value="">선택</option>
              <option v-for="c in candidates" :key="c.app_user_id" :value="c.app_user_id">{{ candidateLabel(c) }}</option>
            </select>
            <p v-if="err('assignee_id')" id="wp-assignee_id-error" class="form-error-msg">{{ err('assignee_id') }}</p>
            <p v-if="noCandidateNote" class="wp-hint">{{ noCandidateNote }}</p>
            <p v-else class="wp-hint">이 작형에 배정된 작업자·농장 관리자만 선택할 수 있습니다. 최종 확인은 저장할 때 서버가 합니다.</p>
          </div>
        </template>

        <!-- edit / reassign: the plan exists; what cannot change is plain read-only text -->
        <template v-else-if="plan">
          <dl class="wp-dl">
            <dt>작업</dt>
            <dd>{{ plan.work_name ?? plan.work_code }}</dd>
            <template v-if="mode === 'reassign'">
              <dt>예정일</dt>
              <dd>{{ plan.planned_date }}</dd>
              <dt>목표작업량</dt>
              <dd>{{ quantityText(plan) }}</dd>
              <dt>현재 담당자</dt>
              <dd>{{ nameOf(plan.assignee_id) }}</dd>
            </template>
            <template v-else>
              <dt>담당자</dt>
              <dd>{{ nameOf(plan.assignee_id) }}</dd>
              <dt>단위</dt>
              <dd>{{ plan.target_unit ?? '-' }}</dd>
              <template v-if="plan.expected_cost_amount !== undefined">
                <dt>예상비용</dt>
                <dd>{{ formatNumber(plan.expected_cost_amount) }}</dd>
              </template>
            </template>
            <dt>상태</dt>
            <dd>{{ statusLabel(plan.status) }}</dd>
          </dl>

          <p v-if="!editable" class="wp-hint wp-hint--strong">{{ plan.status === 'COMPLETED' ? '완료된 계획은 수정할 수 없습니다.' : plan.status === 'CANCELLED' ? '취소된 계획은 읽기 전용입니다.' : '이 상태의 계획은 수정할 수 없습니다.' }}</p>

          <template v-else-if="mode === 'edit'">
            <div class="form-field">
              <label class="form-label form-label--required" for="wp-planned_date">예정일</label>
              <input id="wp-planned_date" v-model="edit.planned_date" type="date" class="form-control" :class="state('planned_date')" aria-required="true" :aria-invalid="err('planned_date') ? 'true' : undefined" :aria-describedby="describedBy('planned_date')" />
              <p v-if="err('planned_date')" id="wp-planned_date-error" class="form-error-msg">{{ err('planned_date') }}</p>
            </div>
            <div class="form-field">
              <label class="form-label form-label--required" for="wp-target_quantity">목표작업량</label>
              <input id="wp-target_quantity" v-model="edit.target_quantity" type="text" inputmode="decimal" autocomplete="off" class="form-control" :class="state('target_quantity')" aria-required="true" :aria-invalid="err('target_quantity') ? 'true' : undefined" :aria-describedby="describedBy('target_quantity')" />
              <p v-if="err('target_quantity')" id="wp-target_quantity-error" class="form-error-msg">{{ err('target_quantity') }}</p>
            </div>
            <div class="form-field">
              <label class="form-label form-label--required" for="wp-reason">변경 사유</label>
              <textarea id="wp-reason" v-model="edit.reason" rows="3" class="form-control" :class="state('reason')" aria-required="true" :aria-invalid="err('reason') ? 'true' : undefined" :aria-describedby="describedBy('reason')" />
              <p v-if="err('reason')" id="wp-reason-error" class="form-error-msg">{{ err('reason') }}</p>
              <p class="wp-hint">변경 내용과 사유는 변경 이력에 남습니다.</p>
            </div>
          </template>

          <template v-else>
            <div class="form-field">
              <label class="form-label form-label--required" for="wp-new_assignee_id">새 담당자</label>
              <select id="wp-new_assignee_id" v-model="re.new_assignee_id" class="form-control" :class="state('new_assignee_id')" aria-required="true" :aria-invalid="err('new_assignee_id') ? 'true' : undefined" :aria-describedby="describedBy('new_assignee_id')">
                <option value="">선택</option>
                <option v-for="c in candidates" :key="c.app_user_id" :value="c.app_user_id">{{ candidateLabel(c) }}</option>
              </select>
              <p v-if="err('new_assignee_id')" id="wp-new_assignee_id-error" class="form-error-msg">{{ err('new_assignee_id') }}</p>
              <p v-if="noCandidateNote" class="wp-hint">{{ noCandidateNote }}</p>
            </div>
            <div class="form-field">
              <label class="form-label form-label--required" for="wp-reason">재할당 사유</label>
              <textarea id="wp-reason" v-model="re.reason" rows="3" class="form-control" :class="state('reason')" aria-required="true" :aria-invalid="err('reason') ? 'true' : undefined" :aria-describedby="describedBy('reason')" />
              <p v-if="err('reason')" id="wp-reason-error" class="form-error-msg">{{ err('reason') }}</p>
              <p class="wp-hint">작업계획의 담당자만 바뀝니다. 이미 등록된 작업일지의 작성자는 바뀌지 않습니다.</p>
            </div>
          </template>
        </template>

        <div class="wp-actions wp-actions--end">
          <BaseButton weight="outline" :to="backLink">목록으로</BaseButton>
          <BaseButton v-if="editable" type="submit" :loading="busy">{{ submitLabel }}</BaseButton>
        </div>
      </form>
      <p v-else-if="loading" class="wp-empty" aria-busy="true">불러오는 중입니다.</p>
      <div v-if="notFound && !loading" class="wp-actions"><BaseButton weight="outline" :to="backLink">목록으로</BaseButton></div>

      <PlanHistory v-if="mode !== 'register' && plan" :items="history" :loading="historyLoading" :error="historyError" :name-of="nameOf" />
    </div>
  </div>
</template>
