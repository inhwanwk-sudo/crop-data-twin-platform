<script setup lang="ts">
// @trace FR-MATERIAL-04 FR-MATERIAL-05 FR-MATERIAL-08
// SCR-MATERIAL-01 재고 구역 (ADR-0115): 좌 목록 · 우 상세 패널. Every action of an item lives in the detail panel (구매·입고 등록,
// 기준 수량 설정, 재고 조정); the list header has 입고 등록. Safety state (OK/LOW/UNIT_CHECK/NO_BASELINE) comes from the server and
// is shown as text + colour; UNIT_CHECK is never judged here. No physical delete: a stock error is fixed with an adjustment row.
import { computed, nextTick, onActivated, reactive, ref } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { getSafetyStocks, getStock } from '../api'
import { describeError } from '../errors'
import { MATERIAL_TYPES, formatNumber, quantityText, safetyLabel, txnLabel, typeLabel } from '../rules'
import type { CycleOption, SafetyRow, StockItem, StockView, Warning } from '../types'
import AdjustForm from './AdjustForm.vue'
import SafetyForm from './SafetyForm.vue'
import StockForm from './StockForm.vue'

const props = defineProps<{ farm: string; today: string; withPrice: boolean; cycles: CycleOption[] }>()
const emit = defineEmits<{ status: [message: string, warnings: Warning[]] }>()

const view = ref<StockView>({ items: [], transactions: [] })
const safety = ref<SafetyRow[]>([])
const loading = ref(true)
const loadError = ref('')
const filter = reactive({ type: '', name: '' })
const applied = reactive({ type: '', name: '' })
const selectedKey = ref<string | null>(null)
const form = ref<null | 'inbound' | 'purchase' | 'adjust' | 'safety'>(null)
const panelRef = ref<HTMLElement | null>(null)

const keyOf = (i: StockItem) => `${i.material_type}|${i.material_name_key}|${i.unit}`
const selected = computed(() => view.value.items.find((i) => keyOf(i) === selectedKey.value) ?? null)
const events = computed(() => {
  const s = selected.value
  return s ? view.value.transactions.filter((t) => t.material_name_key === s.material_name_key && t.unit === s.unit && t.material_type === s.material_type) : []
})
const openBaseline = computed(() => {
  const s = selected.value
  return s ? (safety.value.find((b) => b.effective_end_date === null && b.material_type === s.material_type && b.material_name_key === s.material_name_key && b.unit === s.unit) ?? null) : null
})
const statusNote = computed(() => {
  const s = selected.value
  if (!s) return ''
  if (s.safety_status === 'LOW') return `기준 수량(${quantityText(s.min_qty ?? 0, s.unit)})보다 적습니다. 구매·입고를 등록해 주세요.`
  if (s.safety_status === 'UNIT_CHECK') return '기준과 단위가 달라 부족 여부를 판정하지 않았습니다. 단위를 맞추거나 이 단위의 기준 수량을 설정해 주세요.'
  if (s.safety_status === 'NO_BASELINE') return '기준 수량이 없습니다. 기준 수량 설정으로 기준을 정하면 부족 여부를 알려 드립니다.'
  return ''
})

let token = 0
async function load() {
  const mine = ++token
  loading.value = true
  loadError.value = ''
  try {
    const [v, s] = await Promise.all([getStock(props.farm, { materialType: applied.type, nameKey: applied.name.trim() }), getSafetyStocks(props.farm)])
    if (mine !== token) return
    view.value = v
    safety.value = s
    if (selectedKey.value && !v.items.some((i) => keyOf(i) === selectedKey.value)) selectedKey.value = null
  } catch (e) {
    if (mine === token) loadError.value = describeError(e, []).banner
  } finally {
    if (mine === token) loading.value = false
  }
}
void load()
// KeepAlive keeps the section's state when another section is shown; coming back re-reads the server (the other sections change stock).
let first = true
onActivated(() => {
  if (first) first = false
  else void load()
})

