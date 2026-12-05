<script setup lang="ts">
// @trace FR-EQUIP-07 FR-EQUIP-01
// 장비 사용 정정 (ADR-0054 pattern B: before close, reason required, cost recalculated by the server). Opens inline (no modal
// component in the project, ADR-0134). `showMoney` false (FIELD_WORKER, ADR-0176): no rate/basis field, none is ever sent.
// Both quantities 0 = cancel correction (RESULT-WO-208 B-4): said in words, and final.
import { computed, reactive, ref } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { BASIS_LABEL, OWNERSHIP_LABEL, buildPatchBody, formFromUsage, isZeroCorrection, validateCorrection } from '../rules'
import type { UsageRecord } from '../types'

const props = defineProps<{ usage: UsageRecord; showMoney: boolean; busy?: boolean; error?: string; fieldErrors?: Record<string, string> }>()
const emit = defineEmits<{ submit: [body: Record<string, unknown>, cancelled: boolean]; back: [] }>()

const form = reactive(formFromUsage(props.usage, props.showMoney))
const touched = ref(false)
const local = computed(() => (touched.value ? validateCorrection(form, props.showMoney, props.usage) : {}))
const err = (k: string): string => local.value[k] || props.fieldErrors?.[k] || ''
const zero = computed(() => isZeroCorrection(form))
const id = (k: string) => `eq-f-${k}`

function submit() {
  touched.value = true
  if (Object.keys(validateCorrection(form, props.showMoney, props.usage)).length > 0) return
  emit('submit', buildPatchBody(form, props.usage, props.showMoney), zero.value)
}
</script>

<template>
  <form class="eq-inline" aria-label="장비 사용 정정" novalidate @submit.prevent="submit">
    <p class="eq-hint">{{ usage.equipment_name }} · 사용 정정. 마감 전 기록만 정정할 수 있고, 장비비는 저장 시 다시 계산됩니다. 정정 사유는 이력에 남습니다.</p>
    <div class="eq-grid">
      <div class="form-field">
        <label class="form-label" :for="id('own')">보유/임차</label>
        <select :id="id('own')" v-model="form.ownership_type" class="form-control">
          <option v-for="(l, v) in OWNERSHIP_LABEL" :key="v" :value="v">{{ l }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" :for="id('hours')">사용시간(시간)</label>
        <input :id="id('hours')" v-model="form.usage_hours" class="form-control" :class="{ 'is-error': !!err('usage_hours') }" type="text" inputmode="decimal" :aria-invalid="err('usage_hours') ? 'true' : undefined" :aria-describedby="err('usage_hours') ? id('hours-error') : undefined" />
        <p v-if="err('usage_hours')" :id="id('hours-error')" class="form-error-msg">{{ err('usage_hours') }}</p>
      </div>
      <div class="form-field">
        <label class="form-label" :for="id('area')">작업면적(㎡)</label>
        <input :id="id('area')" v-model="form.usage_area_m2" class="form-control" :class="{ 'is-error': !!err('usage_area_m2') }" type="text" inputmode="decimal" :aria-invalid="err('usage_area_m2') ? 'true' : undefined" :aria-describedby="err('usage_area_m2') ? id('area-error') : undefined" />
        <p v-if="err('usage_area_m2')" :id="id('area-error')" class="form-error-msg">{{ err('usage_area_m2') }}</p>
      </div>
      <template v-if="showMoney">
        <div class="form-field">
          <label class="form-label" :for="id('basis')">단가 기준</label>
          <select :id="id('basis')" v-model="form.rate_basis" class="form-control" :aria-invalid="err('rate_basis') ? 'true' : undefined" :aria-describedby="err('rate_basis') ? id('basis-error') : undefined">
            <option value="">선택 안 함</option>
            <option v-for="(l, v) in BASIS_LABEL" :key="v" :value="v">{{ l }}</option>
          </select>
          <p v-if="err('rate_basis')" :id="id('basis-error')" class="form-error-msg">{{ err('rate_basis') }}</p>
        </div>
        <div class="form-field">
          <label class="form-label" :for="id('rate')">단가(원)</label>
          <input :id="id('rate')" v-model="form.unit_rate_amount" class="form-control" :class="{ 'is-error': !!err('unit_rate_amount') }" type="text" inputmode="decimal" :aria-invalid="err('unit_rate_amount') ? 'true' : undefined" :aria-describedby="err('unit_rate_amount') ? id('rate-error') : undefined" />
          <p v-if="err('unit_rate_amount')" :id="id('rate-error')" class="form-error-msg">{{ err('unit_rate_amount') }}</p>
        </div>
      </template>
    </div>
    <p v-if="zero" class="eq-hint eq-hint--strong">사용시간과 면적을 모두 0으로 하면 이 사용이 취소로 처리되며 다시 정정할 수 없습니다. 연결된 장비비는 집계에서 빠집니다.</p>
    <div class="form-field">
      <label class="form-label form-label--required" :for="id('reason')">정정 사유</label>
      <textarea :id="id('reason')" v-model="form.reason" class="form-control" :class="{ 'is-error': !!err('reason') }" rows="3" aria-required="true" :aria-invalid="err('reason') ? 'true' : undefined" :aria-describedby="err('reason') ? id('reason-error') : undefined" />
      <p v-if="err('reason')" :id="id('reason-error')" class="form-error-msg">{{ err('reason') }}</p>
    </div>
    <p v-if="local._form" class="form-error-msg" role="alert">{{ local._form }}</p>
    <ClosedAwareBanner v-if="error" :text="error" />
    <div class="eq-actions eq-actions--end">
      <button type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('back')">돌아가기</button>
      <button type="submit" class="btn btn--filled btn--md" :class="zero ? 'btn--danger' : 'btn--neutral'" :disabled="busy" :aria-busy="busy ? 'true' : undefined">{{ zero ? '사용 취소(0 정정)' : '정정 저장' }}</button>
    </div>
  </form>
</template>
