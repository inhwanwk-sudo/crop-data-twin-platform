<script setup lang="ts">
// @trace FR-STORE-04 FR-AUTH-04 FR-AUTH-06
// SCR-STORE-03 폐기 승인 (PC, /storage/disposals[?lot=&txn=]). Spec: screen design Extended v1.15 + API Extended v1.10 section 5 (GET /approvals/pending?type=STORAGE_DISPOSAL, POST
// /inventory-txns/{id}/approve | reject). Left: the pending disposals of the accounts where the user holds STORAGE_APPROVE (the server leaves his OWN requests out, ADR-0056); right: the
// detail with the evidence photos. There is NO create button (the request is the mobile screen SCR-STORE-M-01). 승인 and 반려 are IdempotentRoute calls: ONE Idempotency-Key per user
// intent, reused by every retry of the same intent while the outcome is unknown (a refused attempt, any 4xx, ends the intent), the button is disabled while the call runs (a double
// click is one request). Blocked with the reason, never hidden: the requester's own disposal ("본인 등록 건은 승인할 수 없습니다", ADR-0056), a preparation account (FR-AUTH-06), a quantity
// above the balance (approval only: the shortage is shown and the rejection is offered, HG-14; a 409 at the server shows the missing quantity). A closed month = 409 with the reopen
// guidance. The approval item carries no lot id, quantity, reason or photo, so the page reads them from the lots and their events (GET /storage-lots, GET .../transactions) once the
// list is there. A deep link ?lot=&txn= opens one disposal even when it is not in the list (the own request, for instance). PC only; no offline.
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import BaseButton from '@/components/BaseButton.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { useAccessStore } from '@/shell/access'
import { approveDisposal, listLots, listPending, listTransactions, photoBlob, rejectDisposal } from '../api'
import EvidenceModal from '../components/EvidenceModal.vue'
import { describeError } from '../errors'
import { createIntent } from '../intent'
import { approveBlock, formatQty, rejectBlock, validateReason, MAX_PHOTOS } from '../rules'
import type { Lot, PendingItem, Txn } from '../types'
import '../storage.css'

interface Resolved {
  lot: Lot
  txn: Txn
  balance: number
  pending: number
}

const access = useAccessStore()
const route = useRoute()
const meId = computed(() => access.me?.user.app_user_id ?? null)
const canAdd = computed(() => access.can('STORAGE_CREATE'))
const workerOnly = computed(() => access.activeRoles.length > 0 && access.activeRoles.every((r) => r === 'FIELD_WORKER'))

const items = ref<PendingItem[]>([])
const direct = ref<PendingItem | null>(null)
const resolved = reactive<Record<string, Resolved>>({})
const loaded = ref(false)
const loading = ref(false)
const selectedId = ref('')
const mode = ref<'none' | 'reject'>('none')
const reason = ref('')
const reasonError = ref('')
const status = ref('')
const statusLink = ref('')
const banner = ref('')
const bannerNetwork = ref(false)
const bannerRead = ref(false)
const closedMonth = ref('')
const busy = ref(false)
const photosOpen = ref(false)
const openerRef = ref<HTMLElement | null>(null)
const urls = reactive<Record<string, string>>({})
const broken = reactive<Record<string, boolean>>({})
const notFound = ref('')
const intent = createIntent()
let lastDecision: 'approve' | 'reject' | null = null
let alive = true

