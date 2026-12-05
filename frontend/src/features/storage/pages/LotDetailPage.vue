<script setup lang="ts">
// @trace FR-STORE-02 FR-AUTH-04 FR-AUTH-25
// SCR-STORE-02 로트 상세·재고 사건·이동 (PC, /storage/lots/:lotId[?cycle=]). Spec: screen design Extended v1.15 + API Extended v1.10 section 5. Summary: the lot with the balance and the
// pending disposal quantity of the SERVER (the page never adds events up, ADR-0003), the pending quantity apart ("승인 전이라 잔량에 포함되지 않습니다"). History: the six event types
// (입고 · 출고 · 감모 · 폐기 · 이동 · 조정) with the effect on the balance, the approval state of a disposal and its evidence photos, the related sale. An event is IMMUTABLE: a row has
// no edit and no delete; a wrong event is corrected by an ADJUSTMENT of the opposite quantity ("상쇄 조정 등록", ADR-0054 extension). Forms: 재고 사건 등록 (입고 · 감모 · 조정, reason
// required, an adjustment may be negative; the API takes no OUTBOUND (a sale) and no DISPOSAL (the mobile screen)) and 이동 등록 (another live lot of the SAME cycle, reason required).
// A stock shortage / other-cycle target is the server's sentence next to its field. A field worker adjusts only lots they registered. ONLINE ONLY (ADR-0065): offline the saves are
// blocked with the reason and the input stays; after a dead network or a lost answer the retry first looks for the event the unanswered attempt may have stored.
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { useAccessStore } from '@/shell/access'
import { listLots, listTransactions, postTransaction, postTransfer } from '../api'
import EvidenceModal from '../components/EvidenceModal.vue'
import { describeError, describeLoadError } from '../errors'
import {
  APPROVAL_LABEL, EVENT_FIELDS, EVENT_KINDS, TRANSFER_FIELDS, TXN_LABEL, blankEventForm, blankTransferForm, effectOf, eventBody, formatQty, formatSigned, offsetBlock, offsetOf, parseQty, todayKst,
  transferBody, validateEvent, validateTransfer, type EventForm, type TransferForm,
} from '../rules'
import type { Lot, Txn } from '../types'
import '../storage.css'

const access = useAccessStore()
const route = useRoute()
const today = todayKst()
const lotId = computed(() => String(route.params.lotId))

const canWrite = computed(() => access.can('STORAGE_CREATE'))
const canApprove = computed(() => access.can('STORAGE_APPROVE'))
const canSales = computed(() => access.can('SALES_VIEW'))
const workerOnly = computed(() => access.activeRoles.length > 0 && access.activeRoles.every((r) => r === 'FIELD_WORKER'))
const meId = computed(() => access.me?.user.app_user_id ?? null)

const lot = ref<Lot | null>(null)
const siblings = ref<Lot[]>([])
const items = ref<Txn[]>([])
const balance = ref<number | null>(null)
const pending = ref<number | null>(null)
const loading = ref(true)
const loadError = ref('')
const status = ref('')
const banner = ref('')
const bannerNetwork = ref(false)
const closedMonth = ref('')
const online = ref(typeof navigator === 'undefined' ? true : navigator.onLine)
const photosFor = ref<Txn | null>(null)
const openerRef = ref<HTMLElement | null>(null)

const ev = reactive<EventForm>(blankEventForm(today))
const evSubmitted = ref(false)
const evServer = ref<Record<string, string>>({})
const evBusy = ref(false)
const tr = reactive<TransferForm>(blankTransferForm(today))
const trSubmitted = ref(false)
const trServer = ref<Record<string, string>>({})
const trBusy = ref(false)
const qtyRef = ref<HTMLInputElement | null>(null)
let lastAction: 'event' | 'transfer' | null = null
let known: Set<string> | null = null
let attempt: { kind: 'event' | 'transfer'; sent: boolean } = { kind: 'event', sent: false }

