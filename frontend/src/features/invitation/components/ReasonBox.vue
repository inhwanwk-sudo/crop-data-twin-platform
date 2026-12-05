<script setup lang="ts">
// @trace FR-AUTH-24 FR-AUTH-11
// Reason box of the Action table (ADR-0057/0061: a business "cancel" carries a reason, no physical delete).
// `required` true: an empty reason is not sent (초대 취소). false: the reason is optional (초대 거절, ADR-0071 #1).
import { computed, ref } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import { validateReason } from '../rules'

const props = defineProps<{
  id: string
  label: string
  confirmLabel: string
  required: boolean
  busy?: boolean
  /** Message of a failed request (standard error model), shown above the buttons. */
  error?: string
  /** Field error of the server for `reason`. */
  reasonError?: string
  note?: string
  intent?: 'danger' | 'neutral'
}>()
const emit = defineEmits<{ confirm: [reason: string]; back: [] }>()

const reason = ref('')
const touched = ref(false)
const clientError = computed(() => (touched.value ? (props.required ? validateReason(reason.value) : reason.value.trim().length > 500 ? '사유는 500자 이내로 입력해 주세요.' : '') : ''))
const shown = computed(() => clientError.value || props.reasonError || '')

function submit() {
  touched.value = true
  if (props.required ? validateReason(reason.value) !== '' : reason.value.trim().length > 500) return
  emit('confirm', reason.value.trim())
}
</script>

<template>
  <form class="inv-inline" novalidate @submit.prevent="submit">
    <p v-if="note" class="inv-hint">{{ note }}</p>
    <div class="form-field">
      <label class="form-label" :class="{ 'form-label--required': required }" :for="id">{{ label }}</label>
      <textarea
        :id="id"
        v-model="reason"
        class="form-control"
        :class="{ 'is-error': !!shown }"
        rows="3"
        :aria-required="required ? 'true' : undefined"
        :aria-invalid="shown ? 'true' : undefined"
        :aria-describedby="shown ? `${id}-error` : undefined"
      />
      <p v-if="shown" :id="`${id}-error`" class="form-error-msg">{{ shown }}</p>
    </div>
    <BaseBanner v-if="error" tone="danger">{{ error }}</BaseBanner>
    <div class="inv-actions inv-actions--end">
      <button type="button" class="btn btn--outline btn--neutral btn--lg" @click="emit('back')">돌아가기</button>
      <button
        type="submit"
        class="btn btn--filled btn--lg"
        :class="intent === 'neutral' ? 'btn--neutral' : 'btn--danger'"
        :disabled="busy"
        :aria-busy="busy ? 'true' : undefined"
      >
        {{ confirmLabel }}
      </button>
    </div>
  </form>
</template>
