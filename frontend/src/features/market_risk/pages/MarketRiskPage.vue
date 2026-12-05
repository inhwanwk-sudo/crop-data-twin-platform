<script setup lang="ts">
// @trace FR-RISK-01 FR-RISK-02 FR-RISK-04 FR-DATASRC-02
// SCR-RISK-01 시장위험 기록·판매의사결정 (PC, /market-risk[?risk_id=]). Spec: screen design Extended v1.15 + API Extended v1.10 section 8; ADR-0016/0056/0107/0115, DATA_SOURCE_LICENSE_POLICY.
// PC standard shell: KPI cards (internal cost, market price, gap) + filters (crop, risk level: HG-18) + list (left) and detail panel (right). Roles: MARKET_RISK_VIEW reads (FARM_OWNER,
// FARM_MANAGER, SALES_MANAGER), MARKET_RISK_CREATE alone records / corrects / decides / cancels (FARM_OWNER, SALES_MANAGER; the buttons are hidden for the others). FIELD_WORKER holds neither:
// the route guard keeps the worker out and nothing here is requested, so no price or cost is fetched for a worker. The source badge is on every row and in the panel (NFR-DATASRC-01).
// Market prices are typed by hand only (FR-RISK-03). The page does not offer an offline mode ("오프라인: PC 미지원"): saves are blocked offline with the reason and the input stays.
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import FormSelect from '@/features/master/components/FormSelect.vue'
import type { Crop } from '@/features/master/types'
import { useAccessStore } from '@/shell/access'
import { cancelRisk, getRisk, listCycles, listRisks, loadCrops, loadSources } from '../api'
import ChangeConfirmDialog from '../components/ChangeConfirmDialog.vue'
import RiskCorrectForm from '../components/RiskCorrectForm.vue'
import RiskCreateForm from '../components/RiskCreateForm.vue'
import RiskDetailPanel from '../components/RiskDetailPanel.vue'
import SourceBadge from '../components/SourceBadge.vue'
import { describeError, OFFLINE_REASON } from '../errors'
import { DECISION_LABEL, RISK_LEVELS, RISK_LEVEL_LABEL, RISK_TYPE_LABEL, fmtPct, fmtWon, todayKst } from '../rules'
import { useOnline } from '../online'
import type { CycleOption, MarketRisk, Source } from '../types'
import '../market_risk.css'

type Panel = { mode: 'view' } | { mode: 'create' } | { mode: 'fix' } | { mode: 'decision' } | null

const access = useAccessStore()
const route = useRoute()
const online = useOnline()
const canCreate = computed(() => access.can('MARKET_RISK_CREATE'))
// a price is shown to everybody who may open the screen except a role that holds only FIELD_WORKER (ADR-0176 #2; such a role is kept out by the route guard anyway)
const showMoney = computed(() => access.activeRoles.some((r) => r !== 'FIELD_WORKER') || access.hasGlobalAccess)
const farm = computed(() => access.activeFarmId)

const crops = ref<Crop[]>([])
const cycles = ref<CycleOption[]>([])
const sources = ref<Source[]>([])
const items = ref<MarketRisk[]>([])
const total = ref(0)
const loading = ref(true)
const loadError = ref('')
const cropFilter = ref('')
const levelFilter = ref('')
const panel = ref<Panel>(null)
const selected = ref<MarketRisk | null>(null)
const status = ref('')
const pageBanner = ref('')
const headingRef = ref<HTMLElement | null>(null)
const today = todayKst()

const cancelOpen = ref(false)
const cancelBusy = ref(false)
const cancelError = ref('')
const cancelNetwork = ref(false)
const cancelClosed = ref(false)

const cropName = (id: string) => crops.value.find((c) => c.crop_id === id)?.name ?? '알 수 없는 작물'
const cropFilterOptions = computed(() => crops.value.filter((c) => !c.cancelled_at).map((c) => ({ value: c.crop_id, label: c.name })))
const levelFilterOptions = RISK_LEVELS.map((l) => ({ value: l, label: RISK_LEVEL_LABEL[l] }))
const gap = computed(() => selected.value?.reference_gap ?? null)

