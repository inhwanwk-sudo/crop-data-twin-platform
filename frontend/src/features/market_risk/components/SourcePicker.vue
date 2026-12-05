<script setup lang="ts">
// @trace FR-DATASRC-02 FR-RISK-01 NFR-DATASRC-01
// Price-source pick list (screen design Extended v1.15: 가격 출처 = registry source, PROHIBITED not selectable). Every source is listed with its review status; a PROHIBITED one sits in its own
// disabled group so the user sees WHY it is missing (ADR-0002: conditions not met -> removed / replaced); RESTRICTED_USE and PENDING_REVIEW can be chosen and carry a note. The badge of the
// chosen source is always shown under the field (NFR-DATASRC-01). The server re-checks (400 on a banned source).
import { computed } from 'vue'
import { SOURCE_STATUS_LABEL, sourceChoice } from '../rules'
import type { Source } from '../types'
import SourceBadge from './SourceBadge.vue'

const props = defineProps<{ id: string; label: string; modelValue: string; sources: Source[]; required?: boolean; errorMessage?: string }>()
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()

const optionText = (s: Source) => `${s.source_name} · ${s.source_org} · ${SOURCE_STATUS_LABEL[s.review_status]}`
const usable = computed(() => props.sources.filter((s) => sourceChoice(s).selectable))
const banned = computed(() => props.sources.filter((s) => !sourceChoice(s).selectable))
const chosen = computed(() => props.sources.find((s) => s.source_id === props.modelValue) ?? null)
const note = computed(() => (chosen.value ? sourceChoice(chosen.value) : null))
const errorId = computed(() => `${props.id}-error`)
const helperId = computed(() => `${props.id}-helper`)
const describedBy = computed(() => [props.errorMessage ? errorId.value : '', helperId.value].filter(Boolean).join(' '))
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
        <option value="">출처를 선택하세요</option>
        <option v-for="s in usable" :key="s.source_id" :value="s.source_id">{{ optionText(s) }}</option>
        <optgroup v-if="banned.length > 0" label="사용 금지 출처(선택할 수 없음)">
          <option v-for="s in banned" :key="s.source_id" :value="s.source_id" disabled>{{ optionText(s) }}</option>
        </optgroup>
      </select>
    </div>
    <p v-if="errorMessage" :id="errorId" class="form-error-msg">{{ errorMessage }}</p>
    <p :id="helperId" class="form-helper">사용 금지 출처는 선택할 수 없습니다. 출처는 외부데이터 소스 관리에 등록된 것만 고를 수 있습니다.</p>
    <SourceBadge v-if="chosen" :source="chosen" />
    <p v-if="note && note.message" class="rk-src-note" :class="`rk-src-note--${note.tone}`">{{ note.message }}</p>
  </div>
</template>
