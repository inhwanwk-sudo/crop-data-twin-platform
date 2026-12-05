<script setup lang="ts">
// @trace FR-MATERIAL-08
// SCR-MATERIAL-01 안전재고 기준 구역: the baselines in force (GET /materials/safety-stocks), 기준 등록 for a new item, and 기준 수량
// 설정 (change = new row from today, old row closed, reason mandatory). No cancel action exists (API spec).
import { computed, onActivated, ref } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { getSafetyStocks } from '../api'
import { describeError } from '../errors'
import { formatNumber, typeLabel } from '../rules'
import type { SafetyRow } from '../types'
import SafetyForm from './SafetyForm.vue'

const props = defineProps<{ farm: string; today: string }>()
const emit = defineEmits<{ status: [message: string] }>()

const rows = ref<SafetyRow[]>([])
const loading = ref(true)
const loadError = ref('')
const selectedId = ref<string | null>(null)
const form = ref<null | 'create' | 'change'>(null)
const selected = computed(() => rows.value.find((r) => r.material_safety_stock_id === selectedId.value) ?? null)

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    rows.value = await getSafetyStocks(props.farm)
    if (selectedId.value && !rows.value.some((r) => r.material_safety_stock_id === selectedId.value)) selectedId.value = null
  } catch (e) {
    loadError.value = describeError(e, []).banner
  } finally {
    loading.value = false
  }
}
void load()
// KeepAlive keeps the section's state when another section is shown; coming back re-reads the server (the other sections change stock).
let first = true
onActivated(() => {
  if (first) first = false
  else void load()
})
function pick(r: SafetyRow) {
  selectedId.value = r.material_safety_stock_id
  form.value = null
}
async function saved(message: string) {
  form.value = null
  emit('status', message)
  await load()
}
</script>

<template>
  <div class="mt-page">
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>
    <div class="mt-split">
      <div class="mt-main">
        <div class="mt-bar">
          <span class="mt-hint">적용 중인 기준 {{ rows.length }}건</span>
          <BaseButton :aria-expanded="form === 'create' ? 'true' : 'false'" @click="form = form === 'create' ? null : 'create'">기준 등록</BaseButton>
        </div>
        <SafetyForm v-if="form === 'create'" label="기준 등록" :farm="farm" :today="today" @saved="saved" @close="form = null" />
        <section aria-label="안전재고 기준 목록">
          <p v-if="loading" class="mt-empty" aria-busy="true">불러오는 중입니다.</p>
          <p v-else-if="rows.length === 0 && !loadError" class="mt-empty">설정된 기준이 없습니다. 기준 등록으로 부족 알림 기준을 정해 주세요.</p>
          <table v-else-if="rows.length > 0" class="mt-table">
            <thead>
              <tr>
                <th scope="col">자재명</th>
                <th scope="col">대분류</th>
                <th scope="col">단위</th>
                <th scope="col" class="num">기준 수량</th>
                <th scope="col">적용 시작일</th>
                <th scope="col">적용 종료일</th>
                <th scope="col">변경 사유</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in rows" :key="r.material_safety_stock_id" :class="{ 'is-selected': r.material_safety_stock_id === selectedId }">
                <td data-label="자재명"><button type="button" class="mt-link" @click="pick(r)">{{ r.material_name }}</button></td>
                <td data-label="대분류">{{ typeLabel(r.material_type) }}</td>
                <td data-label="단위">{{ r.unit }}</td>
                <td data-label="기준 수량" class="num">{{ formatNumber(r.min_qty) }}</td>
                <td data-label="적용 시작일">{{ r.effective_start_date }}</td>
                <td data-label="적용 종료일">{{ r.effective_end_date ?? '적용 중' }}</td>
                <td data-label="변경 사유">{{ r.reason ?? '' }}</td>
              </tr>
            </tbody>
          </table>
        </section>
      </div>
      <section v-if="selected" class="mt-panel" aria-label="기준 상세">
        <h2>{{ selected.material_name }}</h2>
        <dl class="mt-dl">
          <dt>대분류</dt>
          <dd>{{ typeLabel(selected.material_type) }}</dd>
          <dt>단위</dt>
          <dd>{{ selected.unit }}</dd>
          <dt>기준 수량</dt>
          <dd>{{ formatNumber(selected.min_qty) }} {{ selected.unit }}</dd>
          <dt>적용 시작일</dt>
          <dd>{{ selected.effective_start_date }}</dd>
        </dl>
        <p class="mt-hint">기준 변경은 새 기준 행이 만들어지고 이전 행은 종료됩니다. 기준을 없애는 기능은 없습니다.</p>
        <div class="mt-actions">
          <BaseButton weight="outline" :aria-expanded="form === 'change' ? 'true' : 'false'" @click="form = form === 'change' ? null : 'change'">기준 수량 설정</BaseButton>
        </div>
        <SafetyForm v-if="form === 'change'" :key="selected.material_safety_stock_id" label="기준 수량 설정" :farm="farm" :today="today" :change-id="selected.material_safety_stock_id" :preset="{ material_type: selected.material_type, material_name: selected.material_name, unit: selected.unit, min_qty: String(selected.min_qty) }" locked @saved="saved" @close="form = null" />
      </section>
    </div>
  </div>
</template>