const offlineReason = '연결이 없어 저장할 수 없습니다. 입력한 내용은 그대로 유지됩니다. 연결되면 다시 저장해 주세요.'
const adjustBlock = '조정은 본인이 등록한 로트에만 기록할 수 있습니다.'
const ownLotOnly = computed(() => workerOnly.value && lot.value !== null && lot.value.created_by !== meId.value)
const cancelled = computed(() => lot.value?.cancelled === true)
const evErrors = computed(() => {
  const out: Record<string, string> = {}
  if (evSubmitted.value) Object.assign(out, validateEvent(ev, today))
  for (const [k, v] of Object.entries(evServer.value)) if (!out[k]) out[k] = v
  return out
})
const trErrors = computed(() => {
  const out: Record<string, string> = {}
  if (trSubmitted.value) Object.assign(out, validateTransfer(tr, today))
  for (const [k, v] of Object.entries(trServer.value)) if (!out[k]) out[k] = v
  return out
})
const targets = computed(() => siblings.value.filter((l) => lot.value && l.crop_cycle_id === lot.value.crop_cycle_id && l.storage_lot_id !== lot.value.storage_lot_id && !l.cancelled))
const backTo = computed(() => ({ path: '/storage', query: { cycle: lot.value?.crop_cycle_id ?? (typeof route.query.cycle === 'string' ? route.query.cycle : undefined) } }))

const typeLabel = (t: Txn) => TXN_LABEL[t.txn_type]
function qtyText(t: Txn): string {
  if (t.txn_type === 'DISPOSAL' && t.approval_status !== 'APPROVED') return `${formatQty(t.txn_qty)} (잔량 미반영)`
  return formatSigned(effectOf(t))
}
const approvalText = (t: Txn) => (t.txn_type === 'DISPOSAL' && t.approval_status ? APPROVAL_LABEL[t.approval_status] : '-')
function rowOffsetBlock(t: Txn): string {
  if (ownLotOnly.value) return adjustBlock
  return offsetBlock(t)
}
const salesLink = (t: Txn) => ({ path: '/sales', query: { crop_cycle_id: lot.value?.crop_cycle_id, sales_log_id: t.related_sales_log_id ?? undefined } }) // SCR-SALE-02 opens the sale when the cycle is named

async function load(): Promise<boolean> {
  if (!access.activeFarmId) return false
  try {
    const [h, all] = await Promise.all([listTransactions(lotId.value), listLots(access.activeFarmId)])
    const found = all.items.find((l) => l.storage_lot_id === lotId.value) ?? null
    if (!found) {
      loadError.value = describeLoadError({ status: 404 })
      return false
    }
    lot.value = found
    siblings.value = all.items
    items.value = h.items
    balance.value = h.balance_qty
    pending.value = h.pending_disposal_qty
    loadError.value = ''
    return true
  } catch (e) {
    loadError.value = describeLoadError(e)
    return false
  } finally {
    loading.value = false
  }
}

const setOnline = () => (online.value = true)
const setOffline = () => (online.value = false)
onMounted(async () => {
  window.addEventListener('online', setOnline)
  window.addEventListener('offline', setOffline)
  await load()
})
watch(lotId, async () => {
  if (!route.params.lotId) return // the route is being left
  lot.value = null
  items.value = []
  balance.value = null
  pending.value = null
  loading.value = true
  loadError.value = ''
  status.value = ''
  banner.value = ''
  closedMonth.value = ''
  bannerNetwork.value = false
  photosFor.value = null
  Object.assign(ev, blankEventForm(today))
  Object.assign(tr, blankTransferForm(today))
  evSubmitted.value = false
  trSubmitted.value = false
  evServer.value = {}
  trServer.value = {}
  attempt = { kind: 'event', sent: false }
  known = null
  await load()
})
onBeforeUnmount(() => {
  window.removeEventListener('online', setOnline)
  window.removeEventListener('offline', setOffline)
})

