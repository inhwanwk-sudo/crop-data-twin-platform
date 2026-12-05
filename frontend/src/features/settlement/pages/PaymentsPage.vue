<script setup lang="ts">
// @trace FR-SETTLE-02 FR-SETTLE-03 FR-SETTLE-06
// SCR-SETTLE-02 입금기록/미수금 현황 (PC, DOM-17). Spec: screen design Core v1.33 + API Core v1.26 section 12 + ADR-0179. 정산별 미수금 표(좌) + 입금 상세·이력 패널(우)
// (ADR-0140 Master-Detail). The table is the server list GET /farm-businesses/{id}/settlements (cancelled rows included, shown read-only): the settlement amount,
// paid total and receivable of every row are the server's, nothing is summed here. The summary shows counts of the rows plus the total the server reports. The
// detail of a row (payment history, live totals) is read from GET /settlements/{id} when it is opened and after every write. 입금 기록 / 입금 수정 / 입금 취소
// live in the detail panel (PaymentPanel). Needs SETTLEMENT_VIEW (the route guard keeps the screen closed otherwise and nothing is requested); the actions need
// SETTLEMENT_CREATE; the server judges every action; a preparation account (/auth/me business_type) gets them disabled with the reason up front. Only the account
// is shown as context (ADR-0062 B group).
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { getSettlement, listSettlements } from '../api'
import { takeFlash } from '../flash'
import { PREP_LIST, formatNumber, listItemTitle, statusBadge, summarize, toListRow, todayKst } from '../rules'
import type { SettlementListItem, SettlementView } from '../types'
import PaymentPanel from '../components/PaymentPanel.vue'
import '../settlement.css'

const access = useAccessStore()
const route = useRoute()
const today = todayKst()
const farm = computed(() => access.activeFarmId ?? '')
const perms = computed(() => ({ create: access.can('SETTLEMENT_CREATE') }))
const prep = computed(() => access.isPrepAccount)

const items = ref<SettlementListItem[]>([])
/** The total the server reports for the whole list. */
const serverTotal = ref<number | null>(null)
const loading = ref(false)
const loadError = ref('')
const listBlocked = ref(false)
const selectedId = ref<string | null>(null)
/** The server's detail of the opened settlement (GET /settlements/{id}); it also keeps the panel open when the settlement is not in the list (deep link). */
const view = ref<SettlementView | null>(null)
const message = ref('')
const overWarning = ref('')
const panelRef = ref<HTMLElement | null>(null)
const linkError = ref('')

const fallbackTitle = (id: string) => `정산 ${id.slice(0, 8)}`
const itemOf = (id: string) => items.value.find((i) => i.settlement_log_id === id) ?? null
const rows = computed(() => items.value.map((i) => ({ item: i, r: toListRow(i) })))
const summary = computed(() => summarize(rows.value.map((x) => x.r)))
const selected = computed(() => {
  const v = view.value
  if (!v || selectedId.value !== v.settlement_log_id) return null
  const i = itemOf(v.settlement_log_id)
  return { view: v, title: i ? listItemTitle(i) : fallbackTitle(v.settlement_log_id), cycle: i?.crop_cycle_id ?? '', salesAmount: i?.sales_amount ?? null }
})
/** A deep-linked settlement that the list does not hold (e.g. a data-migration row) still gets its row. */
const extraRow = computed(() => {
  const v = view.value
  if (!v || itemOf(v.settlement_log_id)) return null
  return { id: v.settlement_log_id, title: fallbackTitle(v.settlement_log_id), r: { id: v.settlement_log_id, title: fallbackTitle(v.settlement_log_id), status: v.approval_status, settlement_amount: v.settlement_amount, paid_total: v.paid_total, receivable_amount: v.receivable_amount } }
})

let token = 0
async function load() {
  const mine = ++token
  loading.value = items.value.length === 0
  loadError.value = ''
  listBlocked.value = false
  try {
    const list = await listSettlements(farm.value, { includeCancelled: true })
    if (mine !== token) return
    items.value = list.items
    serverTotal.value = list.total
  } catch (e) {
    if (mine !== token) return
    items.value = []
    serverTotal.value = null
    // the server refuses the list of a preparation account (403): say why instead of a generic load error
    if (prep.value && (e as { status?: number }).status === 403) listBlocked.value = true
    else loadError.value = '정산 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요.'
  } finally {
    if (mine === token) loading.value = false
  }
}
async function loadView(id: string): Promise<boolean> {
  try {
    view.value = await getSettlement(id, farm.value)
    return true
  } catch {
    return false
  }
}
async function select(id: string) {
  selectedId.value = id
  if (view.value?.settlement_log_id !== id) {
    view.value = null
    if (!(await loadView(id))) {
      selectedId.value = null
      loadError.value = '정산을 불러오지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요.'
      return
    }
  }
  await nextTick()
  panelRef.value?.querySelector<HTMLElement>('[data-panel-heading]')?.focus()
}
async function onSaved(id: string, text: string, over: number) {
  message.value = text
  overWarning.value = over > 0 ? `입금 합계가 정산금액을 ${formatNumber(over)}원 초과했습니다. 저장되었고 초과 사실이 감사이력에 기록되었습니다.` : ''
  await Promise.all([loadView(id), load()])
}

