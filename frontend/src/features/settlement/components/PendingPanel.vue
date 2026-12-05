<script setup lang="ts">
// @trace FR-SETTLE-01 FR-SETTLE-04
// SCR-SETTLE-01 right detail panel of a sale that waits for its settlement (ADR-0115): 정산 확정 (Primary). The settlement is confirmed by somebody other
// than the confirmer of the sale (BMD-0017): his own sale is offered disabled with the reason, and the server's 403 is shown as it is. The settlement
// amount shown while typing is a preview; the server computes the real one. One Idempotency-Key per intent (intent.ts): a retry after a lost response
// reuses it, a new press after a rejection gets a new one, and a second click while a request is in flight does nothing. Needs SETTLEMENT_CONFIRM.
import { computed, reactive, ref } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { confirmSettlement } from '../api'
import { describeError } from '../errors'
import { createIntent } from '../intent'
import { confirmAction, confirmBody, emptyConfirmForm, formatNumber, previewSettlement, validateConfirm, type ConfirmErrors, type SettlePerms } from '../rules'
import type { PendingItem, Settlement } from '../types'

const props = defineProps<{ item: PendingItem; farm: string; perms: SettlePerms; prep: boolean; me: string | null }>()
const emit = defineEmits<{ confirmed: [settlement: Settlement]; reload: [] }>()

const open = ref(false)
const busy = ref(false)
const banner = ref('')
const form = reactive(emptyConfirmForm())
const errors = ref<ConfirmErrors>({})
const intent = createIntent()

const action = computed(() => confirmAction(props.item, props.perms, { prep: props.prep, me: props.me }))
const preview = computed(() => previewSettlement(props.item.amount, form))
const who = computed(() => (props.item.requested_by === null ? '-' : props.item.requested_by === props.me ? '본인' : '다른 사용자'))

async function submit() {
  if (busy.value) return
  banner.value = ''
  errors.value = validateConfirm(form, props.item.amount)
  if (Object.keys(errors.value).length > 0) return
  const body = confirmBody(form)
  busy.value = true
  try {
    const saved = await confirmSettlement(props.item.target_id, body, intent.keyFor(`${props.item.target_id}|${JSON.stringify(body)}`), props.farm)
    intent.settle('ok')
    emit('confirmed', saved)
  } catch (e) {
    intent.settle(intent.outcomeOf(e as { status?: number }))
    const v = describeError(e, ['commission_amount', 'transport_cost_amount', 'other_deduction_amount'], 'settlement')
    banner.value = v.banner
    errors.value = v.fields as ConfirmErrors
    if (v.refresh) emit('reload')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="st-panel" aria-label="정산 상세">
    <h2 tabindex="-1" data-panel-heading>{{ item.title }}</h2>
    <dl class="st-dl">
      <dt>작형</dt>
      <dd>{{ item.crop_cycle_id }}</dd>
      <dt>판매금액</dt>
      <dd>{{ formatNumber(item.amount) }}{{ item.amount === null ? '' : '원' }}</dd>
      <dt>판매 확정자</dt>
      <dd>{{ who }}</dd>
      <dt>상태</dt>
      <dd><span class="st-badge st-badge--pending">대기</span></dd>
    </dl>

    <ClosedAwareBanner v-if="banner" :text="banner" />

    <div class="st-actions">
      <BaseButton v-if="action.show" :disabled="!action.enabled" :aria-expanded="open ? 'true' : 'false'" @click="open = !open">정산 확정</BaseButton>
    </div>
    <p v-if="action.show && action.reason" class="st-reason">정산 확정: {{ action.reason }}</p>

    <form v-if="open && action.enabled" class="st-form" aria-label="정산 확정" novalidate @submit.prevent="submit">
      <p class="st-hint">판매금액에서 수수료·운송비·기타공제액을 뺀 금액이 정산금액입니다. 정산 확정은 판매를 확정한 사용자와 다른 사용자만 할 수 있습니다.</p>
      <p v-if="errors.total" class="form-error-msg" role="alert">{{ errors.total }}</p>
      <div class="st-row2">
        <div class="form-field">
          <label class="form-label form-label--required" for="st-c-commission">수수료(원)</label>
          <input id="st-c-commission" v-model="form.commission_amount" class="form-control" inputmode="decimal" :class="{ 'is-error': !!errors.commission_amount }" :aria-invalid="errors.commission_amount ? 'true' : undefined" :aria-describedby="errors.commission_amount ? 'st-c-commission-e' : undefined" />
          <p v-if="errors.commission_amount" id="st-c-commission-e" class="form-error-msg">{{ errors.commission_amount }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="st-c-transport">운송비(원)</label>
          <input id="st-c-transport" v-model="form.transport_cost_amount" class="form-control" inputmode="decimal" :class="{ 'is-error': !!errors.transport_cost_amount }" :aria-invalid="errors.transport_cost_amount ? 'true' : undefined" :aria-describedby="errors.transport_cost_amount ? 'st-c-transport-e' : undefined" />
          <p v-if="errors.transport_cost_amount" id="st-c-transport-e" class="form-error-msg">{{ errors.transport_cost_amount }}</p>
        </div>
      </div>
      <div class="form-field">
        <label class="form-label" for="st-c-other">기타공제액(원)</label>
        <input id="st-c-other" v-model="form.other_deduction_amount" class="form-control" inputmode="decimal" :class="{ 'is-error': !!errors.other_deduction_amount }" :aria-invalid="errors.other_deduction_amount ? 'true' : undefined" :aria-describedby="errors.other_deduction_amount ? 'st-c-other-e' : undefined" />
        <p v-if="errors.other_deduction_amount" id="st-c-other-e" class="form-error-msg">{{ errors.other_deduction_amount }}</p>
      </div>
      <p class="st-hint" aria-live="polite">
        <template v-if="preview !== null">예상 정산금액: {{ formatNumber(preview) }}원 (미리보기이며 최종 금액은 서버가 계산합니다)</template>
        <template v-else>수수료와 운송비를 입력하면 예상 정산금액을 보여 드립니다.</template>
      </p>
      <div class="st-actions st-actions--end">
        <button type="button" class="btn btn--outline btn--neutral btn--md" @click="open = false">닫기</button>
        <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">확정</button>
      </div>
    </form>
  </section>
</template>