function applyFilter() {
  Object.assign(applied, filter)
  selectedKey.value = null
  form.value = null
  void load()
}
function resetFilter() {
  Object.assign(filter, { type: '', name: '' })
  applyFilter()
}
async function select(i: StockItem) {
  selectedKey.value = keyOf(i)
  form.value = null
  await nextTick()
  panelRef.value?.querySelector<HTMLElement>('[data-panel-heading]')?.focus()
}
function open(f: 'inbound' | 'purchase' | 'adjust' | 'safety') {
  form.value = form.value === f ? null : f
}
async function saved(message: string, warnings: Warning[] = []) {
  form.value = null
  emit('status', message, warnings)
  await load()
}
const preset = computed(() => {
  const s = selected.value
  return s ? { material_type: s.material_type ?? '', material_name: s.material_name, unit: s.unit ?? '' } : undefined
})
const safetyPreset = computed(() => {
  const s = selected.value
  return s ? { material_type: s.material_type ?? 'OTHER', material_name: s.material_name, unit: s.unit ?? '', min_qty: openBaseline.value ? String(openBaseline.value.min_qty) : '' } : undefined
})
const badge = (s: string) => ({ 'mt-badge--low': s === 'LOW', 'mt-badge--ok': s === 'OK' })
</script>

<template>
  <div class="mt-page">
    <form class="mt-filter" aria-label="재고 조회 조건" @submit.prevent="applyFilter">
      <div class="form-field">
        <label class="form-label" for="mt-f-type">대분류</label>
        <select id="mt-f-type" v-model="filter.type" class="form-control">
          <option value="">전체</option>
          <option v-for="[v, l] in MATERIAL_TYPES" :key="v" :value="v">{{ l }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="mt-f-name">품목명</label>
        <input id="mt-f-name" v-model="filter.name" class="form-control" autocomplete="off" />
      </div>
      <div class="mt-actions">
        <BaseButton type="submit">조회</BaseButton>
        <BaseButton weight="outline" @click="resetFilter">초기화</BaseButton>
      </div>
    </form>

    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <div class="mt-split">
      <div class="mt-main">
        <div class="mt-bar">
          <span class="mt-hint">{{ view.items.length }}개 품목</span>
          <BaseButton :aria-expanded="form === 'inbound' ? 'true' : 'false'" @click="open('inbound')">입고 등록</BaseButton>
        </div>
        <StockForm v-if="form === 'inbound'" label="입고 등록" :farm="farm" :today="today" :with-price="withPrice" :items="view.items" :cycles="cycles" @saved="saved" @close="form = null" />

        <section class="mt-list" aria-label="자재 재고 목록">
          <p v-if="loading" class="mt-empty" aria-busy="true">불러오는 중입니다.</p>
          <p v-else-if="view.items.length === 0 && !loadError" class="mt-empty">
            등록된 자재가 없습니다.
            <BaseButton weight="outline" @click="form = 'inbound'">입고 등록</BaseButton>
          </p>
          <table v-else-if="view.items.length > 0" class="mt-table">
            <thead>
              <tr>
                <th scope="col">자재명</th>
                <th scope="col">대분류</th>
                <th scope="col">단위</th>
                <th scope="col" class="num">잔량</th>
                <th scope="col" class="num">기준 수량</th>
                <th scope="col">상태</th>
                <th scope="col">최근 거래일</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="i in view.items" :key="keyOf(i)" :class="{ 'is-selected': keyOf(i) === selectedKey, 'is-low': i.safety_status === 'LOW' }">
                <td data-label="자재명">
                  <button type="button" class="mt-link" :aria-current="keyOf(i) === selectedKey ? 'true' : undefined" @click="select(i)">{{ i.material_name }}</button>
                </td>
                <td data-label="대분류">{{ typeLabel(i.material_type) }}</td>
                <td data-label="단위">{{ i.unit ?? '-' }}</td>
                <td data-label="잔량" class="num">{{ quantityText(i.balance_qty, i.unit) }}</td>
                <td data-label="기준 수량" class="num">{{ i.min_qty === null ? '-' : formatNumber(i.min_qty) }}</td>
                <td data-label="상태"><span class="mt-badge" :class="badge(i.safety_status)">{{ safetyLabel(i.safety_status) }}</span></td>
                <td data-label="최근 거래일">{{ i.last_txn_date ?? '-' }}</td>
              </tr>
            </tbody>
          </table>
        </section>
      </div>

      <section v-if="selected" ref="panelRef" class="mt-panel" aria-label="자재 상세">
        <h2 tabindex="-1" data-panel-heading>{{ selected.material_name }}</h2>
        <dl class="mt-dl">
          <dt>대분류</dt>
          <dd>{{ typeLabel(selected.material_type) }}</dd>
          <dt>단위</dt>
          <dd>{{ selected.unit ?? '-' }}</dd>
          <dt>잔량</dt>
          <dd>{{ quantityText(selected.balance_qty, selected.unit) }}</dd>
          <dt>기준 수량</dt>
          <dd>{{ selected.min_qty === null ? '-' : quantityText(selected.min_qty, selected.unit) }}</dd>
          <dt>상태</dt>
          <dd>{{ safetyLabel(selected.safety_status) }}</dd>
        </dl>
        <p v-if="statusNote" class="mt-hint">{{ statusNote }}</p>

        <div class="mt-actions">
          <BaseButton :weight="selected.safety_status === 'LOW' ? 'filled' : 'outline'" :aria-expanded="form === 'purchase' ? 'true' : 'false'" @click="open('purchase')">구매·입고 등록</BaseButton>
          <BaseButton weight="outline" :aria-expanded="form === 'safety' ? 'true' : 'false'" @click="open('safety')">기준 수량 설정</BaseButton>
          <BaseButton weight="outline" :aria-expanded="form === 'adjust' ? 'true' : 'false'" @click="open('adjust')">재고 조정</BaseButton>
        </div>

        <StockForm v-if="form === 'purchase'" :key="`p-${selectedKey}`" label="구매·입고 등록" :farm="farm" :today="today" :with-price="withPrice" :items="view.items" :cycles="cycles" :preset="preset" @saved="saved" @close="form = null" />
        <AdjustForm v-if="form === 'adjust'" :key="`a-${selectedKey}`" :farm="farm" :today="today" :item="selected" @saved="saved" @close="form = null" />
        <SafetyForm
          v-if="form === 'safety'"
          :key="`s-${selectedKey}-${openBaseline?.material_safety_stock_id ?? 'new'}`"
          label="기준 수량 설정"
          :farm="farm"
          :today="today"
          :change-id="openBaseline?.material_safety_stock_id"
          :preset="safetyPreset"
          locked
          @saved="(m) => saved(m)"
          @close="form = null"
        />

        <h3>입출고 이벤트</h3>
        <table v-if="events.length > 0" class="mt-table mt-table--compact">
          <thead>
            <tr><th scope="col">거래일</th><th scope="col">구분</th><th scope="col" class="num">수량</th><th scope="col">비고</th></tr>
          </thead>
          <tbody>
            <tr v-for="t in events" :key="t.stock_txn_id">
              <td data-label="거래일">{{ t.txn_date }}</td>
              <td data-label="구분">{{ txnLabel(t.txn_type) }}</td>
              <td data-label="수량" class="num">{{ quantityText(t.txn_qty, t.unit) }}</td>
              <td data-label="비고">{{ t.note ?? '' }}</td>
            </tr>
          </tbody>
        </table>
        <p v-else class="mt-hint">이벤트가 없습니다.</p>
      </section>
    </div>
  </div>
</template>
