<script setup lang="ts">
// @trace FR-WORK-06 FR-WORK-10
// Reason box of a business cancel (ADR-0057/0061: a cancel always carries a reason; no physical delete). The project has no general
// modal (ADR-0134: PhotoReviewModal is the only one), so it opens inline. The typed reason stays while the request fails, so a retry is one click.
import { computed, ref } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'

const props = defineProps<{ id: string; formLabel: string; label: string; confirmLabel: string; busy?: boolean; error?: string; reasonError?: string; note?: string }>()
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
  <form class="wl-inline" :aria-label="formLabel" novalidate @submit.prevent="submit">
    <p v-if="note" class="wl-hint">{{ note }}</p>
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
    <div class="wl-actions wl-actions--end">
      <button type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('back')">돌아가기</button>
      <button type="submit" class="btn btn--filled btn--danger btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">{{ confirmLabel }}</button>
    </div>
  </form>
</template>
