<script setup lang="ts">
// @trace FR-MATERIAL-01 FR-MATERIAL-02 FR-MATERIAL-05 FR-AUTH-04
// Material rows of a work log on the phone (SCR-WORK-M-01, material part; /m/work/:workLogId/materials). Host page for the
// reusable UsageForm: WO-223 (mobile work log) can embed the same component. One-handed field input: four fixed classes, large
// touch targets, the detail block follows the class. FIELD_WORKER has no price field and gets no list from the server (the list
// needs MATERIAL_VIEW), so the rows saved in this visit are shown from the save answers. A lost connection keeps the input.
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import { useAccessStore } from '@/shell/access'
import { listUsages } from '../api'
import UsageForm from '../components/UsageForm.vue'
import { describeError } from '../errors'
import { formatNumber, quantityText, typeLabel } from '../rules'
import type { UsageRow, Warning } from '../types'
import '../material.css'

const access = useAccessStore()
const route = useRoute()
const workLogId = computed(() => String(route.params.workLogId ?? ''))
const canView = computed(() => access.can('MATERIAL_VIEW'))
const withPrice = computed(() => access.can('COST_VIEW'))

const rows = ref<UsageRow[]>([])
const loadError = ref('')
const message = ref('')
const warnings = ref<Warning[]>([])

async function load() {
  loadError.value = ''
  if (!canView.value) return
  try {
    rows.value = await listUsages(workLogId.value)
  } catch (e) {
    loadError.value = describeError(e, []).banner
  }
}
void load()

async function onSaved(row: UsageRow, m: string) {
  message.value = m
  warnings.value = row.warnings
  if (canView.value) {
    try {
      rows.value = await listUsages(workLogId.value)
      return
    } catch {
      // the list could not be read again: show the saved row from the answer
    }
  }
  rows.value = [...rows.value.filter((r) => r.input_usage_id !== row.input_usage_id), row]
}
const knownIds = () => new Set(rows.value.map((r) => r.input_usage_id))
const detailText = (r: UsageRow) => [r.fertilizer_detail?.npk_ratio, r.fertilizer_detail?.application_method, r.pesticide_detail?.target_pest, r.pesticide_detail?.dilution_ratio].filter(Boolean).join(' / ')
</script>

<template>
  <div class="mt-page mt-mobile">
    <h1>자재 사용 기록</h1>
    <p class="mt-lead">이 작업일지에 쓴 자재를 한 줄씩 기록합니다. 대분류와 이름, 사용량, 단위만 입력하면 됩니다.</p>
    <div v-if="message" class="mt-status" role="status">
      <p>{{ message }}</p>
      <ul v-if="warnings.length > 0">
        <li v-for="w in warnings" :key="w.code">{{ w.message }}</li>
      </ul>
    </div>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <UsageForm label="자재 행 추가" :work-log-id="workLogId" :with-price="withPrice" submit-label="자재 행 저장" saved-message="자재 행을 저장했습니다." :recheck="canView ? () => listUsages(workLogId) : undefined" :known-ids="knownIds" @saved="onSaved" />

    <section :aria-label="canView ? '작업일지의 자재 행' : '이번에 저장한 자재'">
      <h2>{{ canView ? '작업일지의 자재 행' : '이번에 저장한 자재' }}</h2>
      <p v-if="rows.length === 0" class="mt-hint">아직 기록된 자재가 없습니다.</p>
      <table v-else class="mt-table">
        <thead>
          <tr>
            <th scope="col">자재명</th>
            <th scope="col">대분류</th>
            <th scope="col" class="num">사용량</th>
            <th scope="col">상세</th>
            <th v-if="withPrice" scope="col" class="num">금액</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in rows" :key="r.input_usage_id" :class="{ 'is-cancelled': r.is_cancelled }">
            <td data-label="자재명">{{ r.material_name }}</td>
            <td data-label="대분류">{{ typeLabel(r.material_type) }}</td>
            <td data-label="사용량" class="num">{{ r.is_cancelled ? '취소' : quantityText(r.quantity, r.unit) }}</td>
            <td data-label="상세">{{ detailText(r) }}</td>
            <td v-if="withPrice" data-label="금액" class="num">{{ r.total_cost_amount === undefined ? '-' : formatNumber(r.total_cost_amount) }}</td>
          </tr>
        </tbody>
      </table>
    </section>
  </div>
</template>