async function focusPanel() {
  await nextTick()
  headingRef.value?.focus()
}
async function loadList() {
  loading.value = true
  loadError.value = ''
  try {
    const r = await listRisks(farm.value, { cropId: cropFilter.value, riskLevel: levelFilter.value }, showMoney.value)
    items.value = r.items
    total.value = r.total
    if (selected.value) {
      const fresh = r.items.find((x) => x.risk_id === selected.value?.risk_id)
      if (fresh) selected.value = fresh
    }
  } catch (e) {
    loadError.value = describeError(e, [], '조회').banner
  } finally {
    loading.value = false
  }
}
onMounted(async () => {
  try {
    const [c, s] = await Promise.all([loadCrops(), loadSources()])
    crops.value = c
    sources.value = s
  } catch (e) {
    loadError.value = describeError(e, [], '조회').banner
  }
  try {
    cycles.value = await listCycles(farm.value) // only the registration form needs them: a failure leaves the crop-level choice
  } catch {
    cycles.value = []
  }
  await loadList()
  const want = typeof route.query.risk_id === 'string' ? route.query.risk_id : ''
  if (want) {
    // from an alert: open that record and highlight its row (it may be older than the list page or already cancelled)
    const hit = items.value.find((r) => r.risk_id === want)
    try {
      selected.value = hit ?? (await getRisk(want, farm.value, showMoney.value))
      panel.value = { mode: 'view' }
    } catch {
      pageBanner.value = '알림이 가리키는 시장위험 기록을 열지 못했습니다.'
    }
  }
})

function show(r: MarketRisk) {
  selected.value = r
  panel.value = { mode: 'view' }
  status.value = ''
  pageBanner.value = ''
}
function startCreate() {
  status.value = ''
  pageBanner.value = ''
  panel.value = { mode: 'create' }
}
function backToView() {
  panel.value = selected.value ? { mode: 'view' } : null
}
async function created(r: MarketRisk) {
  status.value = '시장위험을 기록했습니다.'
  selected.value = r
  panel.value = { mode: 'view' }
  await loadList()
  await focusPanel()
}
async function corrected(r: MarketRisk) {
  status.value = panel.value?.mode === 'decision' ? '판매 결정을 기록했습니다.' : '시장위험 기록을 정정했습니다.'
  selected.value = r
  panel.value = { mode: 'view' }
  await loadList()
}
function openCancel() {
  cancelError.value = ''
  cancelClosed.value = false
  cancelNetwork.value = false
  cancelOpen.value = true
}
async function confirmCancel(reason: string) {
  const r = selected.value
  if (!r) return
  cancelBusy.value = true
  cancelError.value = ''
  cancelClosed.value = false
  try {
    await cancelRisk(r.risk_id, reason, farm.value)
    cancelOpen.value = false
    status.value = '시장위험 기록을 취소했습니다. 이미 발송된 알림은 유지됩니다.'
    selected.value = null
    panel.value = null
    await loadList()
  } catch (e) {
    const v = describeError(e, ['reason'], '취소')
    cancelNetwork.value = v.network
    // WO-439: a closed month keeps the dialog open with the typed reason; the reopen guidance (with the link) is shown inside it
    cancelClosed.value = v.closed
    cancelError.value = v.closed ? v.banner : (v.fields.reason ?? v.banner)
  } finally {
    cancelBusy.value = false
  }
}
watch([cropFilter, levelFilter], () => void loadList())
</script>