function begin(kind: 'event' | 'transfer') {
  status.value = ''
  banner.value = ''
  closedMonth.value = ''
  bannerNetwork.value = false
  lastAction = kind
  if (attempt.kind !== kind) attempt = { kind, sent: false }
  if (!known) known = new Set(items.value.map((t) => t.inventory_txn_id))
}
function fail(kind: 'event' | 'transfer', e: unknown, dateOf: string) {
  const v = describeError(e, [...(kind === 'event' ? EVENT_FIELDS : TRANSFER_FIELDS)], '저장')
  if (kind === 'event') evServer.value = v.fields
  else trServer.value = v.fields
  banner.value = v.banner
  if (v.closed) closedMonth.value = dateOf.slice(0, 7)
  bannerNetwork.value = v.network
  if (!v.network) attempt.sent = false
}
const sameEvent = (t: Txn): boolean =>
  !!known && !known.has(t.inventory_txn_id) && t.created_by === meId.value && t.txn_type === ev.txn_type && t.txn_qty === parseQty(ev.txn_qty) && t.txn_date === ev.txn_date && t.reason === ev.reason.trim()
const sameTransfer = (t: Txn): boolean =>
  !!known && !known.has(t.inventory_txn_id) && t.created_by === meId.value && t.txn_type === 'TRANSFER' && t.counterpart_storage_lot_id === tr.target_storage_lot_id && t.txn_qty === -(parseQty(tr.txn_qty) ?? 0) && t.txn_date === tr.txn_date && t.reason === tr.reason.trim()

async function submitEvent() {
  if (evBusy.value || trBusy.value || !online.value) return
  begin('event')
  evSubmitted.value = true
  if (Object.keys(validateEvent(ev, today)).length > 0) return
  evBusy.value = true
  try {
    if (attempt.sent && known) {
      const fresh = await listTransactions(lotId.value)
      if (fresh.items.some(sameEvent)) return await doneEvent()
    }
    attempt.sent = true
    await postTransaction(lotId.value, eventBody(ev))
    await doneEvent()
  } catch (e) {
    fail('event', e, ev.txn_date)
  } finally {
    evBusy.value = false
  }
}
async function doneEvent() {
  status.value = '재고 사건을 기록했습니다.'
  ev.txn_qty = ''
  ev.reason = ''
  evSubmitted.value = false
  evServer.value = {}
  attempt = { kind: 'event', sent: false }
  known = null
  await load()
}
async function submitTransfer() {
  if (evBusy.value || trBusy.value || !online.value) return
  begin('transfer')
  trSubmitted.value = true
  if (Object.keys(validateTransfer(tr, today)).length > 0) return
  trBusy.value = true
  try {
    if (attempt.sent && known) {
      const fresh = await listTransactions(lotId.value)
      if (fresh.items.some(sameTransfer)) return await doneTransfer()
    }
    attempt.sent = true
    await postTransfer(lotId.value, transferBody(tr))
    await doneTransfer()
  } catch (e) {
    fail('transfer', e, tr.txn_date)
  } finally {
    trBusy.value = false
  }
}
async function doneTransfer() {
  status.value = '이동을 기록했습니다.'
  tr.txn_qty = ''
  tr.reason = ''
  trSubmitted.value = false
  trServer.value = {}
  attempt = { kind: 'transfer', sent: false }
  known = null
  await load()
}
function retry() {
  if (lastAction === 'transfer') void submitTransfer()
  else void submitEvent()
}

async function offset(t: Txn) {
  const o = offsetOf(t)
  if (!o) return
  ev.txn_type = 'ADJUSTMENT'
  ev.txn_qty = String(o.qty)
  ev.reason = ''
  evServer.value = {}
  evSubmitted.value = false
  await nextTick()
  qtyRef.value?.focus()
  qtyRef.value?.scrollIntoView?.({ block: 'center' })
}
function openPhotos(t: Txn, e: Event) {
  openerRef.value = e.currentTarget as HTMLElement
  photosFor.value = t
}
function closePhotos() {
  photosFor.value = null
  openerRef.value?.focus()
}
const describedBy = (errors: Record<string, string>, k: string, id: string) => (errors[k] ? id : undefined)
</script>

