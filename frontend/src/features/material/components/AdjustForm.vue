<script setup lang="ts">
// @trace FR-MATERIAL-04
// 재고 조정 (SCR-MATERIAL-01 detail panel): POST /materials/stock txn_type ADJUSTMENT, signed quantity, reason mandatory.
import { reactive, ref } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { postStock } from '../api'
import { describeError } from '../errors'
import { adjustBody, emptyAdjust, validateAdjust, type AdjustForm, type FormErrors } from '../rules'
import type { StockItem, Warning } from '../types'

const props = defineProps<{ farm: string; today: string; item: StockItem }>()
const emit = defineEmits<{ saved: [message: string, warnings: Warning[]]; close: [] }>()
const form = reactive<AdjustForm>(emptyAdjust(props.today))
const errors = ref<FormErrors<AdjustForm>>({})
const banner = ref('')
const busy = ref(false)

async function submit() {
  banner.value = ''
  errors.value = validateAdjust(form, props.today)
  if (Object.keys(errors.value).length > 0 || busy.value) return
  busy.value = true
  try {
    const saved = await postStock(adjustBody(props.farm, props.item, form))
    emit('saved', '재고를 조정했습니다.', saved.warnings)
  } catch (e) {
    const v = describeError(e, ['txn_qty', 'txn_date', 'reason'])
    errors.value = v.fields as FormErrors<AdjustForm>
    banner.value = v.banner
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <form class="mt-form" aria-label="재고 조정" novalidate @submit.prevent="submit">
    <p class="mt-hint">'{{ item.material_name }}'({{ item.unit }})의 장부 수량을 고칩니다. 감소는 -5처럼 마이너스로 입력합니다. 기존 기록은 지우지 않고 조정 기록이 추가됩니다.</p>
    <div class="mt-row2">
      <div class="form-field">
        <label class="form-label form-label--required" for="mt-adj-qty">증감 수량</label>
        <input id="mt-adj-qty" v-model="form.txn_qty" class="form-control" inputmode="decimal" :class="{ 'is-error': !!errors.txn_qty }" aria-required="true" :aria-invalid="errors.txn_qty ? 'true' : undefined" :aria-describedby="errors.txn_qty ? 'mt-adj-qty-e' : undefined" />
        <p v-if="errors.txn_qty" id="mt-adj-qty-e" class="form-error-msg">{{ errors.txn_qty }}</p>
      </div>
      <div class="form-field">
        <label class="form-label form-label--required" for="mt-adj-date">거래일</label>
        <input id="mt-adj-date" v-model="form.txn_date" type="date" :max="today" class="form-control" :class="{ 'is-error': !!errors.txn_date }" aria-required="true" :aria-invalid="errors.txn_date ? 'true' : undefined" :aria-describedby="errors.txn_date ? 'mt-adj-date-e' : undefined" />
        <p v-if="errors.txn_date" id="mt-adj-date-e" class="form-error-msg">{{ errors.txn_date }}</p>
      </div>
    </div>
    <div class="form-field">
      <label class="form-label form-label--required" for="mt-adj-reason">조정 사유</label>
      <textarea id="mt-adj-reason" v-model="form.reason" class="form-control" rows="2" :class="{ 'is-error': !!errors.reason }" aria-required="true" :aria-invalid="errors.reason ? 'true' : undefined" :aria-describedby="errors.reason ? 'mt-adj-reason-e' : undefined" />
      <p v-if="errors.reason" id="mt-adj-reason-e" class="form-error-msg">{{ errors.reason }}</p>
    </div>
    <ClosedAwareBanner v-if="banner" :text="banner" />
    <div class="mt-actions mt-actions--end">
      <button type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('close')">닫기</button>
      <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">조정 저장</button>
    </div>
  </form>
</template>
