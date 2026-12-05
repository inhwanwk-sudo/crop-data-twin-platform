<script setup lang="ts">
// CMP-INP-001 TextInput. Label linked by for/id; error linked by aria-describedby (catalog 0.7).
// State is ONE prop (vue_component_spec section 1): default | error | disabled | readonly | locked.
import { computed } from 'vue'

type FieldState = 'default' | 'error' | 'disabled' | 'readonly' | 'locked'

const props = withDefaults(
  defineProps<{
    id: string
    label: string
    modelValue: string
    required?: boolean
    state?: FieldState
    errorMessage?: string
    lockedMessage?: string
    helperText?: string
    autocomplete?: string
    maxlength?: number
    inputmode?: 'text' | 'numeric'
    /** Native input type; password fields use PasswordInput instead. */
    type?: 'text'
  }>(),
  {
    required: false,
    state: 'default',
    errorMessage: undefined,
    lockedMessage: undefined,
    helperText: undefined,
    autocomplete: undefined,
    maxlength: undefined,
    inputmode: undefined,
    type: 'text',
  },
)
const emit = defineEmits<{ 'update:modelValue': [value: string]; blur: [event: FocusEvent] }>()

const errorId = computed(() => `${props.id}-error`)
const helperId = computed(() => `${props.id}-helper`)
const describedBy = computed(() => {
  const ids: string[] = []
  if (props.state === 'error') ids.push(errorId.value)
  if (props.helperText) ids.push(helperId.value)
  return ids.length ? ids.join(' ') : undefined
})

function onInput(e: Event) {
  emit('update:modelValue', (e.target as HTMLInputElement).value)
}
</script>

<template>
  <div class="form-field">
    <label class="form-label" :class="{ 'form-label--required': required }" :for="id">{{ label }}</label>
    <div class="form-control-wrap">
      <input
        :id="id"
        class="form-control"
        :class="{ 'is-error': state === 'error', 'is-locked': state === 'locked' }"
        :type="type"
        :value="modelValue"
        :autocomplete="autocomplete"
        :maxlength="maxlength"
        :inputmode="inputmode"
        :disabled="state === 'disabled'"
        :readonly="state === 'readonly' || state === 'locked'"
        :aria-disabled="state === 'locked' ? 'true' : undefined"
        :aria-required="required ? 'true' : undefined"
        :aria-invalid="state === 'error' ? 'true' : undefined"
        :aria-describedby="describedBy"
        @input="onInput"
        @blur="emit('blur', $event)"
      />
    </div>
    <p v-if="state === 'error'" :id="errorId" class="form-error-msg">{{ errorMessage }}</p>
    <p v-else-if="state === 'locked' && lockedMessage" class="form-lock-msg">{{ lockedMessage }}</p>
    <p v-if="helperText" :id="helperId" class="form-helper">{{ helperText }}</p>
  </div>
</template>
