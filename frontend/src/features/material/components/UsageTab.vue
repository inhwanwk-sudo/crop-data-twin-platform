<script setup lang="ts">
// @trace FR-MATERIAL-01 FR-MATERIAL-02 FR-MATERIAL-03 FR-MATERIAL-07
// SCR-MATERIAL-01 투입 이력·자재비 구역: pick a crop cycle -> cost summary (FR-MATERIAL-03) and its work logs; pick a work log ->
// its material rows (GET /work-logs/{id}/materials, MATERIAL_VIEW), 자재 투입 추가 (MATERIAL_CREATE), 수정(정정) and 투입 취소
// (quantity 0 correction) with a reason. Not possible now = visible, disabled, with the reason (cancelled row, closed season,
// closed month learned from a 409). Price columns exist only for users who may see money (FR-AUTH-04).
import { computed, ref, watch } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { getCostSummary, listUsages, listWorkLogs } from '../api'
import { describeError } from '../errors'
import { formatNumber, priceTypeLabel, quantityText, typeLabel, usageActions } from '../rules'
import type { CostSummary, CycleOption, UsageRow, Warning, WorkLogOption } from '../types'
import CostSummaryView from './CostSummaryView.vue'
import UsageCorrectForm from './UsageCorrectForm.vue'
import UsageForm from './UsageForm.vue'

const props = defineProps<{ farm: string; withPrice: boolean; canCreate: boolean; cycles: CycleOption[] }>()
const emit = defineEmits<{ status: [message: string, warnings: Warning[]] }>()

const cycleId = ref('')
const logId = ref('')
const logs = ref<WorkLogOption[]>([])
const usages = ref<UsageRow[]>([])
const summary = ref<CostSummary | null>(null)
const summaryLoading = ref(false)
const summaryError = ref('')
const logsError = ref('')
const usageLoading = ref(false)
const usageError = ref('')
const selectedId = ref<string | null>(null)
const form = ref<null | 'add' | 'correct' | 'cancel'>(null)
const closedUsageIds = ref<Set<string>>(new Set())

const selected = computed(() => usages.value.find((u) => u.input_usage_id === selectedId.value) ?? null)
const cycleClosed = computed(() => props.cycles.find((c) => c.crop_cycle_id === cycleId.value)?.status === 'CLOSED')
const actions = computed(() => (selected.value ? usageActions(selected.value, { canCorrect: props.canCreate, cycleClosed: cycleClosed.value, periodClosed: closedUsageIds.value.has(selected.value.input_usage_id) }) : null))
const disabledReasons = computed(() => {
  const a = actions.value
  return a ? [...new Set(Object.values(a).filter((s) => s.visible && !s.enabled && s.reason).map((s) => s.reason))] : []
})
const logLabel = (l: WorkLogOption) => `${l.log_date} ${l.work_name ?? '작업'}`

async function loadCycle() {
  logId.value = ''
  usages.value = []
  selectedId.value = null
  form.value = null
  logs.value = []
  summary.value = null
  summaryError.value = ''
  logsError.value = ''
  if (!cycleId.value) return
  summaryLoading.value = true
  const id = cycleId.value
  const [s, l] = await Promise.allSettled([getCostSummary(id, props.farm), listWorkLogs(id, props.farm)])
  if (id !== cycleId.value) return
  if (s.status === 'fulfilled') summary.value = s.value
  else summaryError.value = describeError(s.reason, []).banner
  if (l.status === 'fulfilled') logs.value = l.value
  else logsError.value = describeError(l.reason, []).banner
  summaryLoading.value = false
}
async function loadUsages() {
  usageError.value = ''
  if (!logId.value) {
    usages.value = []
    return
  }
  usageLoading.value = true
  const id = logId.value
  try {
    const rows = await listUsages(id)
    if (id === logId.value) usages.value = rows
  } catch (e) {
    usageError.value = describeError(e, []).banner
  } finally {
    usageLoading.value = false
  }
}
async function refreshSummary() {
  if (!cycleId.value) return
  try {
    summary.value = await getCostSummary(cycleId.value, props.farm)
  } catch (e) {
    summaryError.value = describeError(e, []).banner
  }
}
watch(cycleId, () => void loadCycle())
watch(logId, () => {
  selectedId.value = null
  form.value = null
  void loadUsages()
})

async function afterSave(message: string, row: UsageRow) {
  form.value = null
  emit('status', message, row.warnings)
  await Promise.all([loadUsages(), refreshSummary()])
}
function pick(u: UsageRow) {
  selectedId.value = u.input_usage_id
  form.value = null
}
function periodClosed() {
  if (selected.value) closedUsageIds.value = new Set([...closedUsageIds.value, selected.value.input_usage_id])
}
const known = () => new Set(usages.value.map((u) => u.input_usage_id))
</script>

