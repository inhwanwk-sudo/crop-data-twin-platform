<script setup lang="ts">
// @trace FR-COST-08 FR-COST-09 FR-COST-01
// SCR-COST-01 상세 패널 (ADR-0115: every row action lives here). Manual rows: 수정 / 비용 취소 with a mandatory reason (ADR-0054 pattern B/A). Automatic rows:
// disabled, "원천 작업일지에서 처리". Allocated rows: only the whole group (재배분 / 배분 취소). No permission = hidden; impossible = disabled + reason.
// Money requests: one Idempotency-Key per intent, the same key for a retry of the same content (src/features/cost/intent.ts); a closed month guides to the
// reopen request. The panel never recomputes money; after every change the page reloads the server's figures.
import { computed, reactive, ref, watch } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { cancelAllocation, cancelCost, listCosts, patchCost, reallocate } from '../api'
import { describeError } from '../errors'
import { createIntent } from '../intent'
import {
  buildCancelBody,
  buildPatchBody,
  buildReallocationBody,
  categoryLabel,
  formFromRow,
  allocationLabel,
  kindLabel,
  kindOf,
  monthOf,
  recognitionLabel,
  rowActions,
  subsidyTypeLabel,
  validateCorrection,
  validateReason,
  won,
  type AllocForm,
  type ItemOption,
} from '../rules'
import type { CostRow } from '../types'
import AllocationForm from './AllocationForm.vue'

const props = defineProps<{ row: CostRow; canEdit: boolean; lockedMonths: ReadonlySet<string>; items: ItemOption[]; cycles: string[]; farm: string; prep?: boolean }>()
const emit = defineEmits<{ changed: [message: string]; locked: [month: string] }>()

type Mode = 'none' | 'edit' | 'cancel' | 'regroup' | 'cancelGroup'
const mode = ref<Mode>('none')
const busy = ref(false)
const error = ref('')
const fieldErrors = ref<Record<string, string>>({})
const touched = ref(false)
const reason = ref('')
const form = reactive(formFromRow(props.row))
const intent = createIntent()

const kind = computed(() => kindOf(props.row))
const actions = computed(() => rowActions(props.row, { canEdit: props.canEdit, lockedMonths: props.lockedMonths, prep: props.prep }))
const reasons = computed(() => [...new Set([actions.value.edit, actions.value.cancel, actions.value.group].filter((a) => a.visible && !a.enabled && a.reason).map((a) => a.reason))])
const itemName = computed(() => props.row.subsidy_name ?? props.row.cost_detail_name ?? props.row.cost_detail_code ?? '')
const options = computed(() => (!props.row.cost_detail_code_id || props.items.some((o) => o.id === props.row.cost_detail_code_id) ? props.items : [...props.items, { id: props.row.cost_detail_code_id as string, code: props.row.cost_detail_code ?? '', name: props.row.cost_detail_name ?? '현재 항목', category: props.row.cost_category, categoryName: categoryLabel(props.row.cost_category) }]))
const fieldReason = computed(() => (touched.value ? validateReason(reason.value) : ''))
const formErrors = computed(() => (touched.value ? validateCorrection(form, props.row) : {}))
const err = (k: string) => formErrors.value[k] || fieldErrors.value[k] || ''

// ---- the allocation group as the server holds it (rows of every cycle of the farm that carry the group id) ------------------------------------------
const group = ref<CostRow[]>([])
const groupError = ref('')
async function loadGroup() {
  group.value = []
  groupError.value = ''
  const gid = props.row.allocation_group_id
  if (kind.value !== 'ALLOCATED' || !gid) return
  try {
    const lists = await Promise.all(props.cycles.map((c) => listCosts(c, props.farm)))
    group.value = lists.flatMap((l) => l.items).filter((r) => r.allocation_group_id === gid)
  } catch (e) {
    groupError.value = describeError(e, []).banner
  }
}
watch(() => props.row.cost_log_id + props.row.updated_at, () => {
  Object.assign(form, formFromRow(props.row))
  mode.value = 'none'
  error.value = ''
  fieldErrors.value = {}
  touched.value = false
  reason.value = ''
  intent.done()
  void loadGroup()
}, { immediate: true })

const groupVersion = computed(() => group.value.map((r) => r.updated_at).sort().at(-1) ?? props.row.updated_at)
const regroupInitial = computed<AllocForm>(() => {
  const live = new Map(group.value.map((r) => [r.crop_cycle_id, r]))
  const total = group.value.reduce((a, r) => a + Math.round((r.amount ?? 0) * 100), 0) / 100
  return {
    cost_detail_code_id: props.row.cost_detail_code_id ?? '',
    amount: String(total || ''),
    allocation_basis: props.row.allocation_basis ?? '',
    incurred_date: props.row.incurred_date,
    targets: props.cycles.map((c) => {
      const r = live.get(c)
      const on = !!r && (r.amount ?? 0) > 0
      return { crop_cycle_id: c, selected: on, amount: on ? String(r!.amount) : '' }
    }),
  }
})

