<script setup lang="ts">
// @trace FR-SALE-04 FR-SALE-07 FR-SALE-01 FR-SALE-06
// SCR-SALE-02 판매 목록/확정 (PC, DOM-16). Spec: screen design Core v1.33 + API Core v1.26 section 11. 좌 목록 · 우 상세 패널 (ADR-0115); the list is read
// per crop cycle (the API needs crop_cycle_id), status/period/channel filters work on the loaded rows. Before a cycle is picked only the account is shown
// (ADR-0062). Confirm, edit, cancel and 배분 내역 live in the detail panel (SaleDetail). Needs SALES_VIEW; FIELD_WORKER holds none: the route guard keeps
// the screen closed and nothing is requested. The server judges every action.
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { PAGE_SIZE, getSales, listCycles } from '../api'
import { takeFlash } from '../flash'
import { CHANNELS, channelLabel, filterSales, formatNumber, statusLabel, todayKst, type ListFilter } from '../rules'
import type { CycleOption, SaleList, SaleRow } from '../types'
import SaleDetail from '../components/SaleDetail.vue'
import '../sales.css'

const access = useAccessStore()
const route = useRoute()
const today = todayKst()
const farm = computed(() => access.activeFarmId ?? '')
const perms = computed(() => ({ create: access.can('SALES_CREATE'), confirm: access.can('SALES_CONFIRM'), cancel: access.can('SALES_CANCEL') }))

const cycles = ref<CycleOption[]>([])
const cycleFilter = ref('')
const filter = reactive<ListFilter>({ status: '', from: '', to: '', channel: '' })
const applied = reactive<ListFilter & { cycle: string }>({ cycle: '', status: '', from: '', to: '', channel: '' })
const view = ref<SaleList | null>(null)
const loading = ref(false)
const loadError = ref('')
const page = ref(0)
const selectedId = ref<string | null>(null)
const message = ref('')
/** ADR-0179 decision 2: the account type comes with /auth/me (no extra read, any role). */
const prep = computed(() => access.isPrepAccount)
const panelRef = ref<HTMLElement | null>(null)

const rows = computed<SaleRow[]>(() => filterSales(view.value?.items ?? [], applied))
const selected = computed(() => view.value?.items.find((r) => r.sales_log_id === selectedId.value) ?? null)
const cycleInfo = computed(() => cycles.value.find((c) => c.crop_cycle_id === applied.cycle) ?? null)
const lastPage = computed(() => (view.value ? Math.max(0, Math.ceil(view.value.total / PAGE_SIZE) - 1) : 0))

let token = 0
async function load(opts: { keepSelection?: boolean } = {}) {
  if (!applied.cycle) {
    view.value = null
    return
  }
  const mine = ++token
  loading.value = view.value === null
  loadError.value = ''
  try {
    const v = await getSales(applied.cycle, farm.value, page.value)
    if (mine !== token) return
    view.value = v
    if (!opts.keepSelection || !v.items.some((r) => r.sales_log_id === selectedId.value)) selectedId.value = null
  } catch {
    if (mine === token) loadError.value = '판매 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요.'
  } finally {
    if (mine === token) loading.value = false
  }
}

function apply() {
  Object.assign(applied, { cycle: cycleFilter.value, status: filter.status, from: filter.from, to: filter.to, channel: filter.channel })
  page.value = 0
  selectedId.value = null
  view.value = null
  message.value = ''
  void load()
}
function reset() {
  cycleFilter.value = ''
  Object.assign(filter, { status: '', from: '', to: '', channel: '' })
  apply()
}
function onCycleChange() {
  apply()
}
async function select(r: SaleRow) {
  selectedId.value = r.sales_log_id
  await nextTick()
  panelRef.value?.querySelector<HTMLElement>('[data-panel-heading]')?.focus()
}
async function go(delta: number) {
  page.value = Math.min(lastPage.value, Math.max(0, page.value + delta))
  await load({ keepSelection: true })
}
async function onDone(text: string) {
  message.value = text
  await load({ keepSelection: true })
}

onMounted(async () => {
  message.value = takeFlash()
  const q = route.query
  const qCycle = typeof q.crop_cycle_id === 'string' ? q.crop_cycle_id : ''
  if (typeof q.channel === 'string') filter.channel = q.channel
  if (farm.value && access.can('CROP_CYCLE_VIEW')) {
    try {
      cycles.value = (await listCycles(farm.value)).sort((a, b) => b.crop_cycle_id.localeCompare(a.crop_cycle_id))
    } catch {
      cycles.value = []
    }
  }
  if (qCycle) {
    if (!cycles.value.some((c) => c.crop_cycle_id === qCycle)) cycles.value.push({ crop_cycle_id: qCycle, status: '' })
    cycleFilter.value = qCycle
    Object.assign(applied, { cycle: qCycle, status: '', from: '', to: '', channel: filter.channel })
    await load()
    if (typeof q.sales_log_id === 'string' && view.value?.items.some((r) => r.sales_log_id === q.sales_log_id)) selectedId.value = q.sales_log_id
  }
})

const badge = (s: string) => ({ 'sl-badge--pending': s === 'PENDING', 'sl-badge--confirmed': s === 'CONFIRMED' })
</script>

