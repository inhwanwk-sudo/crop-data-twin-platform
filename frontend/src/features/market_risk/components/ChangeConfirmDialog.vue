<script setup lang="ts">
// @trace FR-RISK-02 FR-DATASRC-01 FR-AUTH-25
// "정정 사유 모달" (screen design Extended v1.15 section 0.13): the change shown before/after + the reason (mandatory, audit_log). Also the cancel / 사용 금지 reason dialog (no rows) and the
// plain confirmation (no reason, e.g. the HIGH-level alert notice). Native <dialog> (focus trap, Esc, focus return from the platform). Nothing is sent with an empty reason. After an unanswered
// attempt (`network`) the confirm button reads "다시 시도"; offline (`blocked`) it is disabled with the reason, the typed reason stays.
import { computed, nextTick, ref, useId, watch } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import type { ChangeRow } from '../rules'

const props = withDefaults(
  defineProps<{
    open: boolean
    title: string
    confirmLabel: string
    rows?: ChangeRow[]
    message?: string
    /** A notice shown above the reason (e.g. 알림이 발송됩니다). */
    notice?: string
    reasonRequired?: boolean
    danger?: boolean
    busy?: boolean
    /** Server / network error shown inside the dialog. */
    error?: string
    /** The last attempt got no answer: the next one is a retry. */
    network?: boolean
    /** The error is the closed-period answer: show the reopen guidance (with the link) and keep the dialog and the typed reason. */
    closed?: boolean
    closedMonth?: string
    closedCycleId?: string
    /** Offline: the confirm button is disabled and this text says why. */
    blocked?: string
  }>(),
  { rows: () => [], message: '', notice: '', reasonRequired: true, danger: false, busy: false, error: '', network: false, closed: false, closedMonth: undefined, closedCycleId: undefined, blocked: '' },
)
const emit = defineEmits<{ confirm: [reason: string]; cancel: [] }>()

const dlg = ref<HTMLDialogElement | null>(null)
const reason = ref('')
const touched = ref(false)
const invalid = computed(() => props.reasonRequired && touched.value && reason.value.trim() === '')
const uid = useId()
const titleId = `${uid}-title`
const reasonId = `${uid}-reason`
const blockedId = `${uid}-blocked`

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
  if (props.reasonRequired && reason.value.trim() === '') return
  emit('confirm', reason.value.trim())
}
</script>

<template>
  <dialog ref="dlg" class="rk-dialog" :aria-labelledby="titleId" @cancel.prevent="emit('cancel')">
    <form class="rk-dialog__form" novalidate @submit.prevent="submit">
      <h2 :id="titleId">{{ title }}</h2>
      <p v-if="message" class="rk-hint">{{ message }}</p>
      <table v-if="rows.length > 0" class="rk-changes" aria-label="변경 내용">
        <thead>
          <tr>
            <th scope="col">항목</th>
            <th scope="col">변경 전</th>
            <th scope="col">변경 후</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in rows" :key="r.field">
            <th scope="row">{{ r.label }}</th>
            <td>{{ r.before }}</td>
            <td>{{ r.after }}</td>
          </tr>
        </tbody>
      </table>
      <p v-if="notice" class="rk-notice">{{ notice }}</p>
      <div v-if="reasonRequired" class="form-field">
        <label class="form-label form-label--required" :for="reasonId">사유</label>
        <textarea
          :id="reasonId"
          v-model="reason"
          class="form-control rk-textarea"
          rows="3"
          maxlength="500"
          aria-required="true"
          :aria-invalid="invalid ? 'true' : undefined"
          :aria-describedby="invalid ? `${reasonId}-error` : undefined"
        />
        <p v-if="invalid" :id="`${reasonId}-error`" class="form-error-msg">사유를 입력해 주세요.</p>
      </div>
      <ClosedAwareBanner v-if="error && closed" :text="error" :month="closedMonth" :crop-cycle-id="closedCycleId" />
      <p v-else-if="error" class="form-error-msg" role="alert">{{ error }}</p>
      <p v-if="blocked" :id="blockedId" class="rk-hint" role="status">{{ blocked }}</p>
      <div class="rk-dialog__actions">
        <button type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('cancel')">돌아가기</button>
        <button type="submit" class="btn btn--filled btn--md" :class="danger ? 'btn--danger' : 'btn--neutral'" :disabled="busy || !!blocked" :aria-busy="busy ? 'true' : undefined" :aria-describedby="blocked ? blockedId : undefined">
          {{ network ? '다시 시도' : confirmLabel }}
        </button>
      </div>
    </form>
  </dialog>
</template>
