<script setup lang="ts">
// @trace FR-SETTLE-03 FR-SETTLE-05
// SCR-SETTLE-01 right detail panel of an existing settlement (ADR-0115): the server's amounts and the paid total / receivable (GET /settlements/{id}),
// 정산 취소 (reason required, never a delete) and the way on to 입금 기록 (SCR-SETTLE-02). A CONFIRMED settlement is cancelled by the owner only
// (SETTLEMENT_CANCEL), other roles see why instead of a button; a live payment disables it ("입금 취소 후 가능"); a cancelled settlement is read-only.
import { computed, ref } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { cancelSettlement } from '../api'
import { describeError } from '../errors'
import { createIntent } from '../intent'
import { cancelAction, formatNumber, statusLabel, type SettlePerms } from '../rules'
import type { SettlementView } from '../types'

const props = defineProps<{ title: string; cycle: string; salesAmount: number | null; view: SettlementView; farm: string; perms: SettlePerms; prep: boolean; me: string | null }>()
const emit = defineEmits<{ done: [message: string]; reload: [] }>()

const open = ref(false)
const busy = ref(false)
const banner = ref('')
const reason = ref('')
const reasonError = ref('')
const intent = createIntent()

const live = computed(() => props.view.payments.filter((p) => p.cancelled_at === null).length)
const action = computed(() => cancelAction({ approval_status: props.view.approval_status, live_payments: live.value }, props.perms, { prep: props.prep }))
const badge = computed(() => ({ 'st-badge--pending': props.view.approval_status === 'PENDING', 'st-badge--confirmed': props.view.approval_status === 'CONFIRMED', 'st-badge--cancelled': props.view.approval_status === 'CANCELLED' }))
const who = computed(() => (props.view.approved_by === null ? '-' : props.view.approved_by === props.me ? '본인' : '다른 사용자'))
const money = (n: number | null) => (n === null ? '-' : `${formatNumber(n)}원`)

async function submit() {
  if (busy.value) return
  reasonError.value = ''
  banner.value = ''
  const r = reason.value.trim()
  if (r === '') {
    reasonError.value = '취소 사유를 입력해 주세요.'
    return
  }
  busy.value = true
  try {
    await cancelSettlement(props.view.settlement_log_id, r, intent.keyFor(`${props.view.settlement_log_id}|${r}`), props.farm)
    intent.settle('ok')
    open.value = false
    reason.value = ''
    emit('done', '정산을 취소했습니다.')
  } catch (e) {
    intent.settle(intent.outcomeOf(e as { status?: number }))
    const v = describeError(e, ['reason'], 'settlement')
    banner.value = v.banner
    if (v.fields.reason) reasonError.value = v.fields.reason
    if (v.refresh) emit('reload')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="st-panel" aria-label="정산 상세">
    <h2 tabindex="-1" data-panel-heading>{{ title }}</h2>
    <dl class="st-dl">
      <dt>작형</dt>
      <dd>{{ cycle || '-' }}</dd>
      <dt>판매금액</dt>
      <dd>{{ money(salesAmount) }}</dd>
      <dt>수수료</dt>
      <dd>{{ money(view.commission_amount) }}</dd>
      <dt>운송비</dt>
      <dd>{{ money(view.transport_cost_amount) }}</dd>
      <dt>기타공제액</dt>
      <dd>{{ money(view.other_deduction_amount) }}</dd>
      <dt>정산금액</dt>
      <dd>{{ money(view.settlement_amount) }}</dd>
      <dt>입금 합계</dt>
      <dd>{{ money(view.paid_total) }}</dd>
      <dt>미수금</dt>
      <dd>{{ money(view.receivable_amount) }}</dd>
      <dt>상태</dt>
      <dd><span class="st-badge" :class="badge">{{ statusLabel(view.approval_status) }}</span></dd>
      <dt>정산 확정자</dt>
      <dd>{{ who }}</dd>
    </dl>

    <ClosedAwareBanner v-if="banner" :text="banner" />

    <div class="st-actions">
      <BaseButton v-if="action.show" weight="outline" intent="danger" :disabled="!action.enabled" :aria-expanded="open ? 'true' : 'false'" @click="open = !open">정산 취소</BaseButton>
      <BaseButton v-if="view.approval_status === 'CONFIRMED' && perms.create" weight="outline" :to="`/settlements/payments?settlement_id=${encodeURIComponent(view.settlement_log_id)}`">입금 기록</BaseButton>
    </div>
    <p v-if="action.show && action.reason" class="st-reason">정산 취소: {{ action.reason }}</p>
    <p v-if="action.note" class="st-reason">{{ action.note }}</p>

    <form v-if="open && action.show && action.enabled" class="st-form" aria-label="정산 취소" novalidate @submit.prevent="submit">
      <p class="st-hint">정산을 취소해도 기록은 지워지지 않고 취소 상태로 남습니다(삭제가 아닙니다). 취소한 정산은 손익 집계에서 빠지며, 같은 판매에 정산을 다시 확정할 수 있습니다.</p>
      <div class="form-field">
        <label class="form-label form-label--required" for="st-x-reason">취소 사유</label>
        <textarea id="st-x-reason" v-model="reason" class="form-control" rows="2" maxlength="500" aria-required="true" :class="{ 'is-error': !!reasonError }" :aria-invalid="reasonError ? 'true' : undefined" :aria-describedby="reasonError ? 'st-x-reason-e' : undefined" />
        <p v-if="reasonError" id="st-x-reason-e" class="form-error-msg">{{ reasonError }}</p>
      </div>
      <div class="st-actions st-actions--end">
        <button type="button" class="btn btn--outline btn--neutral btn--md" @click="open = false">닫기</button>
        <button type="submit" class="btn btn--filled btn--danger btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">정산 취소 실행</button>
      </div>
    </form>
  </section>
</template>