const rows = computed(() => items.value)
const selected = computed<PendingItem | null>(() => items.value.find((i) => i.target_id === selectedId.value) ?? (direct.value && direct.value.target_id === selectedId.value ? direct.value : null))
const info = computed<Resolved | null>(() => (selected.value ? resolved[selected.value.target_id] ?? null : null))
const qtyOf = (i: PendingItem) => resolved[i.target_id]?.txn.txn_qty ?? i.qty
const lotName = (i: PendingItem) => resolved[i.target_id]?.lot.lot_code ?? (i.lot_code || '로트')
const requesterText = (i: PendingItem) => (i.requested_by !== null && i.requested_by === meId.value ? '본인' : '다른 사용자')
const dateText = (i: PendingItem) => (i.requested_at ? i.requested_at.slice(0, 10) : '-')
const decideInput = (i: PendingItem) => ({ requestedBy: i.requested_by, meId: meId.value, prep: access.isPrepAccount, balance: resolved[i.target_id]?.balance ?? null, qty: qtyOf(i) })
const approveReason = computed(() => (selected.value ? approveBlock(decideInput(selected.value)) : ''))
const rejectReason = computed(() => (selected.value ? rejectBlock(decideInput(selected.value)) : ''))
const photoBlock = computed(() => {
  const r = info.value
  if (!r) return '증빙 정보를 불러오는 중입니다.'
  if (r.txn.approval_status !== 'PENDING') return '승인 대기 건에만 사진을 추가할 수 있습니다.'
  if (workerOnly.value && r.txn.created_by !== meId.value) return '본인이 등록한 폐기에만 사진을 추가할 수 있습니다.'
  return ''
})
const photoCount = (i: PendingItem) => (resolved[i.target_id] ? `${resolved[i.target_id].txn.evidence_photos.length}장` : '-')

async function loadImages(r: Resolved) {
  for (const p of r.txn.evidence_photos) {
    if (p.file_id in urls || p.file_id in broken) continue
    try {
      const blob = await photoBlob(p.file_id)
      if (alive) urls[p.file_id] = URL.createObjectURL(blob)
    } catch {
      if (alive) broken[p.file_id] = true
    }
  }
}

/** Lot and event of every pending item: the lots of each cycle with a pending quantity, then their events. */
async function resolveAll(list: PendingItem[]) {
  const farm = access.activeFarmId
  if (!farm || list.length === 0) return
  const wanted = new Set(list.map((i) => i.target_id))
  const cycles = [...new Set(list.map((i) => i.crop_cycle_id).filter((c) => c !== ''))]
  for (const c of cycles) {
    try {
      const lots = await listLots(farm, c)
      for (const lot of lots.items) {
        if (lot.cancelled || lot.pending_disposal_qty <= 0) continue
        const h = await listTransactions(lot.storage_lot_id)
        for (const t of h.items) if (wanted.has(t.inventory_txn_id)) resolved[t.inventory_txn_id] = { lot, txn: t, balance: h.balance_qty, pending: h.pending_disposal_qty }
      }
    } catch {
      /* the list stays usable with what the title says; the detail shows what it could read */
    }
  }
}

async function openDirect(lotId: string, txnId: string) {
  const farm = access.activeFarmId
  if (!farm) return
  try {
    const all = await listLots(farm)
    const lot = all.items.find((l) => l.storage_lot_id === lotId)
    if (!lot) {
      notFound.value = '대기 중인 폐기 건을 찾지 못했습니다.'
      return
    }
    const h = await listTransactions(lotId)
    const t = h.items.find((x) => x.inventory_txn_id === txnId)
    if (!t || t.txn_type !== 'DISPOSAL' || t.approval_status !== 'PENDING') {
      notFound.value = '대기 중인 폐기 건을 찾지 못했습니다. 이미 처리되었을 수 있습니다.'
      return
    }
    direct.value = { target_id: t.inventory_txn_id, title: '', lot_code: lot.lot_code, qty: t.txn_qty, crop_cycle_id: lot.crop_cycle_id, requested_at: t.created_at, requested_by: t.created_by }
    resolved[t.inventory_txn_id] = { lot, txn: t, balance: h.balance_qty, pending: h.pending_disposal_qty }
    selectedId.value = t.inventory_txn_id
    void loadImages(resolved[t.inventory_txn_id])
  } catch (e) {
    const v = describeError(e, [], '조회')
    banner.value = v.banner
    bannerRead.value = true
  }
}

async function load(keepSelection = true, keepBanner = false) {
  if (!access.activeFarmId) return
  loading.value = true
  if (!keepBanner) {
    banner.value = ''
    bannerRead.value = false
    bannerNetwork.value = false
    closedMonth.value = ''
  }
  try {
    const list = await listPending(access.activeFarmId)
    items.value = list
    loaded.value = true
    if (!keepSelection || (selectedId.value && !list.some((i) => i.target_id === selectedId.value) && direct.value?.target_id !== selectedId.value)) closePanel(true)
    await resolveAll(list)
    const cur = selected.value
    if (cur && resolved[cur.target_id]) void loadImages(resolved[cur.target_id])
  } catch (e) {
    const v = describeError(e, [], '조회')
    banner.value = v.banner
    bannerRead.value = true
    bannerNetwork.value = v.network
  } finally {
    loading.value = false
  }
}

