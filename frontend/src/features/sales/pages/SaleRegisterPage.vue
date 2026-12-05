<script setup lang="ts">
// @trace FR-SALE-01 FR-SALE-02 FR-SALE-06
// SCR-SALE-01 판매 등록 (PC, DOM-16). Spec: screen design Core v1.33 + API Core v1.26 section 11. Core mode only (FR-SALE-06 direct deduction from the
// cycle's remaining sellable quantity); the Extended lot-allocation area is shown disabled with its activation notice (ADR-0075), no logic. An optional
// order/contract block registers POST /sales-orders first and links it (FR-SALE-02). Money request: one Idempotency-Key per intent (intent.ts) - a retry
// after a lost response reuses it, the button is disabled while a request is in flight. The server judges every rule (remaining quantity, closed period).
import { computed, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import LotAllocationSection from '@/features/sales_lot/components/LotAllocationSection.vue'
import { NO_LOT, withAllocations, type LotState } from '@/features/sales_lot/rules'
import { useAccessStore } from '@/shell/access'
import { createOrder, createSale, getRemaining, listCycles } from '../api'
import { describeSaleError } from '../errors'
import { flash } from '../flash'
import { createIntent } from '../intent'
import { CHANNELS, PREP_REGISTER_REASON, amountOf, emptySaleForm, formatNumber, orderBody, parseNumber, saleBody, shortageOf, todayKst, validateSaleForm, type FormErrors, type SaleForm } from '../rules'
import type { CycleOption } from '../types'
import '../sales.css'

const access = useAccessStore()
const router = useRouter()
const today = todayKst()
const farm = computed(() => access.activeFarmId ?? '')
const form = reactive<SaleForm>(emptySaleForm(today))
const errors = ref<FormErrors<SaleForm>>({})
const banner = ref('')
const busy = ref(false)
const cycles = ref<CycleOption[]>([])
const remaining = ref<number | null>(null)
const remainingError = ref('')
/** ADR-0179 decision 2: the account type comes with /auth/me (no extra read, any role). */
const prep = computed(() => access.isPrepAccount)
const intent = createIntent()
/** WO-426 (FR-SALE-03/08): the lot-allocation area reports its state; with lots the sale is registered by allocations (sum = sold_qty), else Core direct deduction. */
const lot = ref<LotState>(NO_LOT)
const lotError = ref('')
const lotReload = ref(0)
/** The order created for the current order fields (kept so a retry of the sale never creates a second order). */
let order: { fingerprint: string; id: string } | null = null

const SELLABLE = ['IN_PROGRESS', 'HARVESTED']
const choices = computed(() => cycles.value.filter((c) => c.status === '' || SELLABLE.includes(c.status)))
const qty = computed(() => parseNumber(form.sold_qty))
const preview = computed(() => amountOf(qty.value, parseNumber(form.unit_price_amount)))
const shortage = computed(() => (lot.value.active ? 0 : shortageOf(remaining.value, qty.value)))
const blocked = computed(() => busy.value || prep.value || shortage.value > 0 || (lot.value.active && !lot.value.ok))

watch(
  farm,
  async (f) => {
    if (!f) return
    if (access.can('CROP_CYCLE_VIEW')) {
      try {
        cycles.value = (await listCycles(f)).sort((a, b) => b.crop_cycle_id.localeCompare(a.crop_cycle_id))
      } catch {
        cycles.value = []
      }
    }
  },
  { immediate: true },
)

let token = 0
watch(
  () => form.crop_cycle_id,
  async (c) => {
    const mine = ++token
    remaining.value = null
    remainingError.value = ''
    lotError.value = ''
    if (!c) return
    try {
      const r = await getRemaining(c, farm.value)
      if (mine === token) remaining.value = r
    } catch {
      if (mine === token) remainingError.value = '잔여 판매가능 수량을 불러오지 못했습니다. 저장할 때 서버가 다시 확인합니다.'
    }
  },
)

async function submit() {
  if (busy.value) return
  banner.value = ''
  lotError.value = ''
  errors.value = validateSaleForm(form, today, lot.value.active ? null : remaining.value)
  if (Object.keys(errors.value).length > 0 || blocked.value) return
  busy.value = true
  try {
    let orderId: string | null = null
    if (form.with_order) {
      const ob = orderBody(form)
      const fp = JSON.stringify(ob)
      if (!order || order.fingerprint !== fp) order = { fingerprint: fp, id: await createOrder(ob, farm.value) }
      orderId = order.id
    }
    const body = withAllocations(saleBody(form, orderId), lot.value)
    const key = intent.keyFor(JSON.stringify(body))
    const saved = await createSale(body, key, farm.value)
    intent.settle('ok')
    flash.value = '판매를 등록했습니다. 판매 확정을 기다리는 대기 상태입니다.'
    await router.push({ path: '/sales', query: { crop_cycle_id: saved.crop_cycle_id, sales_log_id: saved.sales_log_id } })
  } catch (e) {
    intent.settle(intent.outcomeOf(e as { status?: number }))
    const v = describeSaleError(e, ['crop_cycle_id', 'buyer_name', 'sales_channel', 'sales_channel_name', 'sold_at', 'sold_qty', 'unit_price_amount', 'sales_order_id', 'ordered_qty', 'order_price_amount', 'order_date', 'allocations'])
    const mapped: Record<string, string> = { ...v.fields }
    if (mapped.ordered_qty) mapped.order_qty = mapped.ordered_qty
    errors.value = mapped as FormErrors<SaleForm>
    banner.value = v.banner
    if (mapped.allocations) {
      lotError.value = mapped.allocations
      lotReload.value++
      if (!lot.value.active) banner.value = mapped.allocations
    }
    if (mapped.sold_qty && form.crop_cycle_id) void getRemaining(form.crop_cycle_id, farm.value).then((r) => (remaining.value = r)).catch(() => undefined)
  } finally {
    busy.value = false
  }
}

const err = (k: keyof SaleForm) => errors.value[k]
const bad = (k: keyof SaleForm) => ({ 'is-error': !!errors.value[k] })
const desc = (k: keyof SaleForm, id: string) => (errors.value[k] ? id : undefined)
</script>

<template>
  <div v-if="farm" :key="farm" class="sl-page">
    <h1>판매 등록</h1>
    <p class="sl-lead">판매처·수량·단가를 등록합니다. 등록한 판매는 대기 상태이며, 판매 확정 권한자가 목록에서 확정합니다.</p>
    <div class="sl-nav"><BaseButton weight="outline" to="/sales">판매 목록</BaseButton></div>

    <form class="sl-form sl-form--page" aria-label="판매 등록" novalidate @submit.prevent="submit">
      <div class="sl-row2">
        <div class="form-field">
          <label class="form-label form-label--required" for="sl-n-cycle">작형</label>
          <select id="sl-n-cycle" v-model="form.crop_cycle_id" class="form-control" :class="bad('crop_cycle_id')" aria-required="true" :aria-invalid="err('crop_cycle_id') ? 'true' : undefined" :aria-describedby="desc('crop_cycle_id', 'sl-n-cycle-e')">
            <option value="">작형을 선택하세요</option>
            <option v-for="c in choices" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
          </select>
          <p v-if="err('crop_cycle_id')" id="sl-n-cycle-e" class="form-error-msg">{{ err('crop_cycle_id') }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="sl-n-buyer">구매처</label>
          <input id="sl-n-buyer" v-model="form.buyer_name" class="form-control" maxlength="200" autocomplete="off" :class="bad('buyer_name')" aria-required="true" :aria-invalid="err('buyer_name') ? 'true' : undefined" :aria-describedby="desc('buyer_name', 'sl-n-buyer-e')" />
          <p v-if="err('buyer_name')" id="sl-n-buyer-e" class="form-error-msg">{{ err('buyer_name') }}</p>
        </div>
      </div>
      <p v-if="!form.crop_cycle_id" class="sl-hint">작형을 선택하면 잔여 판매가능 수량을 보여 드립니다.</p>
      <p v-else-if="remaining !== null" class="sl-hint">잔여 판매가능 수량: {{ formatNumber(remaining) }}</p>
      <p v-else-if="remainingError" class="sl-hint">{{ remainingError }}</p>
      <p v-if="!lot.active" class="sl-hint">저장 로트 배분 없이 이 작형의 판매가능 수량에서 바로 차감됩니다(Core 직접 차감).</p>

      <div class="sl-row2">
        <div class="form-field">
          <label class="form-label form-label--required" for="sl-n-channel">판매채널</label>
          <select id="sl-n-channel" v-model="form.sales_channel" class="form-control" :class="bad('sales_channel')" aria-required="true" :aria-invalid="err('sales_channel') ? 'true' : undefined" :aria-describedby="desc('sales_channel', 'sl-n-channel-e')">
            <option value="">선택하세요</option>
            <option v-for="[v, l] in CHANNELS" :key="v" :value="v">{{ l }}</option>
          </select>
          <p v-if="err('sales_channel')" id="sl-n-channel-e" class="form-error-msg">{{ err('sales_channel') }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="sl-n-date">판매일</label>
          <input id="sl-n-date" v-model="form.sold_at" type="date" :max="today" class="form-control" :class="bad('sold_at')" aria-required="true" :aria-invalid="err('sold_at') ? 'true' : undefined" :aria-describedby="desc('sold_at', 'sl-n-date-e')" />
          <p v-if="err('sold_at')" id="sl-n-date-e" class="form-error-msg">{{ err('sold_at') }}</p>
        </div>
      </div>
      <div v-if="form.sales_channel === 'OTHER'" class="form-field">
        <label class="form-label form-label--required" for="sl-n-chname">채널 명칭</label>
        <input id="sl-n-chname" v-model="form.sales_channel_name" class="form-control" maxlength="100" :class="bad('sales_channel_name')" aria-required="true" :aria-invalid="err('sales_channel_name') ? 'true' : undefined" :aria-describedby="desc('sales_channel_name', 'sl-n-chname-e')" />
        <p v-if="err('sales_channel_name')" id="sl-n-chname-e" class="form-error-msg">{{ err('sales_channel_name') }}</p>
      </div>

      <div class="sl-row2">
        <div class="form-field">
          <label class="form-label form-label--required" for="sl-n-qty">판매수량</label>
          <input id="sl-n-qty" v-model="form.sold_qty" class="form-control" inputmode="decimal" :class="bad('sold_qty')" aria-required="true" :aria-invalid="err('sold_qty') || shortage > 0 ? 'true' : undefined" aria-describedby="sl-n-qty-e" />
          <p v-if="err('sold_qty') || shortage > 0" id="sl-n-qty-e" class="form-error-msg">{{ err('sold_qty') || `잔여 판매가능 수량보다 ${formatNumber(shortage)} 많습니다.` }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="sl-n-price">단가(원)</label>
          <input id="sl-n-price" v-model="form.unit_price_amount" class="form-control" inputmode="decimal" :class="bad('unit_price_amount')" aria-required="true" :aria-invalid="err('unit_price_amount') ? 'true' : undefined" :aria-describedby="desc('unit_price_amount', 'sl-n-price-e')" />
          <p v-if="err('unit_price_amount')" id="sl-n-price-e" class="form-error-msg">{{ err('unit_price_amount') }}</p>
        </div>
      </div>
      <p v-if="preview !== null && qty > 0" class="sl-hint">예상 판매금액: {{ formatNumber(preview) }}원</p>

      <div class="sl-check">
        <input id="sl-n-order" v-model="form.with_order" type="checkbox" />
        <label for="sl-n-order">사전 주문·계약 정보도 함께 등록</label>
      </div>
      <template v-if="form.with_order">
        <div class="sl-row2">
          <div class="form-field">
            <label class="form-label form-label--required" for="sl-n-oqty">주문 수량</label>
            <input id="sl-n-oqty" v-model="form.order_qty" class="form-control" inputmode="decimal" :class="bad('order_qty')" :aria-invalid="err('order_qty') ? 'true' : undefined" :aria-describedby="desc('order_qty', 'sl-n-oqty-e')" />
            <p v-if="err('order_qty')" id="sl-n-oqty-e" class="form-error-msg">{{ err('order_qty') }}</p>
          </div>
          <div class="form-field">
            <label class="form-label form-label--required" for="sl-n-oprice">주문 단가(원)</label>
            <input id="sl-n-oprice" v-model="form.order_price_amount" class="form-control" inputmode="decimal" :class="bad('order_price_amount')" :aria-invalid="err('order_price_amount') ? 'true' : undefined" :aria-describedby="desc('order_price_amount', 'sl-n-oprice-e')" />
            <p v-if="err('order_price_amount')" id="sl-n-oprice-e" class="form-error-msg">{{ err('order_price_amount') }}</p>
          </div>
        </div>
        <div class="form-field">
          <label class="form-label" for="sl-n-odate">주문일</label>
          <input id="sl-n-odate" v-model="form.order_date" type="date" class="form-control" :class="bad('order_date')" :aria-invalid="err('order_date') ? 'true' : undefined" />
          <p v-if="err('order_date')" class="form-error-msg">{{ err('order_date') }}</p>
        </div>
      </template>

      <LotAllocationSection mode="register" :cycle="form.crop_cycle_id" :farm="farm" :sold-qty="form.sold_qty" :disabled="prep || busy" :disabled-reason="prep ? PREP_REGISTER_REASON : ''" :server-error="lotError" :reload-key="lotReload" @state="lot = $event" @touch="lotError = ''" />

      <p v-if="prep" class="sl-reason">{{ PREP_REGISTER_REASON }}</p>
      <ClosedAwareBanner v-if="banner" :text="banner" />
      <div class="sl-actions sl-actions--end">
        <BaseButton weight="outline" to="/sales">취소하고 돌아가기</BaseButton>
        <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="blocked" :aria-busy="busy ? 'true' : undefined">판매 등록</button>
      </div>
    </form>
  </div>
</template>
