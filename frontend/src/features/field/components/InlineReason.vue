<script setup lang="ts">
// @trace FR-FIELD-02 FR-FIELD-03 FR-FIELD-04
// Conditional reason box of the Action table (ADR-0057/0078: a business "cancel" always carries a reason, no physical
// delete). Appears inside the panel after the action button was pressed; an empty reason is not sent.
import { computed, ref } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'

const props = defineProps<{
  id: string
  /** Label of the reason box, e.g. "사용 종료 사유". */
  label: string
  /** Text of the confirm button, e.g. "사용 종료 확정". */
  confirmLabel: string
  busy?: boolean
  /** Message of a failed request (standard error model), shown above the buttons. */
  error?: string
  /** Field error of the server for `reason`. */
  reasonError?: string
  note?: string
}>()
const emit = defineEmits<{ confirm: [reason: string]; back: [] }>()

const reason = ref('')
const touched = ref(false)
const clientError = computed(() => (touched.value && reason.value.trim() === '' ? '사유를 입력해 주세요.' : ''))
const shown = computed(() => clientError.value || props.reasonError || '')

function submit() {
  touched.value = true
  if (reason.value.trim() === '') return
  emit('confirm', reason.value.trim())
}
</script>

<template>
  <form class="fld-inline" novalidate @submit.prevent="submit">
    <p v-if="note" class="fld-hint">{{ note }}</p>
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
    <div class="fld-actions fld-actions--end">
      <button type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('back')">돌아가기</button>
      <button type="submit" class="btn btn--filled btn--danger btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">{{ confirmLabel }}</button>
    </div>
  </form>
</template>