function open(m: Mode) {
  mode.value = m
  error.value = ''
  fieldErrors.value = {}
  touched.value = false
  reason.value = ''
}

async function run(known: string[], call: (key: string) => Promise<unknown>, signature: string, ok: string) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  fieldErrors.value = {}
  try {
    await call(intent.keyFor(signature))
    intent.done()
    emit('changed', ok)
  } catch (e) {
    const v = describeError(e, known)
    fieldErrors.value = v.fields
    error.value = v.banner
    if (v.closed) {
      // WO-439: the form (and the typed reason/values) stays open; the reopen guidance is added inside it. The row actions turn disabled once the form is left.
      emit('locked', monthOf(props.row.incurred_date))
    }
  } finally {
    busy.value = false
  }
}

function saveEdit() {
  touched.value = true
  if (Object.keys(validateCorrection(form, props.row)).length > 0) return
  const body = buildPatchBody(form, props.row)
  void run(['cost_detail_code_id', 'amount', 'incurred_date', 'reason'], (k) => patchCost(props.row.cost_log_id, body, k), JSON.stringify(body), '비용을 정정했습니다.')
}
function saveCancel() {
  touched.value = true
  if (validateReason(reason.value)) return
  const body = buildCancelBody(reason.value, props.row)
  void run(['reason'], (k) => cancelCost(props.row.cost_log_id, body, k), JSON.stringify(body), '비용을 취소했습니다.')
}
function saveCancelGroup() {
  touched.value = true
  if (validateReason(reason.value)) return
  const body: Record<string, unknown> = { reason: reason.value.trim(), expected_updated_at: groupVersion.value }
  void run(['reason'], (k) => cancelAllocation(props.row.allocation_group_id!, body, k), JSON.stringify(body), '배분을 취소했습니다.')
}
function saveRegroup(f: AllocForm, why: string) {
  const body = buildReallocationBody(f, why, groupVersion.value)
  void run(['amount', 'allocation_basis', 'target_crop_cycle_ids', 'allocated_amounts', 'reason'], (k) => reallocate(props.row.allocation_group_id!, body, k), JSON.stringify(body), '배분을 재배분했습니다.')
}
</script>

