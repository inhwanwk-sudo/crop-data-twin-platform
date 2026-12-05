<script setup lang="ts">
// @trace FR-SETTLE-01 FR-SETTLE-04 FR-SETTLE-05 FR-SETTLE-03
// SCR-SETTLE-01 정산 확정 (PC, DOM-17). Spec: screen design Core v1.33 + API Core v1.26 section 12/18 + ADR-0179. 좌 목록 · 우 상세 패널 (ADR-0115), no row buttons and
// no create button (approval list screen): the list is the confirmed sales that wait for their settlement (GET /approvals/pending?type=SETTLEMENT_CONFIRM, the
// caller's own sale confirmations are left out by the server, BMD-0017) plus the settlements of the account from the server (GET /farm-businesses/{id}/settlements:
// the status and crop cycle filters are the server's; cancelled rows only when the status filter asks for them). Every amount on screen is the server's; the detail
// of a row is read from GET /settlements/{id} when it is opened. 정산 확정 and 정산 취소 live in the detail panel. Needs SETTLEMENT_VIEW (the route guard keeps the
// screen closed otherwise and nothing is requested); the server judges every action. A preparation account (/auth/me business_type) gets the buttons disabled
// with the reason up front. Before a cycle is picked only the account is shown (ADR-0062).
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { getPending, getSettlement, listCycles, listSettlements } from '../api'
import { takeFlash } from '../flash'
import { PREP_LIST, filterRows, formatNumber, listItemTitle, statusLabel } from '../rules'
import type { CycleOption, PendingItem, Settlement, SettlementListItem, SettlementView } from '../types'
import PendingPanel from '../components/PendingPanel.vue'
import SettledPanel from '../components/SettledPanel.vue'
import '../settlement.css'

interface Row {
  key: string
  kind: 'pending' | 'settled'
  id: string
  cycle: string
  title: string
  salesAmount: number | null
  settlementAmount: number | null
  status: string
}

const access = useAccessStore()
const route = useRoute()
const farm = computed(() => access.activeFarmId ?? '')
const perms = computed(() => ({ confirm: access.can('SETTLEMENT_CONFIRM'), cancel: access.can('SETTLEMENT_CANCEL'), create: access.can('SETTLEMENT_CREATE') }))
const me = computed(() => access.me?.user.app_user_id ?? null)
const prep = computed(() => access.isPrepAccount)

const cycles = ref<CycleOption[]>([])
const filter = reactive({ cycle: '', status: '' })
const applied = reactive({ cycle: '', status: '' })
const pending = ref<PendingItem[]>([])
const items = ref<SettlementListItem[]>([])
const loading = ref(false)
const loadError = ref('')
/** The server refused the list because the account is a preparation account (the pending sales may still be shown). */
const listBlocked = ref(false)
const selectedKey = ref<string | null>(null)
/** The server's detail of the opened settlement (GET /settlements/{id}); it also keeps the panel open when the row is not (or no longer) in the list. */
const view = ref<SettlementView | null>(null)
const message = ref('')
const panelRef = ref<HTMLElement | null>(null)

const fallbackTitle = (id: string) => `정산 ${id.slice(0, 8)}`
const cycleOptions = computed(() => [...new Set([...cycles.value.map((c) => c.crop_cycle_id), ...pending.value.map((p) => p.crop_cycle_id), ...items.value.map((i) => i.crop_cycle_id)])].sort((a, b) => b.localeCompare(a)))
const itemOf = (id: string) => items.value.find((i) => i.settlement_log_id === id) ?? null
const allRows = computed<Row[]>(() => {
  const rows: Row[] = pending.value.map((p) => ({ key: `p:${p.target_id}`, kind: 'pending', id: p.target_id, cycle: p.crop_cycle_id, title: p.title, salesAmount: p.amount, settlementAmount: null, status: 'PENDING' }))
  for (const i of items.value) {
    rows.push({ key: `s:${i.settlement_log_id}`, kind: 'settled', id: i.settlement_log_id, cycle: i.crop_cycle_id, title: listItemTitle(i), salesAmount: i.sales_amount, settlementAmount: i.settlement_amount, status: i.approval_status })
  }
  const v = view.value
  if (v && selectedKey.value === `s:${v.settlement_log_id}` && !itemOf(v.settlement_log_id)) {
    rows.push({ key: `s:${v.settlement_log_id}`, kind: 'settled', id: v.settlement_log_id, cycle: '', title: fallbackTitle(v.settlement_log_id), salesAmount: null, settlementAmount: v.settlement_amount, status: v.approval_status })
  }
  return rows
})
const rows = computed(() => filterRows(allRows.value, applied.status))
const selectedPending = computed(() => (selectedKey.value?.startsWith('p:') ? (pending.value.find((p) => `p:${p.target_id}` === selectedKey.value) ?? null) : null))
const selectedSettled = computed(() => {
  const v = view.value
  if (!v || selectedKey.value !== `s:${v.settlement_log_id}`) return null
  const i = itemOf(v.settlement_log_id)
  return { view: v, title: i ? listItemTitle(i) : fallbackTitle(v.settlement_log_id), cycle: i?.crop_cycle_id ?? '', salesAmount: i?.sales_amount ?? null }
})

