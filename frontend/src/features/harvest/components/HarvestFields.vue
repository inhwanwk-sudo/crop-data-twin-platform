<script setup lang="ts">
// @trace FR-HARV-01 FR-HARV-03 FR-HARV-04
// The harvest inputs shared by SCR-HARV-M-01 (mobile) and the SCR-HARV-01 correction form: part 'main' = date, raw quantity, moisture;
// part 'stages' = dried / processed / marketable / non-marketable. Errors sit under their field (aria-describedby); there are no money fields.
import { LABEL, type FormValues } from '../rules'

const props = defineProps<{ form: FormValues; errors: Record<string, string>; part: 'main' | 'stages'; idPrefix: string; maxDate?: string }>()
const emit = defineEmits<{ touch: [field: string] }>()
const main = ['harvest_date', 'raw_harvest_qty', 'moisture_percent'] as const
const stages = ['dried_qty', 'processed_qty', 'marketable_qty', 'non_marketable_qty'] as const
const list = props.part === 'main' ? main : stages
const id = (f: string) => `${props.idPrefix}-${f}`
</script>

<template>
  <div class="hv-fields">
    <div v-for="f in list" :key="f" class="form-field">
      <label class="form-label" :class="{ 'form-label--required': f === 'harvest_date' || f === 'raw_harvest_qty' || f === 'moisture_percent' }" :for="id(f)">{{ LABEL[f] }}</label>
      <input
        v-if="f === 'harvest_date'"
        :id="id(f)"
        v-model="form[f]"
        class="form-control hv-input"
        :class="{ 'is-error': !!errors[f] }"
        type="date"
        :max="maxDate"
        :aria-invalid="errors[f] ? 'true' : undefined"
        :aria-describedby="errors[f] ? id(f) + '-error' : undefined"
        @input="emit('touch', f)"
      />
      <input
        v-else
        :id="id(f)"
        v-model="form[f]"
        class="form-control hv-input"
        :class="{ 'is-error': !!errors[f] }"
        type="text"
        inputmode="decimal"
        autocomplete="off"
        :aria-invalid="errors[f] ? 'true' : undefined"
        :aria-describedby="errors[f] ? id(f) + '-error' : undefined"
        @input="emit('touch', f)"
      />
      <p v-if="errors[f]" :id="id(f) + '-error'" class="form-error-msg">{{ errors[f] }}</p>
    </div>
  </div>
</template>
