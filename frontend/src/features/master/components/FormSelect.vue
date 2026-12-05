<script setup lang="ts">
// Labelled <select> in the same field pattern as BaseInput (label for/id, error and helper linked by aria-describedby).
// @trace FR-MASTER-01 FR-MASTER-02
import { computed } from 'vue'

export interface Option {
  value: string
  label: string
}

const props = withDefaults(
  defineProps<{
    id: string
    label: string
    modelValue: string
    options: Option[]
    required?: boolean
    disabled?: boolean
    errorMessage?: string
    helperText?: string
    /** Text of the empty first option; omit for none. */
    placeholder?: string
  }>(),
  { required: false, disabled: false, errorMessage: undefined, helperText: undefined, placeholder: undefined },
)
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()

const errorId = computed(() => `${props.id}-error`)
const helperId = computed(() => `${props.id}-helper`)
const describedBy = computed(() => {
  const ids: string[] = []
  if (props.errorMessage) ids.push(errorId.value)
  if (props.helperText) ids.push(helperId.value)
  return ids.length ? ids.join(' ') : undefined
})
</script>

<template>
  <div class="form-field">
    <label class="form-label" :class="{ 'form-label--required': required }" :for="id">{{ label }}</label>
    <div class="form-control-wrap">
      <select
        :id="id"
        class="form-control"
        :class="{ 'is-error': !!errorMessage }"
        :value="modelValue"
        :disabled="disabled"
        :aria-required="required ? 'true' : undefined"
        :aria-invalid="errorMessage ? 'true' : undefined"
        :aria-describedby="describedBy"
        @change="emit('update:modelValue', ($event.target as HTMLSelectElement).value)"
      >
        <option v-if="placeholder !== undefined" value="">{{ placeholder }}</option>
        <option v-for="o in options" :key="o.value" :value="o.value">{{ o.label }}</option>
      </select>
    </div>
    <p v-if="errorMessage" :id="errorId" class="form-error-msg">{{ errorMessage }}</p>
    <p v-if="helperText" :id="helperId" class="form-helper">{{ helperText }}</p>
  </div>
</template>
