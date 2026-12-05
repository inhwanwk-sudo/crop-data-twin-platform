<script setup lang="ts">
// @trace FR-GROW-02 FR-AUTH-04
// SCR-GROW-02 작형별 생육·수확·품질 요약 (PC, /growth/summary[?crop_cycle_id=]). Spec: screen design Extended v1.15 + API Extended v1.10 section 1 (GET /crop-cycles/{id}/growth-summary,
// GROWTH_VIEW). The growth series (chart of 초장·분얼수 + the data table + the stage timeline), the harvest totals and the quality summary sit side by side as a REFERENCE (not a forecast):
// every number is the server's value, nothing is calculated or predicted here. A card is shown only to a role holding its permission (GROWTH_VIEW / HARVEST_VIEW / QUALITY_VIEW, register
// GG-06). Harvest or quality without data is shown as 'none' (NULL-safe), never as an error. No money value exists on this screen. Read screen: offline is not supported (PC).
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import BaseButton from '@/components/BaseButton.vue'
import BaseBanner from '@/components/BaseBanner.vue'
import { useAccessStore } from '@/shell/access'
import { getSummary, listCycles } from '../api'
import { describeError } from '../errors'
import { REFERENCE_NOTE, RIPENING_LABEL, chartPoints, formatNum, lodgingLabel } from '../rules'
import type { CycleOption, GrowthSummary } from '../types'
import '../growth.css'

const access = useAccessStore()
const route = useRoute()
const router = useRouter()
const cycles = ref<CycleOption[]>([])
const cycleId = ref(typeof route.query.crop_cycle_id === 'string' ? route.query.crop_cycle_id : '')
const summary = ref<GrowthSummary | null>(null)
const loading = ref(false)
const banner = ref('')

const canHarvest = computed(() => access.can('HARVEST_VIEW'))
const canQuality = computed(() => access.can('QUALITY_VIEW'))
const qualityRoute = computed(() => router.resolve('/quality').matched.length > 0)
const none = (v: string | number | null): string => (v === null || v === '' ? '없음' : typeof v === 'number' ? formatNum(v) : v)

interface Chart {
  label: string
  unit: string
  points: Array<{ date: string; value: number; x: number; y: number }>
  min: number
  max: number
}
const W = 320
const H = 120
function chart(field: 'plant_height_cm' | 'tiller_count', label: string, unit: string): Chart {
  const raw = chartPoints(summary.value?.observations ?? [], field)
  const values = raw.map((p) => p.value)
  const min = values.length ? Math.min(...values) : 0
  const max = values.length ? Math.max(...values) : 0
  const span = max - min || 1
  const points = raw.map((p, i) => ({ ...p, x: 24 + (raw.length === 1 ? (W - 48) / 2 : (i * (W - 48)) / (raw.length - 1)), y: 12 + (H - 36) * (1 - (p.value - min) / span) }))
  return { label, unit, points, min, max }
}
const charts = computed<Chart[]>(() => [chart('plant_height_cm', '초장', 'cm'), chart('tiller_count', '분얼수', '개')])

async function load() {
  banner.value = ''
  summary.value = null
  if (!cycleId.value) return
  loading.value = true
  try {
    summary.value = await getSummary(cycleId.value)
  } catch (e) {
    banner.value = describeError(e, [], '조회').banner
  } finally {
    loading.value = false
  }
}
watch(cycleId, () => void load())
onMounted(async () => {
  try {
    if (access.activeFarmId) cycles.value = await listCycles(access.activeFarmId)
  } catch {
    banner.value = '작형 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 조회해 주세요.'
  }
  await load()
})
</script>