<template>
  <div class="mt-page">
    <form class="mt-filter" aria-label="투입 조회 조건" @submit.prevent>
      <div class="form-field">
        <label class="form-label" for="mt-u-cycle">작형</label>
        <select id="mt-u-cycle" v-model="cycleId" class="form-control">
          <option value="">작형 선택</option>
          <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="mt-u-log">작업일지</label>
        <select id="mt-u-log" v-model="logId" class="form-control" :disabled="!cycleId">
          <option value="">작업일지 선택</option>
          <option v-for="l in logs" :key="l.work_log_id" :value="l.work_log_id">{{ logLabel(l) }}</option>
        </select>
      </div>
    </form>
    <BaseBanner v-if="logsError" tone="danger">{{ logsError }}</BaseBanner>

    <CostSummaryView :summary="summary" :needs-cycle="!cycleId" :loading="summaryLoading" :error="summaryError" />

    <div class="mt-split">
      <div class="mt-main">
        <div class="mt-bar">
          <h2>투입 이력</h2>
          <BaseButton v-if="canCreate && logId" :aria-expanded="form === 'add' ? 'true' : 'false'" @click="form = form === 'add' ? null : 'add'; selectedId = null">자재 투입 추가</BaseButton>
        </div>
        <UsageForm v-if="form === 'add' && logId" label="자재 투입 추가" :work-log-id="logId" :with-price="withPrice" submit-label="투입 저장" saved-message="투입을 저장했습니다." :recheck="() => listUsages(logId)" :known-ids="known" show-close @saved="(r, m) => afterSave(m, r)" @close="form = null" />

        <section aria-label="투입 이력">
          <p v-if="!logId" class="mt-empty">작업일지를 선택하면 그 일지에 쓴 자재를 보여 줍니다.</p>
          <p v-else-if="usageLoading" class="mt-empty" aria-busy="true">불러오는 중입니다.</p>
          <BaseBanner v-else-if="usageError" tone="danger">{{ usageError }}</BaseBanner>
          <p v-else-if="usages.length === 0" class="mt-empty">이 작업일지에 기록된 자재가 없습니다.</p>
          <table v-else class="mt-table">
            <thead>
              <tr>
                <th scope="col">자재명</th>
                <th scope="col">대분류</th>
                <th scope="col" class="num">수량</th>
                <th v-if="withPrice" scope="col">단가 구분</th>
                <th v-if="withPrice" scope="col" class="num">단가</th>
                <th v-if="withPrice" scope="col" class="num">금액</th>
                <th scope="col" class="num">재고 차감</th>
                <th scope="col">상태</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="u in usages" :key="u.input_usage_id" :class="{ 'is-selected': u.input_usage_id === selectedId, 'is-cancelled': u.is_cancelled }">
                <td data-label="자재명"><button type="button" class="mt-link" :aria-current="u.input_usage_id === selectedId ? 'true' : undefined" @click="pick(u)">{{ u.material_name }}</button></td>
                <td data-label="대분류">{{ typeLabel(u.material_type) }}</td>
                <td data-label="수량" class="num">{{ quantityText(u.quantity, u.unit) }}</td>
                <td v-if="withPrice" data-label="단가 구분">{{ priceTypeLabel(u.unit_price_type) }}</td>
                <td v-if="withPrice" data-label="단가" class="num">{{ u.unit_price_amount === undefined ? '-' : formatNumber(u.unit_price_amount) }}</td>
                <td v-if="withPrice" data-label="금액" class="num">{{ u.total_cost_amount === undefined ? '-' : formatNumber(u.total_cost_amount) }}</td>
                <td data-label="재고 차감" class="num">{{ u.stock_qty === null ? '-' : formatNumber(u.stock_qty) }}</td>
                <td data-label="상태"><span class="mt-badge">{{ u.is_cancelled ? '취소(수량 0)' : '정상' }}</span></td>
              </tr>
            </tbody>
          </table>
        </section>
      </div>

      <section v-if="selected && actions" class="mt-panel" aria-label="투입 상세">
        <h2>{{ selected.material_name }}</h2>
        <dl class="mt-dl">
          <dt>대분류</dt>
          <dd>{{ typeLabel(selected.material_type) }}</dd>
          <dt>수량</dt>
          <dd>{{ quantityText(selected.quantity, selected.unit) }}</dd>
          <template v-if="selected.fertilizer_detail">
            <dt>성분비</dt>
            <dd>{{ selected.fertilizer_detail.npk_ratio ?? '-' }}</dd>
            <dt>시용 방법</dt>
            <dd>{{ selected.fertilizer_detail.application_method ?? '-' }}</dd>
          </template>
          <template v-if="selected.pesticide_detail">
            <dt>방제 대상</dt>
            <dd>{{ selected.pesticide_detail.target_pest ?? '-' }}</dd>
            <dt>희석 배수</dt>
            <dd>{{ selected.pesticide_detail.dilution_ratio ?? '-' }}</dd>
          </template>
          <template v-if="withPrice && selected.total_cost_amount !== undefined">
            <dt>금액</dt>
            <dd>{{ formatNumber(selected.total_cost_amount) }}원</dd>
          </template>
        </dl>
        <div class="mt-actions">
          <BaseButton v-if="actions.correct.visible" weight="outline" :disabled="!actions.correct.enabled" :title="actions.correct.reason || undefined" :aria-expanded="actions.correct.enabled ? (form === 'correct' ? 'true' : 'false') : undefined" @click="form = form === 'correct' ? null : 'correct'">수정</BaseButton>
          <BaseButton v-if="actions.cancel.visible" weight="outline" intent="danger" :disabled="!actions.cancel.enabled" :title="actions.cancel.reason || undefined" :aria-expanded="actions.cancel.enabled ? (form === 'cancel' ? 'true' : 'false') : undefined" @click="form = form === 'cancel' ? null : 'cancel'">투입 취소</BaseButton>
        </div>
        <p v-for="r in disabledReasons" :key="r" class="mt-hint">{{ r }}</p>
        <UsageCorrectForm v-if="form === 'correct' || form === 'cancel'" :key="`${form}-${selected.input_usage_id}`" :row="selected" :mode="form" :with-price="withPrice" @saved="(r, m) => afterSave(m, r)" @closed="periodClosed" @close="form = null" />
      </section>
    </div>
  </div>
</template>
