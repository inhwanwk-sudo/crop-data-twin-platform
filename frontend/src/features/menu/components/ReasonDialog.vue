<script setup lang="ts">
// @trace FR-MENU-01
// CMP-CTN-002 ReasonModal on a native <dialog> (focus trap, Esc, focus return come from the platform).
// The reason is mandatory for every business "cancel" (ADR-0057): empty -> inline error, nothing is sent.
import { computed, nextTick, ref, watch } from 'vue'

const props = defineProps<{
  open: boolean
  title: string
  /** Optional caution shown above the reason (e.g. children disappear with their group). */
  warning?: string
  busy?: boolean
  /** Server error shown inside the dialog (standard error model message). */
  error?: string
}>()
const emit = defineEmits<{ confirm: [reason: string]; cancel: [] }>()

const dlg = ref<HTMLDialogElement | null>(null)
const reason = ref('')
const touched = ref(false)
const invalid = computed(() => touched.value && reason.value.trim() === '')

watch(
  () => props.open,
  async (o) => {
    await nextTick()
    const d = dlg.value
    if (!d) return
    if (o && !d.open) {
      reason.value = ''
      touched.value = false
      d.showModal()
    } else if (!o && d.open) {
      d.close()
    }
  },
  { immediate: true, flush: 'post' },
)

function submit() {
  touched.value = true
  if (reason.value.trim() === '') return
  emit('confirm', reason.value.trim())
}
</script>

<template>
  <dialog ref="dlg" class="reason-dialog" aria-labelledby="reason-dialog-title" @cancel.prevent="emit('cancel')">
    <form class="reason-dialog__form" novalidate @submit.prevent="submit">
      <h2 id="reason-dialog-title">{{ title }}</h2>
      <p v-if="warning" class="reason-dialog__warning">{{ warning }}</p>
      <div class="form-field">
        <label class="form-label form-label--required" for="reason-dialog-reason">사유</label>
        <textarea
          id="reason-dialog-reason"
          v-model="reason"
          class="form-control reason-dialog__text"
          rows="3"
          aria-required="true"
          :aria-invalid="invalid ? 'true' : undefined"
          :aria-describedby="invalid ? 'reason-dialog-error' : undefined"
        />
        <p v-if="invalid" id="reason-dialog-error" class="form-error-msg">사유를 입력해 주세요.</p>
      </div>
      <p v-if="error" class="form-error-msg" role="alert">{{ error }}</p>
      <div class="reason-dialog__actions">
        <button type="button" class="btn btn--outline btn--neutral" @click="emit('cancel')">취소</button>
        <button type="submit" class="btn btn--filled btn--danger" :disabled="busy">사용중지</button>
      </div>
    </form>
  </dialog>
</template>

<style>
.reason-dialog {
  width: min(480px, 92vw);
  border: 1px solid var(--color-border-default);
  border-radius: var(--radius-lg);
  padding: 0;
  color: var(--color-text-default);
}
.reason-dialog::backdrop {
  background: rgb(0 0 0 / 0.45);
}
.reason-dialog__form {
  display: grid;
  gap: var(--space-3);
  padding: var(--space-5);
}
.reason-dialog__warning {
  padding: var(--space-3);
  border: 1px solid var(--color-warning-border);
  background: var(--color-warning-bg);
  border-radius: var(--radius-md);
}
.reason-dialog__text {
  height: auto;
  min-height: 88px;
  padding: var(--space-2) var(--space-3);
  font: inherit;
  resize: vertical;
}
.reason-dialog__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-2);
}
@media (max-width: 767px) {
  .reason-dialog {
    width: 100vw;
    max-width: 100vw;
    margin: auto 0 0;
    border-radius: var(--radius-lg) var(--radius-lg) 0 0;
  }
  .reason-dialog__actions .btn {
    min-height: 44px;
    flex: 1;
  }
}
</style>