<template>
  <div class="rk-page">
    <h1>시장위험</h1>
    <p class="rk-lead">시장가는 직접 입력한 값입니다. 자동으로 수집하지 않으며, 고른 가격 출처와 함께 기록합니다. 내부원가와 견주어 시장위험을 판단하고 판매 의사결정을 남깁니다.</p>
    <p v-if="!canCreate" class="rk-note">조회 전용입니다. 기록·정정·취소는 시장위험 기록 권한(농장 대표·판매 담당)이 필요합니다.</p>
    <p v-if="status" class="rk-status" role="status">{{ status }}</p>
    <BaseBanner v-if="pageBanner" tone="danger">{{ pageBanner }}</BaseBanner>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <section class="rk-kpi" aria-label="시장위험 요약">
      <template v-if="selected && showMoney">
        <div class="rk-kpi__card">
          <span class="rk-kpi__label">내부원가(원/kg)</span>
          <span class="rk-kpi__value">{{ fmtWon(selected.internal_cost_per_kg) }}</span>
        </div>
        <div class="rk-kpi__card">
          <span class="rk-kpi__label">시장가격</span>
          <span class="rk-kpi__value">{{ fmtWon(selected.market_price) }}</span>
        </div>
        <div class="rk-kpi__card">
          <span class="rk-kpi__label">시장가 대비 원가 차이</span>
          <span class="rk-kpi__value">{{ gap ? fmtPct(gap.cost_gap_pct) : '-' }}</span>
        </div>
      </template>
      <p v-else class="rk-hint">기록을 선택하면 내부원가와 시장가 대비 차이를 보여 줍니다.</p>
    </section>

    <section class="rk-filter" aria-label="시장위험 필터">
      <FormSelect id="rk-f-crop" v-model="cropFilter" label="작물" placeholder="전체" :options="cropFilterOptions" />
      <FormSelect id="rk-f-level" v-model="levelFilter" label="위험등급" placeholder="전체" :options="levelFilterOptions" />
    </section>

    <div class="rk-split">
      <section class="rk-list" aria-label="시장위험 기록" tabindex="0">
        <div class="rk-toolbar">
          <span class="rk-hint">총 {{ total }}건</span>
          <BaseButton v-if="canCreate" @click="startCreate">시장위험 기록</BaseButton>
        </div>
        <p v-if="loading" class="rk-empty" aria-busy="true">불러오는 중입니다.</p>
        <p v-else-if="items.length === 0" class="rk-empty">등록된 시장위험 기록이 없습니다.</p>
        <table v-else class="rk-table">
          <thead>
            <tr>
              <th scope="col">관찰일</th>
              <th scope="col">작물</th>
              <th scope="col">작형</th>
              <th scope="col">시장가격(원/kg)</th>
              <th scope="col">내부원가(원/kg)</th>
              <th scope="col">위험유형</th>
              <th scope="col">위험등급</th>
              <th scope="col">의사결정</th>
              <th scope="col">가격 출처</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in items" :key="r.risk_id" :class="{ 'is-selected': selected?.risk_id === r.risk_id }">
              <td data-label="관찰일">
                <button type="button" class="rk-link" :aria-current="selected?.risk_id === r.risk_id ? 'true' : undefined" @click="show(r)">{{ r.observed_date }}</button>
              </td>
              <td data-label="작물">{{ cropName(r.crop_id) }}</td>
              <td data-label="작형">{{ r.crop_cycle_id ?? '작물 단위' }}</td>
              <td data-label="시장가격(원/kg)">{{ fmtWon(r.market_price) }}</td>
              <td data-label="내부원가(원/kg)">{{ fmtWon(r.internal_cost_per_kg) }}</td>
              <td data-label="위험유형">{{ r.risk_type ? RISK_TYPE_LABEL[r.risk_type] : '-' }}</td>
              <td data-label="위험등급">
                <span v-if="r.risk_level" class="rk-level" :class="`rk-level--${r.risk_level.toLowerCase()}`">{{ RISK_LEVEL_LABEL[r.risk_level] }}</span>
                <template v-else>-</template>
              </td>
              <td data-label="의사결정">{{ r.decision_action ? DECISION_LABEL[r.decision_action] : '-' }}</td>
              <td data-label="가격 출처"><SourceBadge :source="r.source" /></td>
            </tr>
          </tbody>
        </table>
      </section>

      <div v-if="panel" class="rk-panel">
        <RiskDetailPanel v-if="panel.mode === 'view' && selected" :risk="selected" :crop-name="cropName(selected.crop_id)" :can-create="canCreate" @decide="panel = { mode: 'decision' }" @fix="panel = { mode: 'fix' }" @cancel="openCancel" />
        <RiskCreateForm v-else-if="panel.mode === 'create' && canCreate" :crops="crops" :cycles="cycles" :sources="sources" :farm="farm" :today="today" :online="online" :initial-crop-id="cropFilter" @saved="created" @cancel="backToView" />
        <RiskCorrectForm v-else-if="(panel.mode === 'fix' || panel.mode === 'decision') && selected && canCreate" :key="`${panel.mode}-${selected.risk_id}`" :risk="selected" :mode="panel.mode" :sources="sources" :farm="farm" :online="online" @saved="corrected" @cancel="backToView" />
      </div>
    </div>

    <ChangeConfirmDialog
      :open="cancelOpen"
      title="시장위험 기록 취소"
      confirm-label="기록 취소"
      danger
      message="기록 취소는 삭제가 아닙니다. 취소한 기록은 목록과 집계에서 빠지고, 이미 발송된 알림은 유지됩니다."
      :busy="cancelBusy"
      :error="cancelError"
      :network="cancelNetwork"
      :closed="cancelClosed"
      :closed-month="selected?.observed_date.slice(0, 7)"
      :closed-cycle-id="selected?.crop_cycle_id ?? undefined"
      :blocked="online ? '' : OFFLINE_REASON"
      @confirm="confirmCancel"
      @cancel="cancelOpen = false"
    />
  </div>
</template>