<template>
  <section class="cs-panel" aria-label="비용 상세">
    <h2>비용 상세</h2>
    <dl class="cs-dl">
      <dt>발생일</dt>
      <dd>{{ row.incurred_date }}</dd>
      <dt>비용 항목</dt>
      <dd>{{ itemName }}</dd>
      <dt>분류</dt>
      <dd>{{ categoryLabel(row.cost_category) }}</dd>
      <dt>구분</dt>
      <dd>{{ kindLabel(kind) }}</dd>
      <dt>인식 기준</dt>
      <dd>{{ recognitionLabel(row.recognition_basis) }}</dd>
      <dt>금액</dt>
      <dd>{{ won(row.amount) }}</dd>
      <template v-if="row.subsidy_type_code">
        <dt>보조금 유형</dt>
        <dd>{{ subsidyTypeLabel(row.subsidy_type_code) }}</dd>
      </template>
      <template v-if="row.allocation_basis">
        <dt>배분 기준</dt>
        <dd>{{ allocationLabel(row.allocation_basis) }}</dd>
      </template>
      <template v-if="row.is_cancelled">
        <dt>상태</dt>
        <dd>취소됨 ({{ row.cancel_reason }})</dd>
      </template>
    </dl>

    <div v-if="kind === 'ALLOCATED'" class="cs-section" aria-label="배분 묶음 구성">
      <h3>배분 묶음 구성</h3>
      <ClosedAwareBanner v-if="groupError" :text="groupError" />
      <table v-else class="cs-table">
        <thead><tr><th scope="col">작형</th><th scope="col" class="num">배분 금액</th></tr></thead>
        <tbody>
          <tr v-for="r in group" :key="r.cost_log_id"><td>{{ r.crop_cycle_id }}</td><td class="num">{{ won(r.amount) }}</td></tr>
        </tbody>
      </table>
    </div>

    <div v-if="canEdit && mode === 'none'" class="cs-actions">
      <template v-if="kind !== 'ALLOCATED'">
        <button v-if="actions.edit.visible" type="button" class="btn btn--filled btn--neutral btn--md" :disabled="!actions.edit.enabled" :title="actions.edit.reason || undefined" @click="open('edit')">수정</button>
        <button v-if="actions.cancel.visible" type="button" class="btn btn--outline btn--danger btn--md" :disabled="!actions.cancel.enabled" :title="actions.cancel.reason || undefined" @click="open('cancel')">비용 취소</button>
      </template>
      <template v-else>
        <button type="button" class="btn btn--filled btn--neutral btn--md" disabled :title="actions.edit.reason">수정</button>
        <button v-if="actions.group.visible" type="button" class="btn btn--filled btn--neutral btn--md" :disabled="!actions.group.enabled" :title="actions.group.reason || undefined" @click="open('regroup')">재배분</button>
        <button v-if="actions.group.visible" type="button" class="btn btn--outline btn--danger btn--md" :disabled="!actions.group.enabled" :title="actions.group.reason || undefined" @click="open('cancelGroup')">배분 취소</button>
      </template>
    </div>
    <p v-for="r in reasons" :key="r" class="cs-hint">{{ r }}</p>
    <p v-if="kind === 'AUTO' && canEdit"><RouterLink to="/work-logs">원천 작업일지 보기</RouterLink></p>
    <ClosedAwareBanner v-if="error && mode === 'none'" :text="error" />

    <form v-if="mode === 'edit'" class="cs-inline" aria-label="비용 정정" novalidate @submit.prevent="saveEdit">
      <p class="cs-hint">마감 전 기록만 정정할 수 있습니다. 정정 사유는 변경 이력에 남습니다.</p>
      <div class="form-field">
        <label class="form-label" for="cs-e-item">비용 항목</label>
        <select id="cs-e-item" v-model="form.cost_detail_code_id" class="form-control">
          <option v-for="o in options" :key="o.id" :value="o.id">{{ o.name }}</option>
        </select>
        <p v-if="err('cost_detail_code_id')" class="form-error-msg">{{ err('cost_detail_code_id') }}</p>
      </div>
      <div class="form-field">
        <label class="form-label" for="cs-e-amount">금액(원)</label>
        <input id="cs-e-amount" v-model="form.amount" class="form-control" :class="{ 'is-error': !!err('amount') }" type="text" inputmode="decimal" :aria-invalid="err('amount') ? 'true' : undefined" />
        <p v-if="err('amount')" class="form-error-msg">{{ err('amount') }}</p>
      </div>
      <div class="form-field">
        <label class="form-label" for="cs-e-date">발생일</label>
        <input id="cs-e-date" v-model="form.incurred_date" class="form-control" type="date" />
        <p v-if="err('incurred_date')" class="form-error-msg">{{ err('incurred_date') }}</p>
      </div>
      <div class="form-field">
        <label class="form-label form-label--required" for="cs-e-reason">정정 사유</label>
        <textarea id="cs-e-reason" v-model="form.reason" class="form-control" rows="2" aria-required="true" :aria-invalid="err('reason') ? 'true' : undefined" />
        <p v-if="err('reason')" class="form-error-msg">{{ err('reason') }}</p>
      </div>
      <p v-if="formErrors._form" class="form-error-msg" role="alert">{{ formErrors._form }}</p>
      <ClosedAwareBanner v-if="error" :text="error" />
      <div class="cs-actions cs-actions--end">
        <button type="button" class="btn btn--outline btn--neutral btn--md" @click="mode = 'none'">돌아가기</button>
        <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">정정 저장</button>
      </div>
    </form>

    <form v-if="mode === 'cancel' || mode === 'cancelGroup'" class="cs-inline" :aria-label="mode === 'cancel' ? '비용 취소 사유' : '배분 취소 사유'" novalidate @submit.prevent="mode === 'cancel' ? saveCancel() : saveCancelGroup()">
      <p class="cs-hint">{{ mode === 'cancel' ? '취소한 비용은 합계에서 빠지고 되돌릴 수 없습니다(삭제되지 않고 이력이 남습니다).' : '같은 배분의 모든 작형 행이 한 번에 취소되어 합계에서 빠집니다. 되돌릴 수 없습니다.' }}</p>
      <div class="form-field">
        <label class="form-label form-label--required" for="cs-c-reason">취소 사유</label>
        <textarea id="cs-c-reason" v-model="reason" class="form-control" rows="2" aria-required="true" :aria-invalid="fieldReason ? 'true' : undefined" />
        <p v-if="fieldReason || fieldErrors.reason" class="form-error-msg">{{ fieldReason || fieldErrors.reason }}</p>
      </div>
      <ClosedAwareBanner v-if="error" :text="error" />
      <div class="cs-actions cs-actions--end">
        <button type="button" class="btn btn--outline btn--neutral btn--md" @click="mode = 'none'">돌아가기</button>
        <button type="submit" class="btn btn--filled btn--danger btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">취소 확정</button>
      </div>
    </form>

    <AllocationForm v-if="mode === 'regroup'" :key="groupVersion" mode="edit" :initial="regroupInitial" :busy="busy" :error="error" :field-errors="fieldErrors" @submit="saveRegroup" @back="mode = 'none'" />
  </section>
</template>
