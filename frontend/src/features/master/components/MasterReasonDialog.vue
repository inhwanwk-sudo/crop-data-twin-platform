<script setup lang="ts">
// @trace FR-MASTER-01 FR-MASTER-02 FR-MASTER-05 (ADR-0019/0057: no delete; stopping a record needs a reason)
// Reason modal on a native <dialog> (focus trap, Esc, focus return from the platform). Empty reason -> inline error, nothing is sent.
import { computed, nextTick, ref, watch } from 'vue'

const props = defineProps<{
  open: boolean
  title: string
  /** Label of the confirm button, e.g. "사용 중지" / "사용 종료". */
  confirmLabel: string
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
  <dialog ref="dlg" class="master-dialog" aria-labelledby="master-dialog-title" @cancel.prevent="emit('cancel')">
    <form class="master-dialog__form" novalidate @submit.prevent="submit">
      <h2 id="master-dialog-title">{{ title }}</h2>
      <p class="master-reason">삭제가 아니라 사용을 멈추는 처리입니다. 과거 기록은 그대로 남고, 사유가 변경 이력에 기록됩니다.</p>
      <div class="form-field">
        <label class="form-label form-label--required" for="master-dialog-reason">사유</label>
        <textarea
          id="master-dialog-reason"
          v-model="reason"
          class="form-control master-textarea"
          rows="3"
          aria-required="true"
          :aria-invalid="invalid ? 'true' : undefined"
          :aria-describedby="invalid ? 'master-dialog-reason-error' : undefined"
        />
        <p v-if="invalid" id="master-dialog-reason-error" class="form-error-msg">사유를 입력해 주세요.</p>
      </div>
      <p v-if="error" class="form-error-msg" role="alert">{{ error }}</p>
      <div class="master-dialog__actions">
        <button type="button" class="btn btn--outline btn--neutral" @click="emit('cancel')">취소</button>
        <button type="submit" class="btn btn--filled btn--danger" :disabled="busy">{{ confirmLabel }}</button>
      </div>
    </form>
  </dialog>
</template>

<style>
.master-dialog {
  width: min(480px, 92vw);
  border: 1px solid var(--color-border-default);
  border-radius: var(--radius-lg);
  padding: 0;
  color: var(--color-text-default);
}
.master-dialog::backdrop {
  background: rgb(0 0 0 / 0.45);
}
.master-dialog__form {
  display: grid;
  gap: var(--space-3);
  padding: var(--space-5);
}
.master-dialog__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-2);
}
@media (max-width: 767px) {
  .master-dialog {
    width: 100vw;
    max-width: 100vw;
    margin: auto 0 0;
    border-radius: var(--radius-lg) var(--radius-lg) 0 0;
  }
  .master-dialog__actions .btn {
    min-height: 44px;
    flex: 1;
  }
}
</style>
