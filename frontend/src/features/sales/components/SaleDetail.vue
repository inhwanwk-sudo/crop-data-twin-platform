<script setup lang="ts">
// @trace FR-SALE-04 FR-SALE-07 FR-SALE-06
// SCR-SALE-02 right detail panel (ADR-0115): every action of one sale lives here (판매 확정, 수정, 판매 취소, 배분 내역). Money actions send one
// Idempotency-Key per intent (intent.ts): a retry after a lost response reuses it, a new action gets a new one, and a second click while a request is
// in flight does nothing. No physical delete: the cancel action is a status change with a mandatory reason.
import { computed, reactive, ref } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import LotAllocationSection from '@/features/sales_lot/components/LotAllocationSection.vue'
import SaleAllocations from '@/features/sales_lot/components/SaleAllocations.vue'
import { MSG as LOT_MSG, NO_LOT, withAllocations, type LotState } from '@/features/sales_lot/rules'
import type { AllocationRow } from '@/features/sales_lot/types'
import { cancelSale, confirmSale, patchSale } from '../api'
import { describeSaleError } from '../errors'
import { createIntent } from '../intent'
import {
  CHANNELS, channelLabel, editFormOf, formatNumber, patchBody, saleActions, statusLabel, validateEdit,
  type EditErrors, type EditForm, type SalePerms,
} from '../rules'
import type { SaleRow } from '../types'

const props = defineProps<{ sale: SaleRow; farm: string; today: string; remaining: number | null; perms: SalePerms; prep: boolean }>()
const emit = defineEmits<{ done: [message: string]; reload: [] }>()

const form = ref<null | 'confirm' | 'edit' | 'cancel'>(null)
const busy = ref(false)
const banner = ref('')
const comment = ref('')
const cancelReason = ref('')
const cancelError = ref('')
const edit = reactive<EditForm>(editFormOf(props.sale))
const editErrors = ref<EditErrors>({})
/** WO-426 (FR-SALE-03): the allocations of this sale (empty = a Core direct-deduction sale) and the state of the lot area in the correction form. */
const lotItems = ref<AllocationRow[]>([])
const editLot = ref<LotState>(NO_LOT)
const editLotReload = ref(0)
const confirmIntent = createIntent()
const editIntent = createIntent()
const cancelIntent = createIntent()

const actions = computed(() => saleActions(props.sale, props.perms, { prep: props.prep }))
const badge = computed(() => ({ 'sl-badge--pending': props.sale.approval_status === 'PENDING', 'sl-badge--confirmed': props.sale.approval_status === 'CONFIRMED' }))

function open(f: 'confirm' | 'edit' | 'cancel') {
  banner.value = ''
  if (form.value === f) {
    form.value = null
    return
  }
  if (f === 'edit') {
    Object.assign(edit, editFormOf(props.sale))
    editErrors.value = {}
  }
  form.value = f
}

async function run(intent: ReturnType<typeof createIntent>, fingerprint: string, call: (key: string) => Promise<unknown>, ok: string, known: string[]) {
  if (busy.value) return
  busy.value = true
  banner.value = ''
  try {
    await call(intent.keyFor(fingerprint))
    intent.settle('ok')
    form.value = null
    emit('done', ok)
  } catch (e) {
    intent.settle(intent.outcomeOf(e as { status?: number }))
    const v = describeSaleError(e, known)
    banner.value = v.banner
    if (v.fields.reason) cancelError.value = v.fields.reason
    if (Object.keys(v.fields).length > 0) editErrors.value = v.fields as EditErrors
    if (v.fields.allocations) editLotReload.value++
    if (v.reopen) form.value = null
    if (v.refresh) emit('reload')
  } finally {
    busy.value = false
  }
}

function submitConfirm() {
  const c = comment.value.trim()
  return run(confirmIntent, `${props.sale.sales_log_id}|${c}`, (k) => confirmSale(props.sale.sales_log_id, c, k, props.farm), '판매를 확정했습니다.', [])
}
function submitEdit() {
  if (busy.value) return
  banner.value = ''
  const lotMode = lotItems.value.length > 0
  editErrors.value = validateEdit(edit, props.today, props.sale, lotMode ? null : props.remaining)
  if (lotMode && editLot.value.changed) delete editErrors.value.nothing
  if (Object.keys(editErrors.value).length > 0 || (lotMode && !editLot.value.ok)) return
  const body = withAllocations(patchBody(props.sale, edit), lotMode ? editLot.value : NO_LOT)
  return run(editIntent, JSON.stringify(body), (k) => patchSale(props.sale.sales_log_id, body, k, props.farm), '판매를 수정했습니다.',
    ['sold_qty', 'unit_price_amount', 'buyer_name', 'sales_channel', 'sales_channel_name', 'sold_at', 'reason', 'allocations'])
}
function submitCancel() {
  if (busy.value) return
  cancelError.value = ''
  const reason = cancelReason.value.trim()
  if (reason === '') {
    cancelError.value = '취소 사유를 입력해 주세요.'
    return
  }
  return run(cancelIntent, `${props.sale.sales_log_id}|${reason}`, (k) => cancelSale(props.sale.sales_log_id, reason, k, props.farm), '판매를 취소했습니다.', ['reason'])
}
</script>

