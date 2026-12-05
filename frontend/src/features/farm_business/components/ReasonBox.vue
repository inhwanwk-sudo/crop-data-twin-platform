<script setup lang="ts">
// @trace FR-AUTH-01 FR-AUTH-06 FR-AUTH-08 FR-AUTH-15
// Reason box of the Action table (ADR-0057/0061: a business change carries a reason, no physical delete). An empty reason is shown
// as an error under the field and nothing is sent. `error` is the failed request's message (standard error model).
import { computed, ref } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import { validateReason } from '../rules'

const props = withDefaults(
  defineProps<{
    id: string
    label: string
    confirmLabel: string
    busy?: boolean
    error?: string
    reasonError?: string
    note?: string
    intent?: 'danger' | 'neutral'
    backLabel?: string
  }>(),
  { busy: false, error: undefined, reasonError: undefined, note: undefined, intent: 'danger', backLabel: '돌아가기' },
)
const emit = defineEmits<{ confirm: [reason: string]; back: [] }>()

const reason = ref('')
const touched = ref(false)
const shown = computed(() => (touched.value ? validateReason(reason.value, props.label) : '') || props.reasonError || '')

function submit() {
  touched.value = true
  if (validateReason(reason.value, props.label) !== '') return
  emit('confirm', reason.value.trim())
}
</script>

<template>
  <form class="fb-inline" novalidate @submit.prevent="submit">
    <p v-if="note" class="fb-hint">{{ note }}</p>
    <div class="form-field">
      <label class="form-label form-label--required" :for="id">{{ label }}</label>
      <textarea
        :id="id"
        v-model="reason"
        class="form-control"
        :class="{ 'is-error': !!shown }"
        rows="3"
        aria-required="true"
        :aria-invalid="shown ? 'true' : undefined"
        :aria-describedby="shown ? `${id}-error` : undefined"
      />
      <p v-if="shown" :id="`${id}-error`" class="form-error-msg">{{ shown }}</p>
    </div>
    <BaseBanner v-if="error" tone="danger">{{ error }}</BaseBanner>
    <div class="fb-actions fb-actions--end">
      <button type="button" class="btn btn--outline btn--neutral btn--lg" @click="emit('back')">{{ backLabel }}</button>
      <button type="submit" class="btn btn--filled btn--lg" :class="intent === 'neutral' ? 'btn--neutral' : 'btn--danger'" :disabled="busy" :aria-busy="busy ? 'true' : undefined">
        {{ confirmLabel }}
      </button>
    </div>
  </form>
</template>
