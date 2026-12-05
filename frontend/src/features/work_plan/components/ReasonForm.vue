<script setup lang="ts">
// @trace FR-PLAN-02
// Reason box of "계획 취소" (ADR-0057/0061: a business cancel always carries a reason; no physical delete). The project has no
// modal component (ADR-0134), so it opens inline inside the detail panel.
import { computed, ref } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'

const props = defineProps<{ id: string; label: string; confirmLabel: string; busy?: boolean; error?: string; reasonError?: string; note?: string }>()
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
  <form class="wp-inline" novalidate @submit.prevent="submit">
    <p v-if="note" class="wp-hint">{{ note }}</p>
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
    <ClosedAwareBanner v-if="error" :text="error" />
    <div class="wp-actions wp-actions--end">
      <button type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('back')">돌아가기</button>
      <button type="submit" class="btn btn--filled btn--danger btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">{{ confirmLabel }}</button>
    </div>
  </form>
</template>