<template>
  <div v-if="farm" :key="farm" class="sl-page">
    <h1>판매 목록·확정</h1>
    <p class="sl-lead">작형별 판매 건을 확인하고, 대기 중인 판매를 확정·수정·취소합니다. 확정 후에는 수정할 수 없습니다.</p>
    <p class="sl-context" aria-label="작형 맥락">
      <template v-if="applied.cycle">{{ applied.cycle }}<span v-if="cycleInfo?.status"> · {{ cycleInfo.status }}</span></template>
      <template v-else>{{ access.activeFarm?.farm_name }}</template>
    </p>

    <div class="sl-nav">
      <BaseButton v-if="perms.create" to="/sales/new">판매 등록</BaseButton>
      <BaseButton weight="outline" to="/sales/channels">채널별 순수익 비교</BaseButton>
    </div>

    <div v-if="message" class="sl-status" role="status"><p>{{ message }}</p></div>

    <form class="sl-filter" aria-label="판매 조회 조건" @submit.prevent="apply">
      <div class="form-field">
        <label class="form-label" for="sl-f-cycle">작형</label>
        <select id="sl-f-cycle" v-model="cycleFilter" class="form-control" @change="onCycleChange">
          <option value="">작형을 선택하세요</option>
          <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="sl-f-status">상태</label>
        <select id="sl-f-status" v-model="filter.status" class="form-control">
          <option value="">전체</option>
          <option value="PENDING">대기</option>
          <option value="CONFIRMED">확정</option>
          <option value="CANCELLED">취소</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="sl-f-from">판매일 시작</label>
        <input id="sl-f-from" v-model="filter.from" type="date" class="form-control" />
      </div>
      <div class="form-field">
        <label class="form-label" for="sl-f-to">판매일 종료</label>
        <input id="sl-f-to" v-model="filter.to" type="date" class="form-control" />
      </div>
      <div class="form-field">
        <label class="form-label" for="sl-f-channel">채널</label>
        <select id="sl-f-channel" v-model="filter.channel" class="form-control">
          <option value="">전체</option>
          <option v-for="[v, l] in CHANNELS" :key="v" :value="v">{{ l }}</option>
          <option value="UNSPECIFIED">미지정</option>
        </select>
      </div>
      <div class="sl-actions">
        <BaseButton type="submit">조회</BaseButton>
        <BaseButton weight="outline" @click="reset">초기화</BaseButton>
      </div>
    </form>

    <BaseBanner v-if="loadError" tone="danger">
      {{ loadError }}
      <BaseButton weight="outline" @click="load({ keepSelection: true })">다시 시도</BaseButton>
    </BaseBanner>

    <div class="sl-split">
      <div class="sl-main">
        <section class="sl-list" aria-label="판매 목록">
          <p v-if="!applied.cycle" class="sl-empty">작형을 선택하면 판매 목록을 볼 수 있습니다.</p>
          <p v-else-if="loading" class="sl-empty" aria-busy="true">불러오는 중입니다.</p>
          <p v-else-if="view && rows.length === 0 && !loadError" class="sl-empty">
            판매 건이 없습니다.
            <BaseButton v-if="perms.create" weight="outline" to="/sales/new">판매 등록하기</BaseButton>
          </p>
          <table v-else-if="rows.length > 0" class="sl-table">
            <thead>
              <tr>
                <th scope="col">판매일</th>
                <th scope="col">작형</th>
                <th scope="col">구매처</th>
                <th scope="col">판매채널</th>
                <th scope="col" class="num">판매수량</th>
                <th scope="col" class="num">단가</th>
                <th scope="col" class="num">판매금액</th>
                <th scope="col">상태</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in rows" :key="r.sales_log_id" :class="{ 'is-selected': r.sales_log_id === selectedId, 'is-cancelled': r.approval_status === 'CANCELLED' }">
                <td data-label="판매일">{{ r.sold_at }}</td>
                <td data-label="작형">{{ r.crop_cycle_id }}</td>
                <td data-label="구매처">
                  <button type="button" class="sl-link" :aria-current="r.sales_log_id === selectedId ? 'true' : undefined" @click="select(r)">{{ r.buyer_name || '(구매처 없음)' }}</button>
                </td>
                <td data-label="판매채널">{{ channelLabel(r.sales_channel) }}</td>
                <td data-label="판매수량" class="num">{{ formatNumber(r.sold_qty) }}</td>
                <td data-label="단가" class="num">{{ formatNumber(r.unit_price_amount) }}</td>
                <td data-label="판매금액" class="num">{{ formatNumber(r.sales_amount) }}</td>
                <td data-label="상태"><span class="sl-badge" :class="badge(r.approval_status)">{{ statusLabel(r.approval_status) }}</span></td>
              </tr>
            </tbody>
          </table>
          <div v-if="view && view.total > PAGE_SIZE" class="sl-actions">
            <BaseButton weight="outline" :disabled="page === 0" @click="go(-1)">이전</BaseButton>
            <span class="sl-hint">{{ page + 1 }} / {{ lastPage + 1 }} 쪽 · 전체 {{ view.total }}건</span>
            <BaseButton weight="outline" :disabled="page >= lastPage" @click="go(1)">다음</BaseButton>
          </div>
        </section>
      </div>

      <div v-if="selected" ref="panelRef">
        <SaleDetail
          :key="selected.sales_log_id"
          :sale="selected"
          :farm="farm"
          :today="today"
          :remaining="view?.remaining_sellable_qty ?? null"
          :perms="perms"
          :prep="prep"
          @done="onDone"
          @reload="load({ keepSelection: true })"
        />
      </div>
    </div>
  </div>
</template>
