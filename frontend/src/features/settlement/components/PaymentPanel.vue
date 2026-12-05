<script setup lang="ts">
// @trace FR-SETTLE-02 FR-SETTLE-03 FR-SETTLE-06
// SCR-SETTLE-02 right detail panel (ADR-0140 Master-Detail): the linked sale and settlement, the receivable calculation (미수금 = 정산금액 − 입금액,
// ADR-0014; every figure is the server's, GET /settlements/{id}), the payment history and the actions 입금 기록 (Primary), 입금 수정 and 입금 취소 (더보기,
// reason required, never a delete). Saving above the settlement amount is allowed with a warning (ADR-0054). Money actions send one Idempotency-Key per
// intent (intent.ts): a retry after a lost response reuses it, a new action gets a new one, a second click while a request is in flight does nothing.
// A closed month (by paid_at) guides to the reopen request. Needs SETTLEMENT_CREATE for the actions; SETTLEMENT_VIEW for the panel.
import { computed, reactive, ref } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { cancelPayment, createPayment, patchPayment } from '../api'
import { describeError } from '../errors'
import { createIntent } from '../intent'
import {
  editPayForm, emptyPayForm, formatNumber, overBy, patchPayBody, payBody, paymentActions, recordAction, statusBadge, statusLabel, validateEditPay, validatePay,
  type EditPayErrors, type EditPayForm, type FormErrors, type PayForm,
} from '../rules'
import type { PaymentRow, SettlementView } from '../types'

const props = defineProps<{ title: string; cycle: string; salesAmount: number | null; view: SettlementView; farm: string; perms: { create: boolean }; prep: boolean; today: string }>()
const emit = defineEmits<{ saved: [message: string, over: number]; reload: [] }>()

type FormState = { kind: 'record' } | { kind: 'edit'; p: PaymentRow } | { kind: 'cancel'; p: PaymentRow } | null
const form = ref<FormState>(null)
const menuFor = ref<string | null>(null)
const busy = ref(false)
const banner = ref('')
const recordForm = reactive<PayForm>(emptyPayForm(props.today))
const recordErrors = ref<FormErrors<PayForm>>({})
const editForm = reactive<EditPayForm>({ paid_amount: '', paid_at: '', payment_method: '', reason: '' })
const editErrors = ref<EditPayErrors>({})
const cancelReason = ref('')
const cancelError = ref('')
const recordIntent = createIntent()
const editIntent = createIntent()
const cancelIntent = createIntent()

const status = computed(() => props.view.approval_status)
const record = computed(() => recordAction(props.view, props.perms, { prep: props.prep }))
const rowStatus = computed(() => ({ id: props.view.settlement_log_id, title: props.title, status: status.value, settlement_amount: props.view.settlement_amount, paid_total: props.view.paid_total, receivable_amount: props.view.receivable_amount }))
const badgeText = computed(() => statusBadge(rowStatus.value))
const badge = computed(() => ({ 'st-badge--pending': badgeText.value === '미수' || badgeText.value === '대기', 'st-badge--confirmed': badgeText.value === '완납', 'st-badge--over': badgeText.value === '초과', 'st-badge--cancelled': badgeText.value === '취소' }))
const money = (n: number | null) => (n === null ? '-' : `${formatNumber(n)}원`)
const over = computed(() => overBy(props.view.receivable_amount, recordForm.paid_amount))
const rowActions = (p: PaymentRow) => paymentActions(p, status.value, props.perms, { prep: props.prep })

function openRecord() {
  banner.value = ''
  if (form.value?.kind === 'record') {
    form.value = null
    return
  }
  Object.assign(recordForm, emptyPayForm(props.today))
  recordErrors.value = {}
  form.value = { kind: 'record' }
}
function openRow(kind: 'edit' | 'cancel', p: PaymentRow) {
  banner.value = ''
  menuFor.value = null
  if (kind === 'edit') {
    Object.assign(editForm, editPayForm(p))
    editErrors.value = {}
  } else {
    cancelReason.value = ''
    cancelError.value = ''
  }
  form.value = { kind, p }
}
function fail(e: unknown, intent: ReturnType<typeof createIntent>, known: string[]) {
  intent.settle(intent.outcomeOf(e as { status?: number }))
  const v = describeError(e, known, 'payment')
  banner.value = v.banner
  if (v.reopen) form.value = null
  if (v.refresh) emit('reload')
  return v
}