<template>
  <section class="sl-panel" aria-label="판매 상세">
    <h2 tabindex="-1" data-panel-heading>{{ sale.buyer_name || '(구매처 없음)' }}</h2>
    <dl class="sl-dl">
      <dt>판매일</dt>
      <dd>{{ sale.sold_at }}</dd>
      <dt>작형</dt>
      <dd>{{ sale.crop_cycle_id }}</dd>
      <dt>판매채널</dt>
      <dd>{{ channelLabel(sale.sales_channel) }}</dd>
      <dt>판매수량</dt>
      <dd>{{ formatNumber(sale.sold_qty) }}</dd>
      <dt>단가</dt>
      <dd>{{ formatNumber(sale.unit_price_amount) }}원</dd>
      <dt>판매금액</dt>
      <dd>{{ formatNumber(sale.sales_amount) }}원</dd>
      <dt>상태</dt>
      <dd><span class="sl-badge" :class="badge">{{ statusLabel(sale.approval_status) }}</span></dd>
    </dl>

    <ClosedAwareBanner v-if="banner" :text="banner" />

    <div class="sl-actions">
      <BaseButton v-if="actions.confirm.show" :disabled="!actions.confirm.enabled" :aria-expanded="form === 'confirm' ? 'true' : 'false'" @click="open('confirm')">판매 확정</BaseButton>
      <BaseButton v-if="actions.edit.show" weight="outline" :disabled="!actions.edit.enabled" :aria-expanded="form === 'edit' ? 'true' : 'false'" @click="open('edit')">수정</BaseButton>
      <BaseButton v-if="actions.cancel.show" weight="outline" intent="danger" :disabled="!actions.cancel.enabled" :aria-expanded="form === 'cancel' ? 'true' : 'false'" @click="open('cancel')">판매 취소</BaseButton>
      <SaleAllocations v-if="actions.allocations.show" :sale-id="sale.sales_log_id" :farm="farm" :reload-key="sale.updated_at" :legacy-reason="actions.allocations.reason" @loaded="lotItems = $event" />
    </div>
    <p v-if="actions.confirm.show && actions.confirm.reason" class="sl-reason">판매 확정: {{ actions.confirm.reason }}</p>
    <p v-if="actions.edit.show && actions.edit.reason" class="sl-reason">수정: {{ actions.edit.reason }}</p>
    <p v-if="actions.cancel.show && actions.cancel.reason" class="sl-reason">판매 취소: {{ actions.cancel.reason }}</p>
    <p v-if="actions.cancelNote" class="sl-reason">{{ actions.cancelNote }}</p>

    <form v-if="form === 'confirm'" class="sl-form" aria-label="판매 확정" novalidate @submit.prevent="submitConfirm">
      <p class="sl-hint">'{{ sale.buyer_name }}' {{ formatNumber(sale.sales_amount) }}원 판매를 확정합니다. 확정 후에는 수정할 수 없고, 취소는 농장 대표만 할 수 있습니다. 정산 확정은 판매 확정자와 다른 사용자가 합니다.</p>
      <div class="form-field">
        <label class="form-label" for="sl-confirm-comment">확정 메모(선택)</label>
        <textarea id="sl-confirm-comment" v-model="comment" class="form-control" rows="2" maxlength="500" />
      </div>
      <div class="sl-actions sl-actions--end">
        <button type="button" class="btn btn--outline btn--neutral btn--md" @click="form = null">닫기</button>
        <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">확정</button>
      </div>
    </form>

    <form v-if="form === 'edit'" class="sl-form" aria-label="판매 수정" novalidate @submit.prevent="submitEdit">
      <p v-if="remaining !== null" class="sl-hint">이 판매를 제외한 잔여 판매가능 수량: {{ formatNumber(remaining + sale.sold_qty) }}</p>
      <p v-if="editErrors.nothing" class="form-error-msg">{{ editErrors.nothing }}</p>
      <LotAllocationSection v-if="lotItems.length > 0" mode="edit" :cycle="sale.crop_cycle_id" :farm="farm" :sold-qty="edit.sold_qty" :disabled="prep || busy" :own="lotItems" :server-error="(editErrors as Record<string, string | undefined>).allocations" :reload-key="editLotReload" @state="editLot = $event" />
      <div class="sl-row2">
        <div class="form-field">
          <label class="form-label form-label--required" for="sl-e-qty">판매수량</label>
          <input id="sl-e-qty" v-model="edit.sold_qty" class="form-control" inputmode="decimal" :class="{ 'is-error': !!editErrors.sold_qty }" :aria-invalid="editErrors.sold_qty ? 'true' : undefined" :aria-describedby="editErrors.sold_qty ? 'sl-e-qty-e' : undefined" />
          <p v-if="editErrors.sold_qty" id="sl-e-qty-e" class="form-error-msg">{{ editErrors.sold_qty }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="sl-e-price">단가(원)</label>
          <input id="sl-e-price" v-model="edit.unit_price_amount" class="form-control" inputmode="decimal" :class="{ 'is-error': !!editErrors.unit_price_amount }" :aria-invalid="editErrors.unit_price_amount ? 'true' : undefined" :aria-describedby="editErrors.unit_price_amount ? 'sl-e-price-e' : undefined" />
          <p v-if="editErrors.unit_price_amount" id="sl-e-price-e" class="form-error-msg">{{ editErrors.unit_price_amount }}</p>
        </div>
      </div>
      <div class="sl-row2">
        <div class="form-field">
          <label class="form-label form-label--required" for="sl-e-buyer">구매처</label>
          <input id="sl-e-buyer" v-model="edit.buyer_name" class="form-control" :class="{ 'is-error': !!editErrors.buyer_name }" :aria-invalid="editErrors.buyer_name ? 'true' : undefined" :aria-describedby="editErrors.buyer_name ? 'sl-e-buyer-e' : undefined" />
          <p v-if="editErrors.buyer_name" id="sl-e-buyer-e" class="form-error-msg">{{ editErrors.buyer_name }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="sl-e-channel">판매채널</label>
          <select id="sl-e-channel" v-model="edit.sales_channel" class="form-control" :class="{ 'is-error': !!editErrors.sales_channel }">
            <option v-if="!CHANNELS.some(([v]) => v === edit.sales_channel)" value="">선택하세요</option>
            <option v-for="[v, l] in CHANNELS" :key="v" :value="v">{{ l }}</option>
          </select>
          <p v-if="editErrors.sales_channel" class="form-error-msg">{{ editErrors.sales_channel }}</p>
        </div>
      </div>
      <div v-if="edit.sales_channel === 'OTHER' && sale.sales_channel !== 'OTHER'" class="form-field">
        <label class="form-label form-label--required" for="sl-e-chname">채널 명칭</label>
        <input id="sl-e-chname" v-model="edit.sales_channel_name" class="form-control" maxlength="100" :class="{ 'is-error': !!editErrors.sales_channel_name }" :aria-invalid="editErrors.sales_channel_name ? 'true' : undefined" />
        <p v-if="editErrors.sales_channel_name" class="form-error-msg">{{ editErrors.sales_channel_name }}</p>
      </div>
      <div class="form-field">
        <label class="form-label form-label--required" for="sl-e-date">판매일</label>
        <input id="sl-e-date" v-model="edit.sold_at" type="date" :max="today" class="form-control" :class="{ 'is-error': !!editErrors.sold_at }" :aria-invalid="editErrors.sold_at ? 'true' : undefined" />
        <p v-if="editErrors.sold_at" class="form-error-msg">{{ editErrors.sold_at }}</p>
      </div>
      <div class="form-field">
        <label class="form-label form-label--required" for="sl-e-reason">수정 사유</label>
        <textarea id="sl-e-reason" v-model="edit.reason" class="form-control" rows="2" maxlength="500" :class="{ 'is-error': !!editErrors.reason }" aria-required="true" :aria-invalid="editErrors.reason ? 'true' : undefined" :aria-describedby="editErrors.reason ? 'sl-e-reason-e' : undefined" />
        <p v-if="editErrors.reason" id="sl-e-reason-e" class="form-error-msg">{{ editErrors.reason }}</p>
      </div>
      <div class="sl-actions sl-actions--end">
        <button type="button" class="btn btn--outline btn--neutral btn--md" @click="form = null">닫기</button>
        <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">수정 저장</button>
      </div>
    </form>

    <form v-if="form === 'cancel'" class="sl-form" aria-label="판매 취소" novalidate @submit.prevent="submitCancel">
      <p v-if="lotItems.length > 0" class="sl-hint">{{ LOT_MSG.restore }}</p>
      <p class="sl-hint">판매를 취소해도 기록은 지워지지 않고 취소 상태로 남습니다(삭제가 아닙니다). 취소한 판매는 잔여 판매가능 수량과 손익 집계에서 빠지며 되돌릴 수 없습니다.</p>
      <div class="form-field">
        <label class="form-label form-label--required" for="sl-c-reason">취소 사유</label>
        <textarea id="sl-c-reason" v-model="cancelReason" class="form-control" rows="2" maxlength="500" aria-required="true" :class="{ 'is-error': !!cancelError }" :aria-invalid="cancelError ? 'true' : undefined" :aria-describedby="cancelError ? 'sl-c-reason-e' : undefined" />
        <p v-if="cancelError" id="sl-c-reason-e" class="form-error-msg">{{ cancelError }}</p>
      </div>
      <div class="sl-actions sl-actions--end">
        <button type="button" class="btn btn--outline btn--neutral btn--md" @click="form = null">닫기</button>
        <button type="submit" class="btn btn--filled btn--danger btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">판매 취소 실행</button>
      </div>
    </form>
  </section>
</template>
