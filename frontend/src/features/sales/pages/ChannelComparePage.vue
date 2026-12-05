<script setup lang="ts">
// @trace FR-SALE-05
// SCR-SALE-03 채널별 순수익 비교 (PC, DOM-16). Spec: screen design Core v1.33 + API Core v1.26 (GET /sales-logs/channel-summary, SALES_VIEW). The figures
// (건수, 수량, 판매금액, 평균 단가, 정산 공제, 순수익) are the server's and are shown as received, in the server's order (net profit, largest first); the screen
// never recomputes them. No "vs last year" figure (ADR-0060). Cancelled sales are not in the comparison (ADR-0057, server side). A channel row opens that
// channel's sales on SCR-SALE-02. Needs SALES_VIEW; FIELD_WORKER holds none: nothing is requested.
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { getChannelSummary, listCycles } from '../api'
import { channelLabel, formatNumber } from '../rules'
import type { ChannelSummary, CycleOption } from '../types'
import '../sales.css'

const access = useAccessStore()
const router = useRouter()
const farm = computed(() => access.activeFarmId ?? '')
const cycles = ref<CycleOption[]>([])
const cycle = ref('')
const data = ref<ChannelSummary | null>(null)
const loading = ref(false)
const error = ref('')

if (farm.value && access.can('CROP_CYCLE_VIEW')) {
  listCycles(farm.value)
    .then((c) => (cycles.value = c.sort((a, b) => b.crop_cycle_id.localeCompare(a.crop_cycle_id))))
    .catch(() => (cycles.value = []))
}

const maxAbs = computed(() => Math.max(1, ...(data.value?.items ?? []).map((i) => Math.abs(i.net_amount))))
/** The profit screen is another work order: its route may not exist yet, then the action is shown disabled with the reason. */
const profitPath = computed(() => router.getRoutes().find((r) => r.meta.screenPrefix === 'SCR-PROFIT')?.path ?? null)

let token = 0
async function load() {
  data.value = null
  error.value = ''
  if (!cycle.value) return
  const mine = ++token
  loading.value = true
  try {
    const d = await getChannelSummary(cycle.value, farm.value)
    if (mine === token) data.value = d
  } catch {
    if (mine === token) error.value = '채널별 비교를 불러오지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요.'
  } finally {
    if (mine === token) loading.value = false
  }
}
function openChannel(code: string) {
  void router.push({ path: '/sales', query: { crop_cycle_id: cycle.value, channel: code } })
}
</script>

<template>
  <div v-if="farm" :key="farm" class="sl-page">
    <h1>채널별 순수익 비교</h1>
    <p class="sl-lead">판매 채널별로 판매금액에서 정산 공제를 뺀 순수익을 비교합니다. 취소된 판매는 포함하지 않습니다.</p>
    <p class="sl-context" aria-label="작형 맥락">{{ cycle || access.activeFarm?.farm_name }}</p>
    <div class="sl-nav">
      <BaseButton weight="outline" to="/sales">판매 목록</BaseButton>
      <template v-if="access.can('PROFIT_VIEW')">
        <BaseButton v-if="profitPath" weight="outline" :to="profitPath">손익 상세 보기</BaseButton>
        <template v-else>
          <BaseButton weight="outline" disabled aria-describedby="sl-profit-why">손익 상세 보기</BaseButton>
          <span id="sl-profit-why" class="sl-reason">손익 화면은 아직 제공되지 않습니다.</span>
        </template>
      </template>
    </div>

    <form class="sl-filter" aria-label="채널 비교 조건" @submit.prevent="load">
      <div class="form-field">
        <label class="form-label" for="sl-c-cycle">작형</label>
        <select id="sl-c-cycle" v-model="cycle" class="form-control" @change="load">
          <option value="">작형을 선택하세요</option>
          <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
      </div>
    </form>

    <BaseBanner v-if="error" tone="danger">
      {{ error }}
      <BaseButton weight="outline" @click="load">다시 시도</BaseButton>
    </BaseBanner>

    <p v-if="!cycle" class="sl-empty">작형을 선택하면 채널별 순수익을 비교할 수 있습니다.</p>
    <p v-else-if="loading" class="sl-empty" aria-busy="true">불러오는 중입니다.</p>
    <p v-else-if="data && data.items.length === 0" class="sl-empty">채널별 판매 기록이 없습니다.</p>

    <template v-if="data && data.items.length > 0">
      <section class="sl-sec" aria-label="순수익 막대">
        <h2>순수익 막대</h2>
        <ul class="sl-bars">
          <li v-for="i in data.items" :key="i.sales_channel">
            <span>{{ channelLabel(i.sales_channel) }}</span>
            <span class="sl-bar" :class="{ 'sl-bar--neg': i.net_amount < 0 }" :style="{ width: `${Math.max(1, (Math.abs(i.net_amount) / maxAbs) * 100)}%` }" aria-hidden="true" />
            <span>{{ formatNumber(i.net_amount) }}원</span>
          </li>
        </ul>
      </section>

      <section class="sl-sec" aria-label="채널별 비교">
        <h2>채널별 비교</h2>
        <table class="sl-table">
          <thead>
            <tr>
              <th scope="col">판매채널</th>
              <th scope="col" class="num">판매 건수</th>
              <th scope="col" class="num">판매수량</th>
              <th scope="col" class="num">판매금액</th>
              <th scope="col" class="num">평균 단가</th>
              <th scope="col" class="num">정산 공제</th>
              <th scope="col" class="num">순수익</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="i in data.items" :key="i.sales_channel">
              <td data-label="판매채널">
                <button type="button" class="sl-link" @click="openChannel(i.sales_channel)">{{ channelLabel(i.sales_channel) }}</button>
              </td>
              <td data-label="판매 건수" class="num">{{ formatNumber(i.sales_count) }}</td>
              <td data-label="판매수량" class="num">{{ formatNumber(i.sold_qty) }}</td>
              <td data-label="판매금액" class="num">{{ formatNumber(i.sales_amount) }}</td>
              <td data-label="평균 단가" class="num">{{ formatNumber(i.avg_unit_price) }}</td>
              <td data-label="정산 공제" class="num">{{ formatNumber(i.deduction_amount) }}</td>
              <td data-label="순수익" class="num">{{ formatNumber(i.net_amount) }}</td>
            </tr>
          </tbody>
        </table>
      </section>
    </template>
  </div>
</template>