async function submitRecord() {
  if (busy.value) return
  banner.value = ''
  recordErrors.value = validatePay(recordForm, props.today)
  if (Object.keys(recordErrors.value).length > 0) return
  const body = payBody(recordForm)
  busy.value = true
  try {
    const saved = await createPayment(props.view.settlement_log_id, body, recordIntent.keyFor(`${props.view.settlement_log_id}|${JSON.stringify(body)}`), props.farm)
    recordIntent.settle('ok')
    form.value = null
    emit('saved', '입금을 기록했습니다.', saved.over_amount)
  } catch (e) {
    recordErrors.value = fail(e, recordIntent, ['paid_amount', 'paid_at', 'payment_method']).fields as FormErrors<PayForm>
  } finally {
    busy.value = false
  }
}
async function submitEdit() {
  const cur = form.value
  if (busy.value || cur?.kind !== 'edit') return
  banner.value = ''
  editErrors.value = validateEditPay(editForm, props.today, cur.p)
  if (Object.keys(editErrors.value).length > 0) return
  const body = patchPayBody(cur.p, editForm)
  busy.value = true
  try {
    const saved = await patchPayment(cur.p.payment_log_id, body, editIntent.keyFor(`${cur.p.payment_log_id}|${JSON.stringify(body)}`), props.farm)
    editIntent.settle('ok')
    form.value = null
    emit('saved', '입금을 정정했습니다.', saved.over_amount)
  } catch (e) {
    editErrors.value = fail(e, editIntent, ['paid_amount', 'paid_at', 'payment_method', 'reason']).fields as EditPayErrors
  } finally {
    busy.value = false
  }
}
async function submitCancel() {
  const cur = form.value
  if (busy.value || cur?.kind !== 'cancel') return
  banner.value = ''
  cancelError.value = ''
  const reason = cancelReason.value.trim()
  if (reason === '') {
    cancelError.value = '취소 사유를 입력해 주세요.'
    return
  }
  busy.value = true
  try {
    await cancelPayment(cur.p.payment_log_id, reason, cancelIntent.keyFor(`${cur.p.payment_log_id}|${reason}`), props.farm)
    cancelIntent.settle('ok')
    form.value = null
    emit('saved', '입금을 취소했습니다.', 0)
  } catch (e) {
    const v = fail(e, cancelIntent, ['reason'])
    if (v.fields.reason) cancelError.value = v.fields.reason
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="st-panel" aria-label="입금 상세">
    <h2 tabindex="-1" data-panel-heading>{{ title }}</h2>
    <p><span class="st-badge" :class="badge">{{ badgeText }}</span></p>

    <h3 class="st-sub">연결 판매</h3>
    <dl class="st-dl">
      <dt>작형</dt>
      <dd>{{ cycle || '-' }}</dd>
      <dt>판매금액</dt>
      <dd>{{ money(salesAmount) }}</dd>
      <dt>정산 번호</dt>
      <dd>{{ view.settlement_log_id }}</dd>
    </dl>
    <h3 class="st-sub">연결 정산</h3>
    <dl class="st-dl">
      <dt>수수료</dt>
      <dd>{{ money(view.commission_amount) }}</dd>
      <dt>운송비</dt>
      <dd>{{ money(view.transport_cost_amount) }}</dd>
      <dt>기타공제액</dt>
      <dd>{{ money(view.other_deduction_amount) }}</dd>
      <dt>정산 상태</dt>
      <dd>{{ statusLabel(status) }}</dd>
    </dl>
    <h3 class="st-sub">미수금 계산</h3>
    <dl class="st-dl">
      <dt>정산금액</dt>
      <dd>{{ money(view.settlement_amount) }}</dd>
      <dt>입금 합계</dt>
      <dd>{{ money(view.paid_total) }}</dd>
      <dt>미수금</dt>
      <dd>{{ money(view.receivable_amount) }}</dd>
    </dl>
    <p class="st-calc">미수금 = 정산금액 − 입금액</p>
    <p v-if="view.receivable_amount < 0" class="st-over">입금 합계가 정산금액보다 {{ formatNumber(-view.receivable_amount) }}원 많습니다(초과 입금, 감사이력에 기록됨).</p>

    <ClosedAwareBanner v-if="banner" :text="banner" />

    <div class="st-actions">
      <BaseButton v-if="record.show" :disabled="!record.enabled" :aria-expanded="form?.kind === 'record' ? 'true' : 'false'" @click="openRecord">입금 기록</BaseButton>
    </div>
    <p v-if="record.show && record.reason" class="st-reason">입금 기록: {{ record.reason }}</p>

    <form v-if="form?.kind === 'record' && record.enabled" class="st-form" aria-label="입금 기록" novalidate @submit.prevent="submitRecord">
      <p class="st-hint">입금은 정산 확정과 별도로 기록합니다. 입금 합계가 정산금액을 넘어도 저장은 되며, 경고와 함께 감사이력에 남습니다.</p>
      <div class="st-row2">
        <div class="form-field">
          <label class="form-label form-label--required" for="st-p-amount">입금액(원)</label>
          <input id="st-p-amount" v-model="recordForm.paid_amount" class="form-control" inputmode="decimal" :class="{ 'is-error': !!recordErrors.paid_amount }" :aria-invalid="recordErrors.paid_amount ? 'true' : undefined" :aria-describedby="recordErrors.paid_amount ? 'st-p-amount-e' : undefined" />
          <p v-if="recordErrors.paid_amount" id="st-p-amount-e" class="form-error-msg">{{ recordErrors.paid_amount }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="st-p-date">입금일</label>
          <input id="st-p-date" v-model="recordForm.paid_at" type="date" :max="today" class="form-control" :class="{ 'is-error': !!recordErrors.paid_at }" :aria-invalid="recordErrors.paid_at ? 'true' : undefined" :aria-describedby="recordErrors.paid_at ? 'st-p-date-e' : undefined" />
          <p v-if="recordErrors.paid_at" id="st-p-date-e" class="form-error-msg">{{ recordErrors.paid_at }}</p>
        </div>
      </div>
      <div class="form-field">
        <label class="form-label form-label--required" for="st-p-method">결제수단</label>
        <input id="st-p-method" v-model="recordForm.payment_method" class="form-control" maxlength="100" :class="{ 'is-error': !!recordErrors.payment_method }" :aria-invalid="recordErrors.payment_method ? 'true' : undefined" :aria-describedby="recordErrors.payment_method ? 'st-p-method-e' : undefined" />
        <p v-if="recordErrors.payment_method" id="st-p-method-e" class="form-error-msg">{{ recordErrors.payment_method }}</p>
      </div>
      <p v-if="over > 0" class="st-over" aria-live="polite">입력한 금액이 미수금보다 {{ formatNumber(over) }}원 많습니다. 저장은 할 수 있으며 초과 사실이 감사이력에 기록됩니다.</p>
      <div class="st-actions st-actions--end">
        <button type="button" class="btn btn--outline btn--neutral btn--md" @click="form = null">닫기</button>
        <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">입금 저장</button>
      </div>
    </form>

    <section class="st-hist" aria-label="입금 이력">
      <h3 class="st-sub">입금 이력</h3>
      <p v-if="view.payments.length === 0" class="st-empty">기록된 입금이 없습니다.</p>
      <table v-else class="st-table">
        <thead>
          <tr>
            <th scope="col">입금일</th>
            <th scope="col" class="num">입금액</th>
            <th scope="col">결제수단</th>
            <th scope="col">상태</th>
            <th scope="col">작업</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="p in view.payments" :key="p.payment_log_id" :class="{ 'is-cancelled': p.cancelled_at !== null }">
            <td data-label="입금일">{{ p.paid_at }}</td>
            <td data-label="입금액" class="num">{{ formatNumber(p.paid_amount) }}</td>
            <td data-label="결제수단">{{ p.payment_method || '-' }}</td>
            <td data-label="상태">{{ p.cancelled_at !== null ? '취소' : '정상' }}</td>
            <td data-label="작업">
              <template v-if="rowActions(p).show">
                <button type="button" class="st-link" :aria-expanded="menuFor === p.payment_log_id ? 'true' : 'false'" @click="menuFor = menuFor === p.payment_log_id ? null : p.payment_log_id">더보기</button>
                <span v-if="menuFor === p.payment_log_id" class="st-menu">
                  <button type="button" class="btn btn--outline btn--neutral btn--sm" :disabled="!rowActions(p).enabled" @click="openRow('edit', p)">입금 수정</button>
                  <button type="button" class="btn btn--outline btn--danger btn--sm" :disabled="!rowActions(p).enabled" @click="openRow('cancel', p)">입금 취소</button>
                </span>
              </template>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-if="prep && perms.create" class="st-reason">입금 수정·입금 취소: 준비 계정에서는 입금을 처리할 수 없습니다. 정식 계정으로 전환한 뒤 이용해 주세요.</p>
    </section>

    <form v-if="form?.kind === 'edit'" class="st-form" aria-label="입금 수정" novalidate @submit.prevent="submitEdit">
      <p class="st-hint">{{ form.p.paid_at }} 입금 {{ formatNumber(form.p.paid_amount) }}원을 정정합니다. 변경 전후 값과 사유가 감사이력에 남습니다.</p>
      <p v-if="editErrors.nothing" class="form-error-msg">{{ editErrors.nothing }}</p>
      <div class="st-row2">
        <div class="form-field">
          <label class="form-label form-label--required" for="st-e-amount">입금액(원)</label>
          <input id="st-e-amount" v-model="editForm.paid_amount" class="form-control" inputmode="decimal" :class="{ 'is-error': !!editErrors.paid_amount }" :aria-invalid="editErrors.paid_amount ? 'true' : undefined" :aria-describedby="editErrors.paid_amount ? 'st-e-amount-e' : undefined" />
          <p v-if="editErrors.paid_amount" id="st-e-amount-e" class="form-error-msg">{{ editErrors.paid_amount }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="st-e-date">입금일</label>
          <input id="st-e-date" v-model="editForm.paid_at" type="date" :max="today" class="form-control" :class="{ 'is-error': !!editErrors.paid_at }" :aria-invalid="editErrors.paid_at ? 'true' : undefined" :aria-describedby="editErrors.paid_at ? 'st-e-date-e' : undefined" />
          <p v-if="editErrors.paid_at" id="st-e-date-e" class="form-error-msg">{{ editErrors.paid_at }}</p>
        </div>
      </div>
      <div class="form-field">
        <label class="form-label form-label--required" for="st-e-method">결제수단</label>
        <input id="st-e-method" v-model="editForm.payment_method" class="form-control" maxlength="100" :class="{ 'is-error': !!editErrors.payment_method }" :aria-invalid="editErrors.payment_method ? 'true' : undefined" :aria-describedby="editErrors.payment_method ? 'st-e-method-e' : undefined" />
        <p v-if="editErrors.payment_method" id="st-e-method-e" class="form-error-msg">{{ editErrors.payment_method }}</p>
      </div>
      <div class="form-field">
        <label class="form-label form-label--required" for="st-e-reason">수정 사유</label>
        <textarea id="st-e-reason" v-model="editForm.reason" class="form-control" rows="2" maxlength="500" aria-required="true" :class="{ 'is-error': !!editErrors.reason }" :aria-invalid="editErrors.reason ? 'true' : undefined" :aria-describedby="editErrors.reason ? 'st-e-reason-e' : undefined" />
        <p v-if="editErrors.reason" id="st-e-reason-e" class="form-error-msg">{{ editErrors.reason }}</p>
      </div>
      <div class="st-actions st-actions--end">
        <button type="button" class="btn btn--outline btn--neutral btn--md" @click="form = null">닫기</button>
        <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">수정 저장</button>
      </div>
    </form>

    <form v-if="form?.kind === 'cancel'" class="st-form" aria-label="입금 취소" novalidate @submit.prevent="submitCancel">
      <p class="st-hint">{{ form.p.paid_at }} 입금 {{ formatNumber(form.p.paid_amount) }}원을 취소합니다. 기록은 지워지지 않고 취소 상태로 남습니다(삭제가 아닙니다). 취소한 입금은 입금 합계에서 빠지고 미수금이 다시 계산됩니다.</p>
      <div class="form-field">
        <label class="form-label form-label--required" for="st-pc-reason">취소 사유</label>
        <textarea id="st-pc-reason" v-model="cancelReason" class="form-control" rows="2" maxlength="500" aria-required="true" :class="{ 'is-error': !!cancelError }" :aria-invalid="cancelError ? 'true' : undefined" :aria-describedby="cancelError ? 'st-pc-reason-e' : undefined" />
        <p v-if="cancelError" id="st-pc-reason-e" class="form-error-msg">{{ cancelError }}</p>
      </div>
      <div class="st-actions st-actions--end">
        <button type="button" class="btn btn--outline btn--neutral btn--md" @click="form = null">닫기</button>
        <button type="submit" class="btn btn--filled btn--danger btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">입금 취소 실행</button>
      </div>
    </form>
  </section>
</template>
