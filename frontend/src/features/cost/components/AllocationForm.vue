<script setup lang="ts">
// @trace FR-COST-03 FR-COST-09
// 공동배분 form, used for the registration (SCR-COST-02, POST /cost-logs/allocations) and for the re-allocation of a whole group (SCR-COST-01 detail panel,
// PUT /cost-logs/allocations/{id}). One share per chosen crop cycle; saving is off until at least two cycles are chosen and the shares add up to the amount
// (spec: 배분 합계 ≠ 금액 → 필드 아래 오류, 저장 비활성). The sum shown here is only what the user typed; the saved figures are the server's.
import { computed, reactive, ref } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { ALLOCATION_BASES, allocationDiffCents, sumCents, validateAllocation, validateReason, fromCents, won, type AllocForm, type ItemOption } from '../rules'

const props = defineProps<{
  mode: 'create' | 'edit'
  initial: AllocForm
  items?: ItemOption[]
  busy?: boolean
  /** ADR-0179: a preparation account cannot save (reason shown by the page). */
  locked?: boolean
  error?: string
  fieldErrors?: Record<string, string>
}>()
const emit = defineEmits<{ submit: [form: AllocForm, reason: string]; back: [] }>()

const form = reactive<AllocForm>({ ...props.initial, targets: props.initial.targets.map((t) => ({ ...t })) })
const reason = ref('')
const touched = ref(false)
const edit = computed(() => props.mode === 'edit')
const errors = computed(() => validateAllocation(form, { needItem: !edit.value, needDate: !edit.value }))
const reasonError = computed(() => (touched.value && edit.value ? validateReason(reason.value) : ''))
const shown = (k: string): string => (touched.value ? errors.value[k] : '') || props.fieldErrors?.[k] || ''
const id = (k: string) => `cs-a-${props.mode}-${k}`
const anySelected = computed(() => form.targets.some((t) => t.selected))
const sumText = computed(() => `배분 합계 ${won(fromCents(sumCents(form)))} / 금액 ${won(fromCents(Math.max(0, sumCents(form) + allocationDiffCents(form))))}`)
/** The one reason the save button is off, shown in words. */
const blocker = computed(() => errors.value.targets || errors.value.amount || errors.value.allocation_basis || errors.value.cost_detail_code_id || errors.value.incurred_date || '')
const off = computed(() => Object.keys(errors.value).length > 0)

function submit() {
  touched.value = true
  if (off.value) return
  if (edit.value && validateReason(reason.value)) return
  emit('submit', { ...form, targets: form.targets.map((t) => ({ ...t })) }, reason.value)
}
const aria = (k: string) => ({ 'aria-invalid': shown(k) ? 'true' : undefined, 'aria-describedby': shown(k) ? id(`${k}-error`) : undefined })
</script>

<template>
  <form :class="edit ? 'cs-inline' : 'cs-form'" :aria-label="edit ? '배분 재배분' : '공동배분 등록'" novalidate @submit.prevent="submit">
    <p class="cs-hint">{{ edit ? '같은 배분의 모든 비용 행이 한 번에 다시 계산됩니다. 대상에서 빠진 작형의 행은 0원으로 정정됩니다(삭제 없음).' : '필지·농장·장비 공동비용을 대상 작형에 나눠 등록합니다. 작형별 배분 금액의 합이 금액과 같아야 저장할 수 있습니다.' }}</p>
    <div class="cs-grid">
      <div v-if="!edit" class="form-field">
        <label class="form-label form-label--required" :for="id('item')">비용 항목</label>
        <select :id="id('item')" v-model="form.cost_detail_code_id" class="form-control" v-bind="aria('cost_detail_code_id')">
          <option value="">비용 항목 선택</option>
          <option v-for="o in items" :key="o.id" :value="o.id">{{ o.name }}</option>
        </select>
        <p v-if="shown('cost_detail_code_id')" :id="id('cost_detail_code_id-error')" class="form-error-msg">{{ shown('cost_detail_code_id') }}</p>
      </div>
      <div class="form-field">
        <label class="form-label form-label--required" :for="id('amount')">금액(원)</label>
        <input :id="id('amount')" v-model="form.amount" class="form-control" :class="{ 'is-error': !!shown('amount') }" type="text" inputmode="decimal" v-bind="aria('amount')" />
        <p v-if="shown('amount')" :id="id('amount-error')" class="form-error-msg">{{ shown('amount') }}</p>
      </div>
      <div class="form-field">
        <label class="form-label form-label--required" :for="id('basis')">배분 기준</label>
        <select :id="id('basis')" v-model="form.allocation_basis" class="form-control" v-bind="aria('allocation_basis')">
          <option value="">배분 기준 선택</option>
          <option v-for="b in ALLOCATION_BASES" :key="b.code" :value="b.code">{{ b.label }}</option>
        </select>
        <p v-if="shown('allocation_basis')" :id="id('allocation_basis-error')" class="form-error-msg">{{ shown('allocation_basis') }}</p>
      </div>
      <div v-if="!edit" class="form-field">
        <label class="form-label form-label--required" :for="id('date')">발생일</label>
        <input :id="id('date')" v-model="form.incurred_date" class="form-control" type="date" v-bind="aria('incurred_date')" />
        <p v-if="shown('incurred_date')" :id="id('incurred_date-error')" class="form-error-msg">{{ shown('incurred_date') }}</p>
      </div>
    </div>

    <fieldset>
      <legend>대상 작형</legend>
      <p class="cs-hint">대상 작형을 2개 이상 선택해 주세요. 선택한 작형마다 배분 금액을 입력합니다.</p>
      <div v-for="t in form.targets" :key="t.crop_cycle_id" class="cs-target">
        <label class="cs-check"><input v-model="t.selected" type="checkbox" /> {{ t.crop_cycle_id }}</label>
        <div v-if="t.selected" class="form-field">
          <input v-model="t.amount" class="form-control" type="text" inputmode="decimal" :aria-label="`배분 금액 ${t.crop_cycle_id}`" />
        </div>
      </div>
      <p v-if="anySelected" class="cs-sum" role="status">{{ sumText }}</p>
      <p v-if="errors.sum" class="form-error-msg">{{ errors.sum }}<template v-if="allocationDiffCents(form) !== 0"> (차이 {{ won(fromCents(Math.abs(allocationDiffCents(form)))) }})</template></p>
      <p v-if="shown('targets') && !errors.sum" class="form-error-msg">{{ shown('targets') }}</p>
      <p v-if="fieldErrors?.allocated_amounts" class="form-error-msg">{{ fieldErrors.allocated_amounts }}</p>
    </fieldset>

    <div v-if="edit" class="form-field">
      <label class="form-label form-label--required" :for="id('reason')">재배분 사유</label>
      <textarea :id="id('reason')" v-model="reason" class="form-control" rows="2" aria-required="true" :aria-invalid="reasonError ? 'true' : undefined" />
      <p v-if="reasonError" class="form-error-msg">{{ reasonError }}</p>
    </div>
    <p v-if="off && blocker" class="cs-hint">저장하려면: {{ blocker }}</p>
    <ClosedAwareBanner v-if="error" :text="error" />
    <div class="cs-actions cs-actions--end">
      <button v-if="edit" type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('back')">돌아가기</button>
      <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="busy || off || locked" :aria-busy="busy ? 'true' : undefined">{{ edit ? '재배분 저장' : '배분 저장' }}</button>
    </div>
  </form>
</template>
