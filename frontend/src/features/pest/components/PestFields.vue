<script setup lang="ts">
// @trace FR-PEST-01
// The five input fields of a pest log, shared by the mobile input (SCR-PEST-M-01) and the PC correction form (SCR-PEST-01): pest (PEST_TYPE details grouped by
// 병/충; ETC_DISEASE and ETC_PEST keep their names), date (default today, not in the future), severity as three big radio buttons (LOW/MEDIUM/HIGH, >= 44px),
// damaged area (㎡, >= 0) and the action taken. Field errors sit under their field.
import { SEVERITIES, SEVERITY_LABEL, type FormValues } from '../rules'
import type { PestTypeGroup } from '../types'

defineProps<{ idPrefix: string; form: FormValues; errors: Record<string, string>; groups: PestTypeGroup[]; maxDate: string }>()
const emit = defineEmits<{ touch: [field: string] }>()
</script>

<template>
  <div class="pest-fields">
    <div class="form-field">
      <label class="form-label form-label--required" :for="`${idPrefix}-pest`">병해충</label>
      <select :id="`${idPrefix}-pest`" v-model="form.pest_detail_id" class="form-control" :class="{ 'is-error': !!errors.pest_detail_id }" :aria-invalid="errors.pest_detail_id ? 'true' : undefined" :aria-describedby="errors.pest_detail_id ? `${idPrefix}-pest-error` : undefined" @change="emit('touch', 'pest_detail_id')">
        <option value="">병해충 선택</option>
        <optgroup v-for="g in groups" :key="g.group_id" :label="g.group_name">
          <option v-for="o in g.options" :key="o.detail_id" :value="o.detail_id">{{ o.detail_name }}</option>
        </optgroup>
      </select>
      <p v-if="errors.pest_detail_id" :id="`${idPrefix}-pest-error`" class="form-error-msg">{{ errors.pest_detail_id }}</p>
    </div>
    <div class="form-field">
      <label class="form-label form-label--required" :for="`${idPrefix}-date`">발생일</label>
      <input :id="`${idPrefix}-date`" v-model="form.occurred_date" type="date" class="form-control" :max="maxDate" :class="{ 'is-error': !!errors.occurred_date }" :aria-invalid="errors.occurred_date ? 'true' : undefined" :aria-describedby="errors.occurred_date ? `${idPrefix}-date-error` : undefined" @blur="emit('touch', 'occurred_date')" />
      <p v-if="errors.occurred_date" :id="`${idPrefix}-date-error`" class="form-error-msg">{{ errors.occurred_date }}</p>
    </div>
    <fieldset class="form-field pest-severity" :aria-describedby="errors.severity_level ? `${idPrefix}-sev-error` : undefined">
      <legend class="form-label form-label--required">발생정도</legend>
      <div class="pest-severity__row">
        <label v-for="s in SEVERITIES" :key="s" class="pest-severity__opt" :class="{ 'is-on': form.severity_level === s }">
          <input v-model="form.severity_level" type="radio" :name="`${idPrefix}-sev`" :value="s" @change="emit('touch', 'severity_level')" />
          <span>{{ SEVERITY_LABEL[s] }}</span>
        </label>
      </div>
      <p v-if="errors.severity_level" :id="`${idPrefix}-sev-error`" class="form-error-msg">{{ errors.severity_level }}</p>
    </fieldset>
    <div class="form-field">
      <label class="form-label" :for="`${idPrefix}-area`">피해면적(㎡)</label>
      <input :id="`${idPrefix}-area`" v-model="form.damaged_area_m2" type="text" inputmode="decimal" class="form-control" :class="{ 'is-error': !!errors.damaged_area_m2 }" :aria-invalid="errors.damaged_area_m2 ? 'true' : undefined" :aria-describedby="errors.damaged_area_m2 ? `${idPrefix}-area-error` : undefined" @input="emit('touch', 'damaged_area_m2')" />
      <p v-if="errors.damaged_area_m2" :id="`${idPrefix}-area-error`" class="form-error-msg">{{ errors.damaged_area_m2 }}</p>
    </div>
    <div class="form-field">
      <label class="form-label" :for="`${idPrefix}-action`">조치내용</label>
      <textarea :id="`${idPrefix}-action`" v-model="form.action_taken" class="form-control" rows="2" maxlength="2000" />
    </div>
  </div>
</template>
