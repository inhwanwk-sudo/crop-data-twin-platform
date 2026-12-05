<script setup lang="ts">
// @trace FR-MATERIAL-01 FR-MATERIAL-02 FR-MATERIAL-03 FR-MATERIAL-04 FR-MATERIAL-05 FR-MATERIAL-07 FR-MATERIAL-08
// SCR-MATERIAL-01 자재 재고 관리 (PC, DOM-06). Spec: screen design Core v1.33 + API Core v1.26 section 6. Sections: 재고 (the spec
// screen: 좌 목록 · 우 상세 패널), 안전재고 기준, and 투입 이력·자재비 (usage correction FR-MATERIAL-07 and cost summary FR-MATERIAL-03,
// which the spec does not place on a screen of their own; recorded as a gap in RESULT-WO-225). Needs MATERIAL_MANAGE; the API judges.
import { computed, ref, watch } from 'vue'
import { useAccessStore } from '@/shell/access'
import { listCycles } from '../api'
import SafetyTab from '../components/SafetyTab.vue'
import StockTab from '../components/StockTab.vue'
import UsageTab from '../components/UsageTab.vue'
import { todayKst } from '../rules'
import type { CycleOption, Warning } from '../types'
import '../material.css'

const access = useAccessStore()
const today = todayKst()
const tabs = [
  ['stock', '재고'],
  ['safety', '안전재고 기준'],
  ['usage', '투입 이력·자재비'],
] as const
const current = ref<(typeof tabs)[number][0]>('stock')
const message = ref('')
const warnings = ref<Warning[]>([])
const cycles = ref<CycleOption[]>([])
const farm = computed(() => access.activeFarmId)
const withPrice = computed(() => access.can('COST_VIEW'))
const canCreate = computed(() => access.can('MATERIAL_CREATE'))

function onStatus(m: string, w: Warning[] = []) {
  message.value = m
  warnings.value = w
}
watch(current, () => onStatus(''))
watch(
  farm,
  async (f) => {
    cycles.value = []
    if (!f || !access.can('CROP_CYCLE_VIEW')) return
    try {
      cycles.value = (await listCycles(f)).sort((a, b) => b.crop_cycle_id.localeCompare(a.crop_cycle_id))
    } catch {
      cycles.value = [] // the cycle pickers stay empty; stock and safety work without them
    }
  },
  { immediate: true },
)
</script>

<template>
  <div v-if="farm" :key="farm" class="mt-page">
    <h1>자재 재고 관리</h1>
    <p class="mt-lead">자재 재고와 기준 수량(안전재고), 작업일지별 자재 투입과 자재비를 한 곳에서 관리합니다. 기준 수량보다 적은 자재는 '부족'으로 표시됩니다.</p>
    <div v-if="message" class="mt-status" role="status">
      <p>{{ message }}</p>
      <ul v-if="warnings.length > 0">
        <li v-for="w in warnings" :key="w.code">{{ w.message }}</li>
      </ul>
    </div>

    <div class="mt-tabs" role="tablist" aria-label="자재 화면 구역">
      <button
        v-for="[k, l] in tabs"
        :id="`mt-tab-${k}`"
        :key="k"
        type="button"
        role="tab"
        class="btn btn--md btn--neutral"
        :class="current === k ? 'btn--filled' : 'btn--outline'"
        :aria-selected="current === k ? 'true' : 'false'"
        :aria-controls="`mt-panel-${k}`"
        @click="current = k"
      >
        {{ l }}
      </button>
    </div>

    <div :id="`mt-panel-${current}`" role="tabpanel" :aria-labelledby="`mt-tab-${current}`">
      <KeepAlive>
        <StockTab v-if="current === 'stock'" :farm="farm" :today="today" :with-price="withPrice" :cycles="cycles" @status="onStatus" />
        <SafetyTab v-else-if="current === 'safety'" :farm="farm" :today="today" @status="(m) => onStatus(m)" />
        <UsageTab v-else :farm="farm" :with-price="withPrice" :can-create="canCreate" :cycles="cycles" @status="onStatus" />
      </KeepAlive>
    </div>
  </div>
</template>
