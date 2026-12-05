<script setup lang="ts">
// @trace FR-AUTH-07 FR-AUTH-23
// Registration form (SCR-ACCOUNT-01 field table): 영농경영체명 + 경영체 유형 (five types). Nothing else is sent: the creator becomes the
// representative and receives FARM_OWNER by rule (ADR-0044/0094), not by the request. '등록' stays disabled until both are filled.
import { computed, reactive, ref } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import { BUSINESS_TYPES, buildCreateBody, validateBusinessName } from '../rules'

const props = defineProps<{
  idPrefix: string
  busy?: boolean
  banner?: string
  /** Server field errors by API field name. */
  fieldErrors?: Record<string, string>
  /** Offer a way back (inside the panel); the stand-alone page has none. */
  cancellable?: boolean
}>()
const emit = defineEmits<{ submit: [body: { business_name: string; business_type: string }]; cancel: [] }>()

const form = reactive({ name: '', type: '' })
const touched = ref(false)
const complete = computed(() => form.name.trim() !== '' && form.type !== '')
const nameError = computed(() => (touched.value ? validateBusinessName(form.name) : '') || props.fieldErrors?.business_name || '')
const typeError = computed(() => props.fieldErrors?.business_type || '')

function submit() {
  touched.value = true
  if (!complete.value || validateBusinessName(form.name) !== '') return
  emit('submit', buildCreateBody({ business_name: form.name, business_type: form.type }))
}
</script>

<template>
  <form class="fb-form" novalidate @submit.prevent="submit">
    <BaseInput :id="`${idPrefix}-name`" v-model="form.name" label="영농경영체명" required :state="nameError ? 'error' : 'default'" :error-message="nameError" autocomplete="off" :maxlength="200" />
    <fieldset class="fb-radios" role="radiogroup" aria-label="경영체 유형" :aria-describedby="typeError ? `${idPrefix}-type-error` : undefined">
      <legend>경영체 유형 <span class="fb-hint">(필수)</span></legend>
      <label v-for="t in BUSINESS_TYPES" :key="t.value" class="fb-radio">
        <input v-model="form.type" type="radio" :name="`${idPrefix}-type`" :value="t.value" />
        <span>{{ t.label }}</span>
      </label>
      <p v-if="typeError" :id="`${idPrefix}-type-error`" class="form-error-msg">{{ typeError }}</p>
    </fieldset>
    <p class="fb-hint">등록하면 등록한 분이 대표자가 되고 FARM_OWNER(농장주) 역할이 자동으로 부여됩니다. 귀농·창농 준비자는 정식 전환 전까지 판매·정산·회계확정을 할 수 없습니다.</p>
    <BaseBanner v-if="banner" tone="danger">{{ banner }}</BaseBanner>
    <p v-if="!complete" :id="`${idPrefix}-hint`" class="fb-hint">영농경영체명과 경영체 유형을 모두 입력하면 등록할 수 있습니다.</p>
    <div class="fb-actions fb-actions--end">
      <BaseButton v-if="cancellable" weight="outline" @click="emit('cancel')">돌아가기</BaseButton>
      <BaseButton type="submit" :disabled="!complete" :loading="busy" :aria-describedby="!complete ? `${idPrefix}-hint` : undefined">등록</BaseButton>
    </div>
  </form>
</template>
