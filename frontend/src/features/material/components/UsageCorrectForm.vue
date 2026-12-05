<script setup lang="ts">
// @trace FR-MATERIAL-07
// 투입 수정 (정정) / 투입 취소 (SCR-MATERIAL-01 투입 상세): PATCH /material-usages/{id} with a mandatory reason. Quantity 0 is the
// cancel correction (ADR-0054 pattern B/ADR-0057: never a delete); the cancel action is that correction with its own wording.
import { reactive, ref } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { correctUsage } from '../api'
import { describeError } from '../errors'
import { ZERO_CORRECTION_NOTE, correctBody, correctFormOf, correctIsEmpty, validateCorrect, type CorrectForm, type FormErrors } from '../rules'
import type { UsageRow } from '../types'

const props = defineProps<{ row: UsageRow; mode: 'correct' | 'cancel'; withPrice: boolean }>()
const emit = defineEmits<{ saved: [row: UsageRow, message: string]; close: []; closed: [] }>()
const form = reactive<CorrectForm>({ ...correctFormOf(props.row), ...(props.mode === 'cancel' ? { quantity: '0' } : {}) })
const errors = ref<FormErrors<CorrectForm>>({})
const banner = ref('')
const busy = ref(false)
const isCancel = props.mode === 'cancel'
const reasonLabel = isCancel ? '취소 사유' : '정정 사유'

async function submit() {
  banner.value = ''
  const e = isCancel ? ({ ...(form.reason.trim() === '' ? { reason: '취소 사유를 입력해 주세요.' } : {}) } as FormErrors<CorrectForm>) : validateCorrect(form, props.withPrice)
  errors.value = e
  if (Object.keys(e).length > 0 || busy.value) return
  const body = correctBody(props.row, form, props.withPrice)
  if (correctIsEmpty(body)) {
    banner.value = '바꾼 값이 없습니다. 수량·단위·단가 중 하나를 고쳐 주세요.'
    return
  }
  busy.value = true
  try {
    const saved = await correctUsage(props.row.input_usage_id, body)
    emit('saved', saved, isCancel ? '투입을 취소했습니다.' : '투입을 정정했습니다.')
  } catch (err) {
    const v = describeError(err, ['quantity', 'unit', 'unit_price_type', 'unit_price_amount', 'reason'])
    errors.value = v.fields as FormErrors<CorrectForm>
    banner.value = v.banner
    if (/마감/.test(v.banner)) emit('closed')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <form class="mt-form" :aria-label="isCancel ? '투입 취소' : '투입 수정'" novalidate @submit.prevent="submit">
    <p v-if="isCancel" class="mt-hint">투입 취소는 삭제가 아닙니다. 수량이 0으로 정정되어 취소 표시가 되고, 사유와 함께 기록되며 자재비와 재고 차감이 함께 되돌려집니다.</p>
    <template v-else>
      <p class="mt-hint">{{ ZERO_CORRECTION_NOTE }}</p>
      <div class="mt-row2">
        <div class="form-field">
          <label class="form-label form-label--required" for="mt-c-qty">수량</label>
          <input id="mt-c-qty" v-model="form.quantity" class="form-control" inputmode="decimal" :class="{ 'is-error': !!errors.quantity }" aria-required="true" :aria-invalid="errors.quantity ? 'true' : undefined" :aria-describedby="errors.quantity ? 'mt-c-qty-e' : undefined" />
          <p v-if="errors.quantity" id="mt-c-qty-e" class="form-error-msg">{{ errors.quantity }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="mt-c-unit">단위</label>
          <input id="mt-c-unit" v-model="form.unit" class="form-control" :class="{ 'is-error': !!errors.unit }" aria-required="true" :aria-invalid="errors.unit ? 'true' : undefined" :aria-describedby="errors.unit ? 'mt-c-unit-e' : undefined" />
          <p v-if="errors.unit" id="mt-c-unit-e" class="form-error-msg">{{ errors.unit }}</p>
        </div>
      </div>
      <div v-if="withPrice" class="mt-row2">
        <div class="form-field">
          <label class="form-label" for="mt-c-ptype">단가 구분</label>
          <select id="mt-c-ptype" v-model="form.unit_price_type" class="form-control">
            <option value="ACTUAL">실거래 단가</option>
            <option value="STANDARD">표준 단가</option>
          </select>
        </div>
        <div class="form-field">
          <label class="form-label" for="mt-c-price">단가(원)</label>
          <input id="mt-c-price" v-model="form.unit_price_amount" class="form-control" inputmode="decimal" :class="{ 'is-error': !!errors.unit_price_amount }" :aria-invalid="errors.unit_price_amount ? 'true' : undefined" :aria-describedby="errors.unit_price_amount ? 'mt-c-price-e' : undefined" />
          <p v-if="errors.unit_price_amount" id="mt-c-price-e" class="form-error-msg">{{ errors.unit_price_amount }}</p>
        </div>
      </div>
    </template>
    <div class="form-field">
      <label class="form-label form-label--required" for="mt-c-reason">{{ reasonLabel }}</label>
      <textarea id="mt-c-reason" v-model="form.reason" class="form-control" rows="2" :class="{ 'is-error': !!errors.reason }" aria-required="true" :aria-invalid="errors.reason ? 'true' : undefined" :aria-describedby="errors.reason ? 'mt-c-reason-e' : undefined" />
      <p v-if="errors.reason" id="mt-c-reason-e" class="form-error-msg">{{ errors.reason }}</p>
    </div>
    <ClosedAwareBanner v-if="banner" :text="banner" />
    <div class="mt-actions mt-actions--end">
      <button type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('close')">돌아가기</button>
      <button type="submit" class="btn btn--filled btn--md" :class="isCancel ? 'btn--danger' : 'btn--neutral'" :disabled="busy" :aria-busy="busy ? 'true' : undefined">{{ isCancel ? '투입 취소 확정' : '정정 저장' }}</button>
    </div>
  </form>
</template>