let token = 0
async function load() {
  const mine = ++token
  loading.value = pending.value.length === 0 && items.value.length === 0
  loadError.value = ''
  listBlocked.value = false
  // the two reads fail independently: a list the server refuses must not hide the sales that wait for their settlement
  const [pr, lr] = await Promise.allSettled([
    access.can('SALES_VIEW') ? getPending(farm.value, applied.cycle) : Promise.resolve([] as PendingItem[]),
    listSettlements(farm.value, { cycle: applied.cycle, status: applied.status }),
  ])
  if (mine !== token) return
  if (pr.status === 'fulfilled') {
    pending.value = pr.value
    if (selectedKey.value?.startsWith('p:') && !pr.value.some((x) => `p:${x.target_id}` === selectedKey.value)) selectedKey.value = null
  }
  if (lr.status === 'fulfilled') items.value = lr.value.items
  else items.value = []
  if (lr.status === 'rejected' && prep.value && (lr.reason as { status?: number }).status === 403) listBlocked.value = true
  else if (pr.status === 'rejected' || lr.status === 'rejected') loadError.value = '정산 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요.'
  loading.value = false
}
/** Reads the opened settlement from the server (when it is opened and after every write) so the panel shows the server's numbers. */
async function loadView(id: string): Promise<boolean> {
  try {
    view.value = await getSettlement(id, farm.value)
    return true
  } catch {
    return false
  }
}

function apply() {
  Object.assign(applied, { cycle: filter.cycle, status: filter.status })
  selectedKey.value = null
  view.value = null
  message.value = ''
  void load()
}
function reset() {
  Object.assign(filter, { cycle: '', status: '' })
  apply()
}
async function select(r: Row) {
  selectedKey.value = r.key
  if (r.kind === 'settled' && view.value?.settlement_log_id !== r.id) {
    view.value = null
    if (!(await loadView(r.id))) {
      selectedKey.value = null
      loadError.value = '정산을 불러오지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요.'
      return
    }
  }
  await nextTick()
  panelRef.value?.querySelector<HTMLElement>('[data-panel-heading]')?.focus()
}
async function onConfirmed(s: Settlement) {
  message.value = '정산을 확정했습니다.'
  await Promise.all([load(), loadView(s.settlement_log_id)])
  selectedKey.value = `s:${s.settlement_log_id}`
}
async function onDone(id: string, text: string) {
  message.value = text
  await Promise.all([loadView(id), load()])
}

onMounted(async () => {
  message.value = takeFlash()
  if (farm.value && access.can('CROP_CYCLE_VIEW')) {
    try {
      cycles.value = await listCycles(farm.value)
    } catch {
      cycles.value = []
    }
  }
  const wanted = typeof route.query.settlement_id === 'string' ? route.query.settlement_id : ''
  await Promise.all([load(), wanted ? loadView(wanted) : Promise.resolve(true)])
  if (wanted && view.value?.settlement_log_id === wanted) selectedKey.value = `s:${wanted}`
  else if (wanted) loadError.value = '정산을 찾을 수 없습니다. 번호를 확인해 주세요.'
})

const badge = (s: string) => ({ 'st-badge--pending': s === 'PENDING', 'st-badge--confirmed': s === 'CONFIRMED', 'st-badge--cancelled': s === 'CANCELLED' })
</script>