onMounted(async () => {
  message.value = takeFlash()
  const wanted = typeof route.query.settlement_id === 'string' ? route.query.settlement_id : ''
  await Promise.all([load(), wanted ? loadView(wanted) : Promise.resolve(true)])
  if (wanted && view.value?.settlement_log_id === wanted) selectedId.value = wanted
  else if (wanted) linkError.value = '정산을 찾을 수 없습니다. 번호를 확인해 주세요.'
})

const badgeClass = (t: string) => ({ 'st-badge--pending': t === '미수' || t === '대기', 'st-badge--confirmed': t === '완납', 'st-badge--over': t === '초과', 'st-badge--cancelled': t === '취소' })
const money = (n: number) => formatNumber(n)
</script>

<template>
  <div v-if="farm" :key="farm" class="st-page">
    <h1>입금 기록·미수금</h1>
    <p class="st-lead">확정된 정산에 실제 입금을 기록하고, 정산별 미수금(정산금액 − 입금액)을 확인합니다. 입금은 정산 확정과 별도로 기록합니다.</p>
    <p class="st-context" aria-label="농장 맥락">{{ access.activeFarm?.farm_name }}</p>

    <div class="st-nav">
      <BaseButton weight="outline" to="/settlements">정산 확정</BaseButton>
    </div>

    <div v-if="message" class="st-status" role="status"><p>{{ message }}</p></div>
    <BaseBanner v-if="overWarning" tone="warning">{{ overWarning }}</BaseBanner>

    <section aria-label="미수금 요약">
      <ul class="st-kpi">
        <li>정산 {{ summary.total }}건</li>
        <li>미수 {{ summary.receivable }}건</li>
        <li>완납 {{ summary.paid }}건</li>
        <li v-if="serverTotal !== null">서버 전체 {{ serverTotal }}건</li>
      </ul>
    </section>

    <p v-if="listBlocked" class="st-hint">{{ PREP_LIST }}</p>
    <BaseBanner v-if="linkError" tone="danger">{{ linkError }}</BaseBanner>
    <BaseBanner v-if="loadError" tone="danger">
      {{ loadError }}
      <BaseButton weight="outline" @click="load()">다시 시도</BaseButton>
    </BaseBanner>

    <div class="st-split">
      <div class="st-main">
        <section class="st-list" aria-label="정산별 미수금">
          <p v-if="loading" class="st-empty" aria-busy="true">불러오는 중입니다.</p>
          <p v-else-if="rows.length === 0 && !extraRow && !loadError && !listBlocked" class="st-empty">정산된 판매가 없습니다. 정산 확정 화면에서 판매의 정산을 확정해 주세요.</p>
          <table v-else-if="rows.length > 0 || extraRow" class="st-table">
            <thead>
              <tr>
                <th scope="col">작형</th>
                <th scope="col">대상 판매</th>
                <th scope="col" class="num">정산금액</th>
                <th scope="col" class="num">입금 합계</th>
                <th scope="col" class="num">미수금</th>
                <th scope="col">상태</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="x in rows" :key="x.r.id" :class="{ 'is-selected': x.r.id === selectedId, 'is-cancelled': x.r.status === 'CANCELLED' }">
                <td data-label="작형">{{ x.item.crop_cycle_id || '-' }}</td>
                <td data-label="대상 판매">
                  <button type="button" class="st-link" :aria-current="x.r.id === selectedId ? 'true' : undefined" @click="select(x.r.id)">{{ x.r.title }}</button>
                </td>
                <td data-label="정산금액" class="num">{{ money(x.r.settlement_amount) }}</td>
                <td data-label="입금 합계" class="num">{{ money(x.r.paid_total) }}</td>
                <td data-label="미수금" class="num">{{ money(x.r.receivable_amount) }}</td>
                <td data-label="상태"><span class="st-badge" :class="badgeClass(statusBadge(x.r))">{{ statusBadge(x.r) }}</span></td>
              </tr>
              <tr v-if="extraRow" :class="{ 'is-selected': extraRow.id === selectedId, 'is-cancelled': extraRow.r.status === 'CANCELLED' }">
                <td data-label="작형">-</td>
                <td data-label="대상 판매">
                  <button type="button" class="st-link" :aria-current="extraRow.id === selectedId ? 'true' : undefined" @click="select(extraRow.id)">{{ extraRow.title }}</button>
                </td>
                <td data-label="정산금액" class="num">{{ money(extraRow.r.settlement_amount) }}</td>
                <td data-label="입금 합계" class="num">{{ money(extraRow.r.paid_total) }}</td>
                <td data-label="미수금" class="num">{{ money(extraRow.r.receivable_amount) }}</td>
                <td data-label="상태"><span class="st-badge" :class="badgeClass(statusBadge(extraRow.r))">{{ statusBadge(extraRow.r) }}</span></td>
              </tr>
            </tbody>
          </table>
        </section>
      </div>

      <div v-if="selected" ref="panelRef">
        <PaymentPanel
          :key="selected.view.settlement_log_id"
          :title="selected.title"
          :cycle="selected.cycle"
          :sales-amount="selected.salesAmount"
          :view="selected.view"
          :farm="farm"
          :perms="perms"
          :prep="prep"
          :today="today"
          @saved="(t, o) => onSaved(selected!.view.settlement_log_id, t, o)"
          @reload="loadView(selected!.view.settlement_log_id)"
        />
      </div>
    </div>
  </div>
</template>
