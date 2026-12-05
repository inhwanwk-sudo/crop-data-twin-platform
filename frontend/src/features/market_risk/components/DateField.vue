<script setup lang="ts">
// @trace FR-RISK-01 FR-DATASRC-01
// CMP-DAT-001 date field (native date input), same label / error pattern as BaseInput. `max` = PastOnly (today).
import { computed } from 'vue'

const props = defineProps<{ id: string; label: string; modelValue: string; required?: boolean; max?: string; errorMessage?: string; helperText?: string }>()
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
      <input
        :id="id"
        class="form-control"
        :class="{ 'is-error': !!errorMessage }"
        type="date"
        :value="modelValue"
        :max="max"
        :aria-required="required ? 'true' : undefined"
        :aria-invalid="errorMessage ? 'true' : undefined"
        :aria-describedby="describedBy"
        @input="emit('update:modelValue', ($event.target as HTMLInputElement).value)"
      />
    </div>
    <p v-if="errorMessage" :id="errorId" class="form-error-msg">{{ errorMessage }}</p>
    <p v-if="helperText" :id="helperId" class="form-helper">{{ helperText }}</p>
  </div>
</template>
