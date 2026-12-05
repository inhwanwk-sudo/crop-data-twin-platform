<script setup lang="ts">
// CMP-INP-010 Password: show/hide toggle (aria-label + aria-pressed). No confirm field (ADR-0092 decision 9).
import { computed, ref } from 'vue'

type FieldState = 'default' | 'error' | 'disabled' | 'readonly' | 'locked'

const props = withDefaults(
  defineProps<{
    id: string
    label: string
    modelValue: string
    required?: boolean
    state?: FieldState
    errorMessage?: string
    autocomplete?: string
  }>(),
  { required: false, state: 'default', errorMessage: undefined, autocomplete: 'current-password' },
)
const emit = defineEmits<{ 'update:modelValue': [value: string]; blur: [event: FocusEvent] }>()

const visible = ref(false)
const errorId = computed(() => `${props.id}-error`)
const inactive = computed(() => props.state === 'locked' || props.state === 'disabled' || props.state === 'readonly')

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
        class="form-control form-control--with-action"
        :class="{ 'is-error': state === 'error', 'is-locked': state === 'locked' }"
        :type="visible ? 'text' : 'password'"
        :value="modelValue"
        :autocomplete="autocomplete"
        :disabled="state === 'disabled'"
        :readonly="state === 'readonly' || state === 'locked'"
        :aria-disabled="state === 'locked' ? 'true' : undefined"
        :aria-required="required ? 'true' : undefined"
        :aria-invalid="state === 'error' ? 'true' : undefined"
        :aria-describedby="state === 'error' ? errorId : undefined"
        @input="onInput"
        @blur="emit('blur', $event)"
      />
      <button
        type="button"
        class="form-control-action"
        :aria-label="visible ? '비밀번호 숨기기' : '비밀번호 표시'"
        :aria-pressed="visible ? 'true' : 'false'"
        :disabled="inactive"
        @click="visible = !visible"
      >
        {{ visible ? '숨김' : '표시' }}
      </button>
    </div>
    <p v-if="state === 'error'" :id="errorId" class="form-error-msg">{{ errorMessage }}</p>
  </div>
</template>