<template>
  <div class="st-page">
    <h1>로트 상세·재고 사건</h1>
    <RouterLink class="btn btn--outline btn--neutral btn--md" :to="backTo">저장 로트 목록</RouterLink>
    <p v-if="loading" class="st-empty" aria-busy="true">불러오는 중입니다.</p>
    <BaseBanner v-else-if="loadError" tone="danger">{{ loadError }}</BaseBanner>
    <template v-else-if="lot">
      <p v-if="status" class="st-status" role="status">{{ status }}</p>
      <ClosedAwareBanner v-if="banner" :text="banner" :month="closedMonth || undefined" :crop-cycle-id="closedMonth ? lot.crop_cycle_id : undefined">
        <BaseButton v-if="bannerNetwork" weight="outline" :disabled="evBusy || trBusy || !online" @click="retry">다시 시도</BaseButton>
      </ClosedAwareBanner>

      <section class="st-section" aria-label="로트 요약">
        <h2>{{ lot.lot_code }}</h2>
        <dl class="st-dl">
          <dt>로트코드</dt>
          <dd>{{ lot.lot_code }}</dd>
          <dt>위치</dt>
          <dd>{{ lot.location ?? '-' }}</dd>
          <dt>작형</dt>
          <dd>{{ lot.crop_cycle_id }}</dd>
          <dt>입고일</dt>
          <dd>{{ lot.stored_at }}</dd>
          <dt>입고량</dt>
          <dd>{{ formatQty(lot.initial_qty) }}kg</dd>
          <dt>잔량</dt>
          <dd>{{ balance === null ? '-' : `${formatQty(balance)}kg` }}</dd>
          <dt>승인 대기 폐기량</dt>
          <dd>{{ pending === null ? '-' : `${formatQty(pending)}kg` }} <span class="st-sub">승인 전이라 잔량에 포함되지 않습니다</span></dd>
        </dl>
      </section>

      <section class="st-section" aria-label="재고 사건 이력">
        <h2>재고 사건 이력</h2>
        <p v-if="items.length === 0" class="st-empty">기록된 재고 사건이 없습니다.</p>
        <div v-else class="st-scroll" tabindex="0" role="group" aria-label="재고 사건 이력 표(가로 스크롤)">
          <table class="st-table">
            <thead>
              <tr>
                <th scope="col">유형</th>
                <th scope="col" class="num">수량(kg)</th>
                <th scope="col">일자</th>
                <th scope="col">사유</th>
                <th scope="col">승인 상태</th>
                <th scope="col">관련 판매건</th>
                <th scope="col">증빙</th>
                <th scope="col">작업</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="t in items" :key="t.inventory_txn_id">
                <td>{{ typeLabel(t) }}</td>
                <td class="num">{{ qtyText(t) }}</td>
                <td>{{ t.txn_date }}</td>
                <td>{{ t.reason ?? '-' }}</td>
                <td>{{ approvalText(t) }}</td>
                <td>
                  <template v-if="t.related_sales_log_id">
                    <RouterLink v-if="canSales" :to="salesLink(t)">판매건 보기</RouterLink>
                    <span v-else>판매건 있음</span>
                  </template>
                  <template v-else>-</template>
                </td>
                <td>
                  <template v-if="t.txn_type === 'DISPOSAL'">
                    {{ t.evidence_photos.length }}장
                    <BaseButton weight="outline" size="sm" @click="openPhotos(t, $event)">사진 보기</BaseButton>
                  </template>
                  <template v-else>-</template>
                </td>
                <td>
                  <div class="st-rowactions">
                    <BaseButton v-if="canWrite" weight="outline" size="sm" :disabled="!!rowOffsetBlock(t) || cancelled" :title="rowOffsetBlock(t) || (cancelled ? '취소된 로트에는 기록할 수 없습니다.' : undefined)" @click="offset(t)">상쇄 조정 등록</BaseButton>
                    <RouterLink v-if="canApprove && t.txn_type === 'DISPOSAL' && t.approval_status === 'PENDING'" class="btn btn--outline btn--neutral btn--sm" :to="{ path: '/storage/disposals', query: { lot: lot.storage_lot_id, txn: t.inventory_txn_id } }">폐기 승인 열기</RouterLink>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <form v-if="canWrite" class="st-form" aria-label="재고 사건 등록" novalidate @submit.prevent="submitEvent">
        <h2>사건 등록</h2>
        <p class="st-hint">입고·감모·조정을 기록합니다. 출고는 판매 배분으로, 폐기는 폐기 등록(모바일) 화면에서 기록합니다. 기록한 사건은 수정·삭제할 수 없고 조정 사건으로만 바로잡습니다.</p>
        <fieldset class="st-fieldset" :aria-describedby="evErrors.txn_type ? 'ste-type-error' : undefined">
          <legend class="form-label form-label--required">사건 유형</legend>
          <div class="st-radios">
            <label v-for="k in EVENT_KINDS" :key="k.value" class="st-radio">
              <input v-model="ev.txn_type" type="radio" name="st-ev-type" :value="k.value" :disabled="cancelled || (k.value === 'ADJUSTMENT' && ownLotOnly)" />
              {{ k.label }}
            </label>
          </div>
          <p v-if="ownLotOnly" class="st-hint">{{ adjustBlock }}</p>
          <p v-if="evErrors.txn_type" id="ste-type-error" class="form-error-msg">{{ evErrors.txn_type }}</p>
        </fieldset>
        <div class="st-fields">
          <div class="form-field">
            <label class="form-label form-label--required" for="ste-qty">수량(kg)</label>
            <input id="ste-qty" ref="qtyRef" v-model="ev.txn_qty" class="form-control" :class="{ 'is-error': !!evErrors.txn_qty }" type="text" inputmode="decimal" autocomplete="off" :disabled="cancelled" aria-required="true" :aria-invalid="evErrors.txn_qty ? 'true' : undefined" :aria-describedby="describedBy(evErrors, 'txn_qty', 'ste-qty-error')" @input="delete evServer.txn_qty" />
            <p v-if="evErrors.txn_qty" id="ste-qty-error" class="form-error-msg">{{ evErrors.txn_qty }}</p>
          </div>
          <div class="form-field">
            <label class="form-label form-label--required" for="ste-date">일자</label>
            <input id="ste-date" v-model="ev.txn_date" class="form-control" type="date" :max="today" :disabled="cancelled" aria-required="true" :aria-invalid="evErrors.txn_date ? 'true' : undefined" :aria-describedby="describedBy(evErrors, 'txn_date', 'ste-date-error')" />
            <p v-if="evErrors.txn_date" id="ste-date-error" class="form-error-msg">{{ evErrors.txn_date }}</p>
          </div>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="ste-reason">사유</label>
          <textarea id="ste-reason" v-model="ev.reason" class="form-control" :class="{ 'is-error': !!evErrors.reason }" rows="2" :disabled="cancelled" aria-required="true" :aria-invalid="evErrors.reason ? 'true' : undefined" :aria-describedby="describedBy(evErrors, 'reason', 'ste-reason-error')" />
          <p v-if="evErrors.reason" id="ste-reason-error" class="form-error-msg">{{ evErrors.reason }}</p>
        </div>
        <p v-if="cancelled" id="ste-cancelled" class="st-hint">취소된 로트에는 사건을 기록할 수 없습니다.</p>
        <p v-if="!online" id="ste-offline" class="st-hint" role="status">{{ offlineReason }}</p>
        <div class="st-actions st-actions--end">
          <BaseButton type="submit" :disabled="cancelled || evBusy || trBusy || !online" :loading="evBusy" :aria-describedby="!online ? 'ste-offline' : undefined">사건 등록</BaseButton>
        </div>
      </form>

      <form v-if="canWrite" class="st-form" aria-label="이동 등록" novalidate @submit.prevent="submitTransfer">
        <h2>이동 등록</h2>
        <p class="st-hint">같은 작형의 다른 로트로만 이동할 수 있습니다. 출발(−)·도착(+) 두 건이 함께 기록됩니다.</p>
        <div class="st-fields">
          <div class="form-field">
            <label class="form-label form-label--required" for="stt-target">도착 로트</label>
            <select id="stt-target" v-model="tr.target_storage_lot_id" class="form-control" :disabled="cancelled" aria-required="true" :aria-invalid="trErrors.target_storage_lot_id ? 'true' : undefined" :aria-describedby="describedBy(trErrors, 'target_storage_lot_id', 'stt-target-error')" @change="delete trServer.target_storage_lot_id">
              <option value="">도착 로트 선택</option>
              <option v-for="l in targets" :key="l.storage_lot_id" :value="l.storage_lot_id">{{ l.lot_code }} · 잔량 {{ formatQty(l.balance_qty) }}kg</option>
            </select>
            <p v-if="trErrors.target_storage_lot_id" id="stt-target-error" class="form-error-msg">{{ trErrors.target_storage_lot_id }}</p>
          </div>
          <div class="form-field">
            <label class="form-label form-label--required" for="stt-qty">이동 수량(kg)</label>
            <input id="stt-qty" v-model="tr.txn_qty" class="form-control" :class="{ 'is-error': !!trErrors.txn_qty }" type="text" inputmode="decimal" autocomplete="off" :disabled="cancelled" aria-required="true" :aria-invalid="trErrors.txn_qty ? 'true' : undefined" :aria-describedby="describedBy(trErrors, 'txn_qty', 'stt-qty-error')" @input="delete trServer.txn_qty" />
            <p v-if="trErrors.txn_qty" id="stt-qty-error" class="form-error-msg">{{ trErrors.txn_qty }}</p>
          </div>
          <div class="form-field">
            <label class="form-label form-label--required" for="stt-date">이동일</label>
            <input id="stt-date" v-model="tr.txn_date" class="form-control" type="date" :max="today" :disabled="cancelled" aria-required="true" :aria-invalid="trErrors.txn_date ? 'true' : undefined" :aria-describedby="describedBy(trErrors, 'txn_date', 'stt-date-error')" />
            <p v-if="trErrors.txn_date" id="stt-date-error" class="form-error-msg">{{ trErrors.txn_date }}</p>
          </div>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="stt-reason">이동 사유</label>
          <textarea id="stt-reason" v-model="tr.reason" class="form-control" :class="{ 'is-error': !!trErrors.reason }" rows="2" :disabled="cancelled" aria-required="true" :aria-invalid="trErrors.reason ? 'true' : undefined" :aria-describedby="describedBy(trErrors, 'reason', 'stt-reason-error')" />
          <p v-if="trErrors.reason" id="stt-reason-error" class="form-error-msg">{{ trErrors.reason }}</p>
        </div>
        <p v-if="!online" id="stt-offline" class="st-hint" role="status">{{ offlineReason }}</p>
        <div class="st-actions st-actions--end">
          <BaseButton type="submit" :disabled="cancelled || evBusy || trBusy || !online" :loading="trBusy" :aria-describedby="!online ? 'stt-offline' : undefined">이동 등록</BaseButton>
        </div>
      </form>

      <EvidenceModal v-if="photosFor" :lot-id="lot.storage_lot_id" :txn-id="photosFor.inventory_txn_id" :can-edit="false" blocked-reason="" :month="photosFor.txn_date.slice(0, 7)" @close="closePhotos" />
    </template>
  </div>
</template>
