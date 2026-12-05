<script setup lang="ts">
// @trace FR-LABOR-05 FR-LABOR-07 FR-AUTH-04
// Correction of one labor usage (PATCH /labor-usages/{id}, reason mandatory, before the close; ADR-0054 pattern B). Reusable by SCR-WORK-01
// (its owner mounts it and calls api.correctUsage). The rate field exists only for roles that see money; FIELD_WORKER never sends one (ADR-0176).
// Hours alone are converted by the server with the farm's hours per day; 0 days is the cancel correction.
import { computed, reactive, ref } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { PAY_BASIS_LABEL, RATE_TYPES, allowedPayBases, buildCorrectionBody, exampleConversion, isCancelCorrection, laborTypeLabel, toCorrectionForm, validateCorrection } from '../rules'
import type { UsageRecord } from '../types'

const props = defineProps<{ usage: UsageRecord; canSeeAmounts: boolean; hoursPerDay: number; busy?: boolean; error?: string }>()
const emit = defineEmits<{ submit: [body: Record<string, unknown>]; back: [] }>()
const form = reactive(toCorrectionForm(props.usage))
const errors = ref<Record<string, string>>({})
const types = [...RATE_TYPES, 'CONTRACTED']
const bases = computed(() => allowedPayBases(form.labor_type))
const cancelling = computed(() => isCancelCorrection(form))

function submit() {
  errors.value = validateCorrection(form, props.usage, props.canSeeAmounts)
  if (Object.keys(errors.value).length > 0) return
  emit('submit', buildCorrectionBody(form, props.usage, props.canSeeAmounts))
}
</script>

<template>
  <form class="lb-inline" novalidate aria-label="인력 투입 정정" @submit.prevent="submit">
    <p class="lb-hint">시간만 입력하면 하루 환산 시간으로 일수로 바꿉니다(예: {{ exampleConversion(hoursPerDay) }}). 작업일수 0은 이 투입을 취소하는 정정입니다.</p>
    <div class="form-field">
      <label class="form-label" for="lbc-type">인력 유형</label>
      <select id="lbc-type" v-model="form.labor_type" class="form-control">
        <option v-for="t in types" :key="t" :value="t">{{ laborTypeLabel(t) }}</option>
      </select>
    </div>
    <div class="form-field">
      <label class="form-label" for="lbc-basis">단가 기준</label>
      <select id="lbc-basis" v-model="form.pay_basis" class="form-control" :aria-invalid="errors.pay_basis ? 'true' : undefined">
        <option v-for="b in bases" :key="b" :value="b">{{ PAY_BASIS_LABEL[b] }}</option>
      </select>
      <p v-if="errors.pay_basis" class="form-error-msg">{{ errors.pay_basis }}</p>
    </div>
    <label class="lb-radio"><input v-model="form.paid_yn" type="checkbox" /> 유급</label>
    <div class="form-field">
      <label class="form-label" for="lbc-hours">작업시간</label>
      <input id="lbc-hours" v-model="form.work_hours" class="form-control" type="text" inputmode="decimal" :aria-invalid="errors.work_hours ? 'true' : undefined" />
      <p v-if="errors.work_hours" class="form-error-msg">{{ errors.work_hours }}</p>
    </div>
    <div class="form-field">
      <label class="form-label" for="lbc-days">작업일수</label>
      <input id="lbc-days" v-model="form.work_days" class="form-control" type="text" inputmode="decimal" :aria-invalid="errors.work_days ? 'true' : undefined" />
      <p v-if="errors.work_days" class="form-error-msg">{{ errors.work_days }}</p>
    </div>
    <div v-if="canSeeAmounts" class="form-field">
      <label class="form-label" for="lbc-rate">{{ form.pay_basis === 'JOB' ? '도급 금액(원)' : '단가(원, 비우면 표준일당)' }}</label>
      <input id="lbc-rate" v-model="form.unit_rate_amount" class="form-control" type="text" inputmode="numeric" :aria-invalid="errors.unit_rate_amount ? 'true' : undefined" />
      <p v-if="errors.unit_rate_amount" class="form-error-msg">{{ errors.unit_rate_amount }}</p>
    </div>
    <div class="form-field">
      <label class="form-label form-label--required" for="lbc-reason">정정 사유</label>
      <textarea id="lbc-reason" v-model="form.reason" class="form-control" rows="3" aria-required="true" :aria-invalid="errors.reason ? 'true' : undefined" />
      <p v-if="errors.reason" class="form-error-msg">{{ errors.reason }}</p>
    </div>
    <p v-if="errors._form" class="form-error-msg">{{ errors._form }}</p>
    <ClosedAwareBanner v-if="error" :text="error" />
    <div class="lb-actions lb-actions--end">
      <BaseButton weight="outline" @click="emit('back')">돌아가기</BaseButton>
      <BaseButton type="submit" :intent="cancelling ? 'danger' : 'neutral'" :loading="busy">{{ cancelling ? '투입 취소 정정' : '정정 저장' }}</BaseButton>
    </div>
  </form>
</template>
