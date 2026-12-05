<script setup lang="ts">
// @trace FR-AUTH-06 FR-AUTH-07 FR-AUTH-01
// Labelled <select> in the same field pattern as BaseInput (label for/id, error and helper linked by aria-describedby).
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
    errorMessage?: string
    helperText?: string
    placeholder?: string
  }>(),
  { required: false, errorMessage: undefined, helperText: undefined, placeholder: undefined },
)
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()

const describedBy = computed(() => {
  const ids: string[] = []
  if (props.errorMessage) ids.push(`${props.id}-error`)
  if (props.helperText) ids.push(`${props.id}-helper`)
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
        :aria-required="required ? 'true' : undefined"
        :aria-invalid="errorMessage ? 'true' : undefined"
        :aria-describedby="describedBy"
        @change="emit('update:modelValue', ($event.target as HTMLSelectElement).value)"
      >
        <option v-if="placeholder !== undefined" value="">{{ placeholder }}</option>
        <option v-for="o in options" :key="o.value" :value="o.value">{{ o.label }}</option>
      </select>
    </div>
    <p v-if="errorMessage" :id="`${id}-error`" class="form-error-msg">{{ errorMessage }}</p>
    <p v-if="helperText" :id="`${id}-helper`" class="form-helper">{{ helperText }}</p>
  </div>
</template>