function closePanel(clear = false) {
  mode.value = 'none'
  reason.value = ''
  reasonError.value = ''
  if (clear) selectedId.value = ''
}
function open(i: PendingItem) {
  closePanel()
  selectedId.value = i.target_id
  banner.value = ''
  closedMonth.value = ''
  status.value = ''
  statusLink.value = ''
  const r = resolved[i.target_id]
  if (r) void loadImages(r)
}

async function reread(keepBanner = false) {
  const cur = selected.value
  await load(true, keepBanner)
  if (cur && resolved[cur.target_id]) return
  // the selected one may be a direct link: refresh its lot figures
  if (direct.value && direct.value.target_id === selectedId.value) await openDirect(resolved[selectedId.value]?.lot.storage_lot_id ?? '', selectedId.value)
}

async function decide(kind: 'approve' | 'reject') {
  const cur = selected.value
  if (!cur || busy.value) return
  banner.value = ''
  closedMonth.value = ''
  bannerNetwork.value = false
  bannerRead.value = false
  status.value = ''
  statusLink.value = ''
  reasonError.value = ''
  if (kind === 'approve' && approveReason.value) return
  if (kind === 'reject') {
    if (rejectReason.value) return
    const r = validateReason(reason.value, '반려 사유')
    if (r) {
      reasonError.value = r
      return
    }
  }
  lastDecision = kind
  busy.value = true
  const fp = `${kind}:${cur.target_id}:${kind === 'reject' ? reason.value.trim() : ''}`
  const key = intent.keyFor(fp)
  const qty = qtyOf(cur)
  try {
    if (kind === 'approve') await approveDisposal(cur.target_id, key)
    else await rejectDisposal(cur.target_id, reason.value.trim(), key)
    intent.settle('ok')
    status.value = kind === 'approve' ? `폐기를 승인했습니다. 재고가 ${qty == null ? '' : formatQty(qty) + 'kg '}줄었습니다.` : '폐기를 반려했습니다. 재고는 줄지 않았습니다.'
    if (kind === 'approve') statusLink.value = cur.crop_cycle_id
    items.value = items.value.filter((i) => i.target_id !== cur.target_id)
    if (direct.value?.target_id === cur.target_id) direct.value = null
    closePanel(true)
    void load()
  } catch (e) {
    intent.settle(intent.outcomeOf(e as { status?: number }))
    const v = describeError(e, ['reason', 'txn_qty'], kind === 'approve' ? '승인' : '반려')
    banner.value = v.banner || Object.values(v.fields).join(' ')
    if (v.fields.reason) reasonError.value = v.fields.reason
    if (v.closed) closedMonth.value = (resolved[cur.target_id]?.txn.txn_date ?? '').slice(0, 7)
    bannerNetwork.value = v.network
    if (v.refresh) await reread(true) // the stale data is read again, the sentence of the refusal stays
  } finally {
    busy.value = false
  }
}
function retry() {
  if (lastDecision) void decide(lastDecision)
}
function startReject() {
  reason.value = ''
  reasonError.value = ''
  mode.value = 'reject'
}

function openPhotos(ev: Event) {
  openerRef.value = ev.currentTarget as HTMLElement
  photosOpen.value = true
}
function closePhotos() {
  photosOpen.value = false
  openerRef.value?.focus()
  const r = selected.value ? resolved[selected.value.target_id] : null
  if (r) void refreshOne(r)
}
async function refreshOne(r: Resolved) {
  try {
    const h = await listTransactions(r.lot.storage_lot_id)
    const t = h.items.find((x) => x.inventory_txn_id === r.txn.inventory_txn_id)
    if (t) {
      resolved[t.inventory_txn_id] = { lot: r.lot, txn: t, balance: h.balance_qty, pending: h.pending_disposal_qty }
      void loadImages(resolved[t.inventory_txn_id])
    }
  } catch {
    /* the modal already showed the answer; the panel keeps its last state */
  }
}