<template>
  <div v-if="farm" :key="farm" class="st-page">
    <h1>정산 확정</h1>
    <p class="st-lead">확정된 판매의 수수료·운송비 등을 차감해 정산금액을 확정합니다. 판매를 확정한 사용자와 다른 사용자만 정산을 확정할 수 있습니다.</p>
    <p class="st-context" aria-label="작형 맥락">{{ applied.cycle || access.activeFarm?.farm_name }}</p>

    <div class="st-nav">
      <BaseButton v-if="access.can('SETTLEMENT_VIEW')" weight="outline" to="/settlements/payments">입금 기록·미수금</BaseButton>
    </div>

    <div v-if="message" class="st-status" role="status"><p>{{ message }}</p></div>

    <form class="st-filter" aria-label="정산 조회 조건" @submit.prevent="apply">
      <div class="form-field">
        <label class="form-label" for="st-f-cycle">작형</label>
        <select id="st-f-cycle" v-model="filter.cycle" class="form-control">
          <option value="">전체</option>
          <option v-for="c in cycleOptions" :key="c" :value="c">{{ c }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="st-f-status">정산 상태</label>
        <select id="st-f-status" v-model="filter.status" class="form-control">
          <option value="">전체</option>
          <option value="PENDING">대기</option>
          <option value="CONFIRMED">확정</option>
          <option value="CANCELLED">취소</option>
        </select>
      </div>
      <div class="st-actions">
        <BaseButton type="submit">조회</BaseButton>
        <BaseButton weight="outline" @click="reset">초기화</BaseButton>
      </div>
    </form>

    <p v-if="listBlocked" class="st-hint">{{ PREP_LIST }}</p>
    <BaseBanner v-if="loadError" tone="danger">
      {{ loadError }}
      <BaseButton weight="outline" @click="load()">다시 시도</BaseButton>
    </BaseBanner>

    <div class="st-split">
      <div class="st-main">
        <section class="st-list" aria-label="정산 목록">
          <p v-if="loading" class="st-empty" aria-busy="true">불러오는 중입니다.</p>
          <p v-else-if="rows.length === 0 && !loadError" class="st-empty">정산 대기 건이 없습니다.</p>
          <table v-else-if="rows.length > 0" class="st-table">
            <thead>
              <tr>
                <th scope="col">작형</th>
                <th scope="col">대상 판매</th>
                <th scope="col" class="num">판매금액</th>
                <th scope="col" class="num">정산금액</th>
                <th scope="col">상태</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in rows" :key="r.key" :class="{ 'is-selected': r.key === selectedKey, 'is-cancelled': r.status === 'CANCELLED' }">
                <td data-label="작형">{{ r.cycle || '-' }}</td>
                <td data-label="대상 판매">
                  <button type="button" class="st-link" :aria-current="r.key === selectedKey ? 'true' : undefined" @click="select(r)">{{ r.title }}</button>
                </td>
                <td data-label="판매금액" class="num">{{ formatNumber(r.salesAmount) }}</td>
                <td data-label="정산금액" class="num">{{ formatNumber(r.settlementAmount) }}</td>
                <td data-label="상태"><span class="st-badge" :class="badge(r.status)">{{ statusLabel(r.status) }}</span></td>
              </tr>
            </tbody>
          </table>
        </section>
      </div>

      <div v-if="selectedPending || selectedSettled" ref="panelRef">
        <PendingPanel v-if="selectedPending" :key="selectedPending.target_id" :item="selectedPending" :farm="farm" :perms="perms" :prep="prep" :me="me" @confirmed="onConfirmed" @reload="load()" />
        <SettledPanel
          v-else-if="selectedSettled"
          :key="selectedSettled.view.settlement_log_id"
          :title="selectedSettled.title"
          :cycle="selectedSettled.cycle"
          :sales-amount="selectedSettled.salesAmount"
          :view="selectedSettled.view"
          :farm="farm"
          :perms="perms"
          :prep="prep"
          :me="me"
          @done="(t) => onDone(selectedSettled!.view.settlement_log_id, t)"
          @reload="loadView(selectedSettled!.view.settlement_log_id)"
        />
      </div>
    </div>
  </div>
</template>
