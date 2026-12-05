<script setup lang="ts">
// @trace FR-MATERIAL-08
// 기준 수량 설정 / 기준 등록 (SCR-MATERIAL-01): POST /materials/safety-stocks for a new baseline, PATCH
// /materials/safety-stocks/{id} (min_qty + reason, new row, old row closed) to change the open one. No cancel (API spec).
import { reactive, ref } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { patchSafetyStock, postSafetyStock } from '../api'
import { describeError } from '../errors'
import { MATERIAL_TYPES, emptySafety, safetyChangeBody, safetyCreateBody, validateSafety, type FormErrors, type SafetyForm } from '../rules'

const props = defineProps<{
  label: string
  farm: string
  today: string
  /** Set = change this open baseline (PATCH). */
  changeId?: string
  /** The item is fixed (opened from a stock row): its fields are not asked again. */
  preset?: Partial<SafetyForm>
  locked?: boolean
}>()
const emit = defineEmits<{ saved: [message: string]; close: [] }>()
const change = !!props.changeId
const form = reactive<SafetyForm>(emptySafety(props.today, props.preset))
const errors = ref<FormErrors<SafetyForm>>({})
const banner = ref('')
const busy = ref(false)

async function submit() {
  banner.value = ''
  errors.value = validateSafety(form, change)
  if (Object.keys(errors.value).length > 0 || busy.value) return
  busy.value = true
  try {
    if (props.changeId) await patchSafetyStock(props.changeId, safetyChangeBody(form))
    else await postSafetyStock(safetyCreateBody(props.farm, form))
    emit('saved', change ? '기준 수량을 변경했습니다.' : '기준 수량을 설정했습니다.')
  } catch (e) {
    const v = describeError(e, ['material_type', 'material_name', 'unit', 'min_qty', 'effective_start_date', 'reason'])
    errors.value = v.fields as FormErrors<SafetyForm>
    banner.value = v.banner
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <form class="mt-form" :aria-label="label" novalidate @submit.prevent="submit">
    <p v-if="change" class="mt-hint">기준을 바꾸면 이전 기준은 종료되고 새 기준이 오늘부터 적용됩니다(이전 기록은 남습니다). 변경 사유가 필요합니다.</p>
    <template v-if="!locked">
      <div class="mt-row2">
        <div class="form-field">
          <label class="form-label form-label--required" for="mt-sf-class">대분류</label>
          <select id="mt-sf-class" v-model="form.material_type" class="form-control" :class="{ 'is-error': !!errors.material_type }" aria-required="true" :aria-invalid="errors.material_type ? 'true' : undefined" :aria-describedby="errors.material_type ? 'mt-sf-class-e' : undefined">
            <option value="">선택</option>
            <option v-for="[v, l] in MATERIAL_TYPES" :key="v" :value="v">{{ l }}</option>
          </select>
          <p v-if="errors.material_type" id="mt-sf-class-e" class="form-error-msg">{{ errors.material_type }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="mt-sf-unit">단위</label>
          <input id="mt-sf-unit" v-model="form.unit" class="form-control" :class="{ 'is-error': !!errors.unit }" aria-required="true" :aria-invalid="errors.unit ? 'true' : undefined" :aria-describedby="errors.unit ? 'mt-sf-unit-e' : undefined" />
          <p v-if="errors.unit" id="mt-sf-unit-e" class="form-error-msg">{{ errors.unit }}</p>
        </div>
      </div>
      <div class="form-field">
        <label class="form-label form-label--required" for="mt-sf-name">자재명</label>
        <input id="mt-sf-name" v-model="form.material_name" class="form-control" :class="{ 'is-error': !!errors.material_name }" aria-required="true" :aria-invalid="errors.material_name ? 'true' : undefined" :aria-describedby="errors.material_name ? 'mt-sf-name-e' : undefined" />
        <p v-if="errors.material_name" id="mt-sf-name-e" class="form-error-msg">{{ errors.material_name }}</p>
      </div>
    </template>
    <p v-else class="mt-hint">{{ form.material_name }} ({{ form.unit }}) 기준</p>
    <div class="mt-row2">
      <div class="form-field">
        <label class="form-label form-label--required" for="mt-sf-min">기준 수량</label>
        <input id="mt-sf-min" v-model="form.min_qty" class="form-control" inputmode="decimal" :class="{ 'is-error': !!errors.min_qty }" aria-required="true" :aria-invalid="errors.min_qty ? 'true' : undefined" :aria-describedby="errors.min_qty ? 'mt-sf-min-e' : undefined" />
        <p v-if="errors.min_qty" id="mt-sf-min-e" class="form-error-msg">{{ errors.min_qty }}</p>
      </div>
      <div v-if="!change" class="form-field">
        <label class="form-label form-label--required" for="mt-sf-start">적용 시작일</label>
        <input id="mt-sf-start" v-model="form.effective_start_date" type="date" class="form-control" :class="{ 'is-error': !!errors.effective_start_date }" aria-required="true" :aria-invalid="errors.effective_start_date ? 'true' : undefined" :aria-describedby="errors.effective_start_date ? 'mt-sf-start-e' : undefined" />
        <p v-if="errors.effective_start_date" id="mt-sf-start-e" class="form-error-msg">{{ errors.effective_start_date }}</p>
      </div>
    </div>
    <div v-if="change" class="form-field">
      <label class="form-label form-label--required" for="mt-sf-reason">변경 사유</label>
      <textarea id="mt-sf-reason" v-model="form.reason" class="form-control" rows="2" :class="{ 'is-error': !!errors.reason }" aria-required="true" :aria-invalid="errors.reason ? 'true' : undefined" :aria-describedby="errors.reason ? 'mt-sf-reason-e' : undefined" />
      <p v-if="errors.reason" id="mt-sf-reason-e" class="form-error-msg">{{ errors.reason }}</p>
    </div>
    <ClosedAwareBanner v-if="banner" :text="banner" />
    <div class="mt-actions mt-actions--end">
      <button type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('close')">닫기</button>
      <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">기준 저장</button>
    </div>
  </form>
</template>