onMounted(async () => {
  await load(false)
  const lot = typeof route.query.lot === 'string' ? route.query.lot : ''
  const txn = typeof route.query.txn === 'string' ? route.query.txn : ''
  if (lot && txn) {
    const inList = items.value.find((i) => i.target_id === txn)
    if (inList) open(inList)
    else await openDirect(lot, txn)
  }
})
onBeforeUnmount(() => {
  alive = false
  for (const u of Object.values(urls)) URL.revokeObjectURL(u)
})
</script>

<template>
  <div class="st-page">
    <h1>폐기 승인</h1>
    <p class="st-lead">승인 대기 중인 폐기 건을 증빙 사진과 함께 확인하고 승인·반려합니다. 승인하는 시점에 재고가 줄어듭니다. 폐기 요청은 모바일 화면에서 합니다.</p>
    <div class="st-actions">
      <BaseButton weight="outline" :loading="loading" @click="reread()">다시 조회</BaseButton>
      <RouterLink class="btn btn--outline btn--neutral btn--md" to="/storage">저장 로트 목록</RouterLink>
    </div>
    <div v-if="status" class="st-status" role="status">
      {{ status }}
      <RouterLink v-if="statusLink" :to="{ path: '/storage', query: { cycle: statusLink } }">저장 로트 화면에서 잔량·손실 현황 보기</RouterLink>
    </div>
    <ClosedAwareBanner v-if="banner" :text="banner" :month="closedMonth || undefined" :crop-cycle-id="closedMonth && selected ? selected.crop_cycle_id : undefined">
      <BaseButton v-if="bannerNetwork && !bannerRead" weight="outline" :disabled="busy" @click="retry">다시 시도</BaseButton>
    </ClosedAwareBanner>
    <p v-if="notFound" class="st-hint" role="note">{{ notFound }}</p>

    <p v-if="loading && !loaded" class="st-empty" aria-busy="true">불러오는 중입니다.</p>
    <div v-if="loaded || direct" class="st-split">
      <section class="st-section" aria-label="폐기 승인 대기">
        <h2>승인 대기</h2>
        <p v-if="rows.length === 0" class="st-empty">승인 대기 중인 폐기 건이 없습니다.</p>
        <div v-else class="st-scroll" tabindex="0" role="group" aria-label="승인 대기 표(가로 스크롤)">
          <table class="st-table">
            <thead>
              <tr>
                <th scope="col">로트</th>
                <th scope="col" class="num">수량(kg)</th>
                <th scope="col">사유</th>
                <th scope="col" class="num">사진</th>
                <th scope="col">등록자</th>
                <th scope="col">등록일</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="i in rows" :key="i.target_id" :class="{ 'is-selected': i.target_id === selectedId }">
                <td><button type="button" class="st-rowbtn" :aria-pressed="i.target_id === selectedId ? 'true' : 'false'" @click="open(i)">{{ lotName(i) }}</button></td>
                <td class="num">{{ qtyOf(i) == null ? '-' : formatQty(qtyOf(i) ?? 0) }}</td>
                <td>{{ resolved[i.target_id] ? (resolved[i.target_id].txn.reason ?? '-') : '불러오는 중' }}</td>
                <td class="num">{{ photoCount(i) }}</td>
                <td>{{ requesterText(i) }}</td>
                <td>{{ dateText(i) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section v-if="selected" class="st-section" aria-label="폐기 승인 상세">
        <h2>{{ lotName(selected) }} · {{ qtyOf(selected) == null ? '-' : formatQty(qtyOf(selected) ?? 0) }}kg</h2>
        <dl class="st-dl">
          <dt>로트</dt>
          <dd>{{ lotName(selected) }}</dd>
          <dt>작형</dt>
          <dd>{{ selected.crop_cycle_id || '-' }}</dd>
          <dt>폐기수량</dt>
          <dd>{{ qtyOf(selected) == null ? '-' : `${formatQty(qtyOf(selected) ?? 0)}kg` }}</dd>
          <dt>폐기일</dt>
          <dd>{{ info?.txn.txn_date ?? '-' }}</dd>
          <dt>사유</dt>
          <dd>{{ info ? (info.txn.reason ?? '-') : '불러오는 중' }}</dd>
          <dt>등록자</dt>
          <dd>{{ requesterText(selected) }}</dd>
          <dt>등록일</dt>
          <dd>{{ dateText(selected) }}</dd>
          <dt>현재 잔량</dt>
          <dd>{{ info ? `${formatQty(info.balance)}kg` : '-' }}</dd>
          <dt>승인 대기 폐기량</dt>
          <dd>{{ info ? `${formatQty(info.pending)}kg` : '-' }} <span class="st-sub">승인 전이라 잔량에 포함되지 않습니다</span></dd>
          <dt>증빙사진</dt>
          <dd>증빙사진 {{ info ? info.txn.evidence_photos.length : 0 }}/{{ MAX_PHOTOS }}장</dd>
        </dl>
        <ul v-if="info && info.txn.evidence_photos.length > 0" class="st-photos" aria-label="증빙사진">
          <li v-for="(p, n) in info.txn.evidence_photos" :key="p.file_id">
            <img v-if="urls[p.file_id]" :src="urls[p.file_id]" :alt="`증빙사진 ${n + 1}`" />
            <span v-else class="st-thumb" role="img" :aria-label="`증빙사진 ${n + 1}${broken[p.file_id] ? ' (불러오지 못함)' : ' (불러오는 중)'}`" />
            <span class="st-badge">{{ p.upload_channel === 'PC' ? 'PC' : '모바일' }}</span>
          </li>
        </ul>

        <p v-if="!info" class="st-hint">로트 정보를 불러오는 중입니다. 불러오지 못하면 다시 조회해 주세요.</p>
        <p v-else-if="approveReason" id="st-approve-reason" class="st-hint">{{ approveReason }}</p>
        <p v-else-if="rejectReason" id="st-reject-reason" class="st-hint">{{ rejectReason }}</p>
        <div class="st-actions">
          <BaseButton :disabled="!!approveReason || busy || !info" :loading="busy && mode === 'none'" :aria-describedby="approveReason ? 'st-approve-reason' : undefined" @click="decide('approve')">승인</BaseButton>
          <BaseButton weight="outline" :disabled="!!rejectReason || busy || mode === 'reject'" :aria-describedby="rejectReason ? 'st-reject-reason' : undefined" @click="startReject">반려</BaseButton>
          <BaseButton weight="outline" @click="openPhotos">사진 보기·추가</BaseButton>
        </div>

        <form v-if="mode === 'reject'" class="st-form" aria-label="폐기 반려" novalidate @submit.prevent="decide('reject')">
          <p class="st-hint">반려하면 재고는 줄지 않고 요청자는 사유를 확인할 수 있습니다. 반려 사유는 이력에 남습니다.</p>
          <div class="form-field">
            <label class="form-label form-label--required" for="stj-reason">반려 사유</label>
            <textarea id="stj-reason" v-model="reason" class="form-control" :class="{ 'is-error': !!reasonError }" rows="2" aria-required="true" :aria-invalid="reasonError ? 'true' : undefined" :aria-describedby="reasonError ? 'stj-reason-error' : undefined" @input="reasonError = ''" />
            <p v-if="reasonError" id="stj-reason-error" class="form-error-msg">{{ reasonError }}</p>
          </div>
          <div class="st-actions st-actions--end">
            <BaseButton weight="outline" @click="closePanel()">닫기</BaseButton>
            <BaseButton type="submit" :disabled="busy">반려 확정</BaseButton>
          </div>
        </form>
      </section>
    </div>

    <EvidenceModal
      v-if="photosOpen && selected && info"
      :lot-id="info.lot.storage_lot_id"
      :txn-id="selected.target_id"
      :can-edit="canAdd"
      :blocked-reason="photoBlock"
      :month="info.txn.txn_date.slice(0, 7)"
      @close="closePhotos"
    />
  </div>
</template>