<template>
  <div class="growth-page">
    <h1>작형별 생육 요약</h1>
    <p class="growth-lead">같은 작형의 생육 추이·수확 합계·품질 요약을 나란히 봅니다. {{ REFERENCE_NOTE }}.</p>
    <BaseBanner v-if="banner" tone="danger">
      {{ banner }}
      <BaseButton weight="outline" @click="load()">다시 조회</BaseButton>
    </BaseBanner>

    <div class="growth-filter">
      <div class="form-field">
        <label class="form-label form-label--required" for="gs-cycle">작형</label>
        <select id="gs-cycle" v-model="cycleId" class="form-control">
          <option value="">작형 선택</option>
          <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
      </div>
      <div class="growth-actions">
        <RouterLink class="btn btn--outline btn--neutral btn--md" to="/growth">생육조사 현황으로</RouterLink>
        <RouterLink v-if="canHarvest" class="btn btn--outline btn--neutral btn--md" to="/harvest">수확 현황 보기</RouterLink>
        <RouterLink v-if="canQuality && qualityRoute" class="btn btn--outline btn--neutral btn--md" to="/quality">품질 현황 보기</RouterLink>
        <BaseButton v-else-if="canQuality" weight="outline" disabled title="품질 화면이 아직 제공되지 않습니다.">품질 현황 보기</BaseButton>
      </div>
    </div>

    <p v-if="!cycleId" class="growth-empty">작형을 선택해 주세요.</p>
    <p v-else-if="loading" class="growth-empty" aria-busy="true">불러오는 중입니다.</p>

    <div v-if="summary" class="gr-cards">
      <section class="growth-section" aria-label="생육 추이">
        <h2>생육 추이</h2>
        <p v-if="summary.observations.length === 0" class="growth-empty">생육조사 기록이 없습니다.</p>
        <template v-else>
          <template v-for="c in charts" :key="c.label">
            <svg v-if="c.points.length > 0" class="gr-chart" :viewBox="`0 0 ${W} ${H}`" role="img" :aria-label="`${c.label} 추이 그래프(${c.unit}), 최소 ${c.min}에서 최대 ${c.max}, 기록 ${c.points.length}건`">
              <polyline :points="c.points.map((p) => `${p.x},${p.y}`).join(' ')" />
              <circle v-for="p in c.points" :key="p.date" :cx="p.x" :cy="p.y" r="3"><title>{{ p.date }} {{ p.value }}{{ c.unit }}</title></circle>
              <text x="24" :y="H - 6">{{ c.points[0].date }}</text>
              <text :x="W - 24" :y="H - 6" text-anchor="end">{{ c.points[c.points.length - 1].date }}</text>
            </svg>
            <p v-else class="growth-hint">{{ c.label }} 기록이 없습니다.</p>
          </template>
          <div class="growth-scroll" tabindex="0" role="group" aria-label="생육조사 시계열 표(가로 스크롤)">
            <table class="growth-table" aria-label="생육조사 시계열">
              <thead>
                <tr>
                  <th scope="col">조사일</th>
                  <th scope="col">생육단계</th>
                  <th scope="col" class="num">초장(cm)</th>
                  <th scope="col" class="num">분얼수</th>
                  <th scope="col">엽색</th>
                  <th scope="col">출수일</th>
                  <th scope="col" class="num">출수율(%)</th>
                  <th scope="col">등숙상태</th>
                  <th scope="col">도복여부</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="o in summary.observations" :key="o.observation_id">
                  <td>{{ o.observed_date }}</td>
                  <td>{{ o.growth_stage_name || '-' }}</td>
                  <td class="num">{{ formatNum(o.plant_height_cm) }}</td>
                  <td class="num">{{ formatNum(o.tiller_count) }}</td>
                  <td>{{ o.leaf_color ?? '-' }}</td>
                  <td>{{ o.heading_date ?? '-' }}</td>
                  <td class="num">{{ formatNum(o.heading_rate_pct) }}</td>
                  <td>{{ o.ripening_status ? RIPENING_LABEL[o.ripening_status] : '-' }}</td>
                  <td>{{ lodgingLabel(o.lodging_yn) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
      </section>

      <section class="growth-section" aria-label="생육단계 타임라인">
        <h2>생육단계 타임라인</h2>
        <p v-if="summary.latest_by_stage.length === 0" class="growth-empty">단계별 기록이 없습니다.</p>
        <ol v-else class="growth-list">
          <li v-for="s in summary.latest_by_stage" :key="s.code ?? s.name">
            <strong>{{ s.name }}</strong> · {{ s.observed_date }}
            <span class="growth-hint">초장 {{ formatNum(s.plant_height_cm) }} · 분얼수 {{ formatNum(s.tiller_count) }} · 출수율 {{ formatNum(s.heading_rate_pct) }}</span>
          </li>
        </ol>
      </section>

      <section v-if="canHarvest" class="growth-section" aria-label="수확 합계">
        <h2>수확 합계</h2>
        <p v-if="!summary.harvest" class="growth-empty">수확 기록이 없습니다.</p>
        <dl v-else class="growth-cards">
          <div class="gr-kv"><dt>수확 횟수</dt><dd>{{ summary.harvest.harvest_count }}건</dd></div>
          <div class="gr-kv"><dt>수확 기간</dt><dd>{{ none(summary.harvest.period_start) }} ~ {{ none(summary.harvest.period_end) }}</dd></div>
          <div class="gr-kv"><dt>원물 수확량 합계</dt><dd>{{ none(summary.harvest.raw) }}</dd></div>
          <div class="gr-kv"><dt>건조 수량 합계</dt><dd>{{ none(summary.harvest.dried) }}</dd></div>
          <div class="gr-kv"><dt>가공 수량 합계</dt><dd>{{ none(summary.harvest.processed) }}</dd></div>
          <div class="gr-kv"><dt>상품 수량 합계</dt><dd>{{ none(summary.harvest.marketable) }}</dd></div>
          <div class="gr-kv"><dt>비상품 수량 합계</dt><dd>{{ none(summary.harvest.non_marketable) }}</dd></div>
        </dl>
      </section>

      <section v-if="canQuality" class="growth-section" aria-label="품질 요약">
        <h2>품질 요약</h2>
        <p v-if="!summary.quality" class="growth-empty">품질검사 기록이 없습니다.</p>
        <template v-else>
          <p class="growth-hint">검사 {{ summary.quality.test_count }}건 · 가장 최근 검사 기준</p>
          <dl v-if="summary.quality.latest" class="growth-cards">
            <div class="gr-kv"><dt>검사일</dt><dd>{{ none(summary.quality.latest.test_date) }}</dd></div>
            <div class="gr-kv"><dt>수분(%)</dt><dd>{{ none(summary.quality.latest.moisture_percent) }}</dd></div>
            <div class="gr-kv"><dt>불량률(%)</dt><dd>{{ none(summary.quality.latest.defect_rate) }}</dd></div>
            <div class="gr-kv"><dt>상품화율(%)</dt><dd>{{ none(summary.quality.latest.marketable_rate) }}</dd></div>
            <div class="gr-kv"><dt>완전미율(%)</dt><dd>{{ none(summary.quality.latest.whole_grain_rate) }}</dd></div>
            <div class="gr-kv"><dt>공식 등급</dt><dd>{{ none(summary.quality.latest.official_grade) }}</dd></div>
            <div class="gr-kv"><dt>거래처 등급</dt><dd>{{ none(summary.quality.latest.buyer_grade) }}</dd></div>
          </dl>
        </template>
      </section>
    </div>
  </div>
</template>
