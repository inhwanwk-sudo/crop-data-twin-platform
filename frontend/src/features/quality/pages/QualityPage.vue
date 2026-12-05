<script setup lang="ts">
// @trace FR-QUAL-01 FR-QUAL-02 FR-QUAL-03 FR-QUAL-05 FR-QUAL-06 FR-AUTH-25
// SCR-QUAL-01 품질검사 등록·현황·정정 (PC, /quality). Spec: screen design Extended v1.15 + API Extended v1.10 section 4. Pick a crop cycle -> KPI card (상품화율·불량률 from the HARVEST records, raw
// quantity as the denominator, ADR-0055) next to the test sample values shown apart as '참고(표본 기준)' -> registration form (harvest record, date, grades, measured values) -> list left / detail
// panel right. Row actions: 측정값 정정 (measured values only, reason; grades are read-only: they change through 등급 변경 요청 = SCR-QUAL-02), 품질검사 취소 (reason; never a delete; blocked
// while a grade change is pending). Grades whose criteria are not confirmed are marked (FR-QUAL-06). PC only, no offline (spec). A closed month answers 409 and the screen guides to the reopen request.
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import BaseButton from '@/components/BaseButton.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { useAccessStore } from '@/shell/access'
import { cancelTest, createTest, getRates, listCycles, listHarvests, listPending, listTests, loadGradeCodes, patchTest } from '../api'
import { describeError } from '../errors'
import {
  CREATE_FIELDS, FIX_FIELDS, UNCONFIRMED, blankCreateForm, fixFormFromTest, formatPct, gradeOptions, monthOf, toCreateBody, toPatchBody, todayKst, validateCreate, validateFix,
  type CodeLike, type CreateForm, type FixForm,
} from '../rules'
import type { CycleOption, GradeChange, GradeView, HarvestOption, QualityTest, Rates } from '../types'
import '../quality.css'

const access = useAccessStore()
const route = useRoute()
const today = todayKst()
const farm = computed(() => access.activeFarmId ?? '')
const canCreate = computed(() => access.can('QUALITY_CREATE'))

const cycles = ref<CycleOption[]>([])
const codes = ref<CodeLike[]>([])
const cycle = ref('')
const items = ref<QualityTest[]>([])
const rates = ref<Rates | null>(null)
const harvests = ref<HarvestOption[]>([])
const pending = ref<GradeChange[]>([])
const loaded = ref(false)
const loading = ref(false)
const banner = ref('')
const bannerNetworkRead = ref(false)
const closedMonth = ref('')
const status = ref('')
const selectedId = ref('')
const mode = ref<'none' | 'fix' | 'cancel'>('none')
const busy = ref(false)
const form = reactive<CreateForm>(blankCreateForm(today))
const formSubmitted = ref(false)
const formServer = ref<Record<string, string>>({})
const fix = reactive<FixForm>({ test_date: '', moisture_percent: '', defect_rate: '', marketable_rate: '', whole_grain_rate: '' })
const fixSubmitted = ref(false)
const fixServer = ref<Record<string, string>>({})
const reason = ref('')
const reasonError = ref('')

const official = computed(() => gradeOptions(codes.value, 'OFFICIAL'))
const buyer = computed(() => gradeOptions(codes.value, 'BUYER'))
const selected = computed(() => items.value.find((t) => t.quality_test_id === selectedId.value) ?? null)
const harvestDate = computed(() => harvests.value.find((h) => h.harvest_log_id === form.harvest_log_id)?.harvest_date ?? null)
const createErrors = computed(() => {
  const out: Record<string, string> = {}
  if (formSubmitted.value) Object.assign(out, validateCreate(form, { today, harvestDate: harvestDate.value }))
  for (const [k, v] of Object.entries(formServer.value)) if (!out[k]) out[k] = v
  return out
})
const fixErrors = computed(() => {
  const out: Record<string, string> = {}
  if (fixSubmitted.value) Object.assign(out, validateFix(fix, today))
  for (const [k, v] of Object.entries(fixServer.value)) if (!out[k]) out[k] = v
  return out
})
const pendingOf = (id: string) => pending.value.filter((c) => c.quality_test_id === id)
const hasPending = (id: string) => pendingOf(id).length > 0

function cancelBlocked(t: QualityTest): string {
  if (t.cancelled) return '취소된 검사는 처리할 수 없습니다.'
  if (hasPending(t.quality_test_id)) return '대기 중인 등급 변경 요청이 있어 취소할 수 없습니다. 먼저 승인 또는 반려해 주세요.'
  return ''
}
const fixBlocked = (t: QualityTest): string => (t.cancelled ? '취소된 검사는 처리할 수 없습니다.' : '')
const statusOf = (t: QualityTest) => (t.cancelled ? '취소됨' : hasPending(t.quality_test_id) ? '등급 변경 대기' : '정상')
const pct = (n: number | null) => (n === null ? '-' : String(n))

function resetMessages() {
  status.value = ''
  banner.value = ''
  closedMonth.value = ''
  bannerNetworkRead.value = false
}
function closePanel(clearSelection = false) {
  mode.value = 'none'
  reason.value = ''
  reasonError.value = ''
  fixSubmitted.value = false
  fixServer.value = {}
  if (clearSelection) selectedId.value = ''
}
function open(t: QualityTest) {
  closePanel()
  selectedId.value = t.quality_test_id
  resetMessages()
}
function start(m: 'fix' | 'cancel') {
  const t = selected.value
  if (!t) return
  closePanel()
  if (m === 'fix') Object.assign(fix, fixFormFromTest(t))
  mode.value = m
}
function replace(next: QualityTest) {
  const i = items.value.findIndex((t) => t.quality_test_id === next.quality_test_id)
  if (i >= 0) items.value[i] = next
}

async function loadRatesAndPending() {
  try {
    const [r, p] = await Promise.all([getRates(cycle.value, farm.value), listPending(farm.value)])
    rates.value = r
    pending.value = p.items
  } catch {
    /* the KPI card stays as it was; the list banner reports a failed list read */
  }
}
async function loadCycle() {
  resetMessages()
  closePanel(true)
  loaded.value = false
  items.value = []
  rates.value = null
  harvests.value = []
  if (!cycle.value || !farm.value) return
  loading.value = true
  try {
    const [list, r, p, h] = await Promise.all([
      listTests(cycle.value, farm.value),
      getRates(cycle.value, farm.value),
      listPending(farm.value),
      canCreate.value ? listHarvests(cycle.value) : Promise.resolve([] as HarvestOption[]),
    ])
    items.value = list.items
    rates.value = r
    pending.value = p.items
    harvests.value = h
    loaded.value = true
  } catch (e) {
    const v = describeError(e, [], '조회')
    banner.value = v.banner
    bannerNetworkRead.value = v.network
  } finally {
    loading.value = false
  }
}

function failCreate(e: unknown) {
  const v = describeError(e, [...CREATE_FIELDS], '저장')
  formServer.value = v.fields
  banner.value = v.banner
  closedMonth.value = v.closed ? monthOf(form.test_date) : ''
}
async function submitCreate() {
  if (busy.value || !cycle.value) return
  resetMessages()
  formSubmitted.value = true
  formServer.value = {}
  if (Object.keys(validateCreate(form, { today, harvestDate: harvestDate.value })).length > 0) return
  busy.value = true
  try {
    const saved = await createTest(toCreateBody(form, cycle.value), farm.value)
    items.value = [...items.value, saved].sort((a, b) => a.test_date.localeCompare(b.test_date))
    Object.assign(form, blankCreateForm(today))
    formSubmitted.value = false
    status.value = '품질검사를 등록했습니다.'
    await loadRatesAndPending()
  } catch (e) {
    failCreate(e)
  } finally {
    busy.value = false
  }
}

function failWrite(e: unknown, verb: string, known: string[]) {
  const v = describeError(e, [...known, 'reason'], verb)
  const { reason: r, ...rest } = v.fields
  fixServer.value = rest
  if (r) reasonError.value = r
  banner.value = v.banner
  closedMonth.value = v.closed && selected.value ? monthOf(selected.value.test_date) : ''
}
async function saveFix() {
  const t = selected.value
  if (!t || busy.value) return
  resetMessages()
  reasonError.value = ''
  fixServer.value = {}
  fixSubmitted.value = true
  if (Object.keys(validateFix(fix, today)).length > 0) return
  const body = toPatchBody(t, fix, reason.value)
  if (!body) {
    banner.value = '바뀐 내용이 없습니다. 수정한 뒤 저장해 주세요.'
    return
  }
  if (!reason.value.trim()) {
    reasonError.value = '정정 사유를 입력해 주세요.'
    return
  }
  busy.value = true
  try {
    replace(await patchTest(t.quality_test_id, body, farm.value))
    status.value = '측정값을 정정했습니다.'
    closePanel()
    await loadRatesAndPending()
  } catch (e) {
    failWrite(e, '저장', [...FIX_FIELDS])
  } finally {
    busy.value = false
  }
}
async function confirmCancel() {
  const t = selected.value
  if (!t || busy.value) return
  resetMessages()
  reasonError.value = ''
  if (!reason.value.trim()) {
    reasonError.value = '취소 사유를 입력해 주세요.'
    return
  }
  busy.value = true
  try {
    replace(await cancelTest(t.quality_test_id, reason.value.trim(), farm.value))
    status.value = '품질검사를 취소했습니다.'
    closePanel()
    await loadRatesAndPending()
  } catch (e) {
    failWrite(e, '취소', [])
  } finally {
    busy.value = false
  }
}

const gradeText = (g: GradeView | null) => (g ? g.detail_name : '-')

onMounted(async () => {
  try {
    const [c, g] = await Promise.all([farm.value ? listCycles(farm.value) : Promise.resolve([] as CycleOption[]), canCreate.value ? loadGradeCodes() : Promise.resolve([] as CodeLike[])])
    cycles.value = c
    codes.value = g
  } catch {
    banner.value = '작형·등급 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 열어 주세요.'
  }
  const wanted = typeof route.query.crop_cycle_id === 'string' ? route.query.crop_cycle_id : ''
  if (wanted && cycles.value.some((c) => c.crop_cycle_id === wanted)) {
    cycle.value = wanted
    await loadCycle()
  }
})
</script>

<template>
  <div class="q-page">
    <h1>품질 관리</h1>
    <p class="q-lead">수확 기록에 연결해 품질검사 결과를 등록하고 상품화율·불량률을 확인합니다. 등급 체계(대분류·상세코드)는 기준정보 코드 관리에서 시스템관리자가 관리합니다.</p>
    <p class="q-hint">등급별 정량 기준은 공식 기준서 확인 전까지 확정값이 아닙니다. 등급은 측정값으로 자동 판정하지 않고 사람이 선택합니다.</p>
    <p v-if="!canCreate" class="q-hint">조회 권한만 있어 등록·정정·취소는 할 수 없습니다.</p>
    <p v-if="status" class="q-status" role="status">{{ status }}</p>
    <ClosedAwareBanner v-if="banner" :text="banner" :month="closedMonth || undefined" :crop-cycle-id="closedMonth && selected ? selected.crop_cycle_id : closedMonth ? cycle : undefined">
      <BaseButton v-if="bannerNetworkRead" weight="outline" @click="loadCycle()">다시 조회</BaseButton>
    </ClosedAwareBanner>

    <div class="q-filter">
      <div class="form-field">
        <label class="form-label" for="q-cycle">작형</label>
        <select id="q-cycle" v-model="cycle" class="form-control" @change="loadCycle">
          <option value="">작형 선택</option>
          <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
      </div>
    </div>
    <p v-if="!cycle" class="q-empty">작형을 선택하면 품질검사 현황이 표시됩니다.</p>
    <p v-else-if="loading && !loaded" class="q-empty" aria-busy="true">불러오는 중입니다.</p>

    <template v-if="loaded">
      <section class="q-section" aria-label="상품화율·불량률 KPI">
        <h2>상품화율·불량률 (수확 기록 기준)</h2>
        <template v-if="rates">
          <p v-if="rates.kpi.null_reason === 'NO_HARVEST'" class="q-hint">수확 기록이 없어 상품화율·불량률을 산출할 수 없습니다.</p>
          <template v-else>
            <dl class="q-kpi">
              <div>
                <dt>상품화율</dt>
                <dd>{{ formatPct(rates.kpi.marketable_rate_pct) }}</dd>
              </div>
              <div>
                <dt>불량률</dt>
                <dd>{{ formatPct(rates.kpi.defect_rate_pct) }}</dd>
              </div>
            </dl>
            <p class="q-hint">수확 기록(원물) 기준입니다. 수확 기록의 원물 수확량을 분모로 하며 품질검사 표본 값과 섞지 않습니다.</p>
            <p v-if="rates.kpi.marketable_missing > 0 || rates.kpi.non_marketable_missing > 0" class="q-hint">상품량 미입력 {{ rates.kpi.marketable_missing }}건, 비상품량 미입력 {{ rates.kpi.non_marketable_missing }}건은 0으로 계산한 값입니다.</p>
          </template>
        </template>
      </section>
      <section class="q-section" aria-label="참고(표본 기준)">
        <h2>참고(표본 기준)</h2>
        <p class="q-hint">검사 표본 기준 값입니다. 상품화율·불량률 KPI에 합산하지 않습니다.</p>
        <template v-if="rates">
          <p v-if="rates.sample.test_count === 0" class="q-hint">검사 표본 값이 없습니다.</p>
          <template v-else>
            <p class="q-hint">검사 {{ rates.sample.test_count }}건</p>
            <dl class="q-kpi">
              <div>
                <dt>상품률 평균</dt>
                <dd>{{ formatPct(rates.sample.marketable_rate_avg) }}</dd>
              </div>
              <div>
                <dt>불량률 평균</dt>
                <dd>{{ formatPct(rates.sample.defect_rate_avg) }}</dd>
              </div>
              <div>
                <dt>완전미율 평균</dt>
                <dd>{{ formatPct(rates.sample.whole_grain_rate_avg) }}</dd>
              </div>
              <div>
                <dt>수분율 평균</dt>
                <dd>{{ formatPct(rates.sample.moisture_avg) }}</dd>
              </div>
            </dl>
          </template>
        </template>
      </section>

      <section v-if="canCreate" class="q-section" aria-label="품질검사 등록">
        <h2>품질검사 등록</h2>
        <form class="q-form" novalidate @submit.prevent="submitCreate">
          <div class="q-fields">
            <div class="form-field">
              <label class="form-label form-label--required" for="qc-harvest">수확 기록</label>
              <select id="qc-harvest" v-model="form.harvest_log_id" class="form-control" :aria-invalid="createErrors.harvest_log_id ? 'true' : undefined" :aria-describedby="createErrors.harvest_log_id ? 'qc-harvest-e' : undefined">
                <option value="">수확 기록 선택</option>
                <option v-for="h in harvests" :key="h.harvest_log_id" :value="h.harvest_log_id">{{ h.harvest_date }} (원물 {{ h.raw_harvest_qty }})</option>
              </select>
              <p v-if="createErrors.harvest_log_id" id="qc-harvest-e" class="form-error-msg">{{ createErrors.harvest_log_id }}</p>
            </div>
            <div class="form-field">
              <label class="form-label form-label--required" for="qc-date">검사일</label>
              <input id="qc-date" v-model="form.test_date" type="date" :max="today" class="form-control" :aria-invalid="createErrors.test_date ? 'true' : undefined" :aria-describedby="createErrors.test_date ? 'qc-date-e' : undefined" />
              <p v-if="createErrors.test_date" id="qc-date-e" class="form-error-msg">{{ createErrors.test_date }}</p>
            </div>
            <div class="form-field">
              <label class="form-label" for="qc-official">공식 등급</label>
              <select id="qc-official" v-model="form.official_grade_detail_id" class="form-control" :aria-invalid="createErrors.official_grade_detail_id ? 'true' : undefined" :aria-describedby="createErrors.official_grade_detail_id ? 'qc-official-e' : undefined">
                <option value="">선택 안 함</option>
                <option v-for="g in official" :key="g.id" :value="g.id">{{ g.label }}</option>
              </select>
              <p v-if="createErrors.official_grade_detail_id" id="qc-official-e" class="form-error-msg">{{ createErrors.official_grade_detail_id }}</p>
            </div>
            <div class="form-field">
              <label class="form-label" for="qc-buyer">거래처 등급</label>
              <select id="qc-buyer" v-model="form.buyer_grade_detail_id" class="form-control" :aria-invalid="createErrors.buyer_grade_detail_id ? 'true' : undefined" :aria-describedby="createErrors.buyer_grade_detail_id ? 'qc-buyer-e' : undefined">
                <option value="">선택 안 함</option>
                <option v-for="g in buyer" :key="g.id" :value="g.id">{{ g.label }}</option>
              </select>
              <p v-if="createErrors.buyer_grade_detail_id" id="qc-buyer-e" class="form-error-msg">{{ createErrors.buyer_grade_detail_id }}</p>
            </div>
            <div class="form-field">
              <label class="form-label form-label--required" for="qc-moisture">수분율(%)</label>
              <input id="qc-moisture" v-model="form.moisture_percent" type="text" inputmode="decimal" autocomplete="off" class="form-control" :aria-invalid="createErrors.moisture_percent ? 'true' : undefined" :aria-describedby="createErrors.moisture_percent ? 'qc-moisture-e' : undefined" />
              <p v-if="createErrors.moisture_percent" id="qc-moisture-e" class="form-error-msg">{{ createErrors.moisture_percent }}</p>
            </div>
            <div class="form-field">
              <label class="form-label" for="qc-defect">불량률(%) (검사 표본 기준)</label>
              <input id="qc-defect" v-model="form.defect_rate" type="text" inputmode="decimal" autocomplete="off" class="form-control" :aria-invalid="createErrors.defect_rate ? 'true' : undefined" :aria-describedby="createErrors.defect_rate ? 'qc-defect-e' : undefined" />
              <p v-if="createErrors.defect_rate" id="qc-defect-e" class="form-error-msg">{{ createErrors.defect_rate }}</p>
            </div>
            <div class="form-field">
              <label class="form-label" for="qc-marketable">상품률(%) (검사 표본 기준)</label>
              <input id="qc-marketable" v-model="form.marketable_rate" type="text" inputmode="decimal" autocomplete="off" class="form-control" :aria-invalid="createErrors.marketable_rate ? 'true' : undefined" :aria-describedby="createErrors.marketable_rate ? 'qc-marketable-e' : undefined" />
              <p v-if="createErrors.marketable_rate" id="qc-marketable-e" class="form-error-msg">{{ createErrors.marketable_rate }}</p>
            </div>
            <div class="form-field">
              <label class="form-label" for="qc-whole">완전미율(%)</label>
              <input id="qc-whole" v-model="form.whole_grain_rate" type="text" inputmode="decimal" autocomplete="off" class="form-control" :aria-invalid="createErrors.whole_grain_rate ? 'true' : undefined" :aria-describedby="createErrors.whole_grain_rate ? 'qc-whole-e' : undefined" />
              <p v-if="createErrors.whole_grain_rate" id="qc-whole-e" class="form-error-msg">{{ createErrors.whole_grain_rate }}</p>
            </div>
          </div>
          <div class="q-actions q-actions--end"><BaseButton type="submit" :disabled="busy">저장</BaseButton></div>
        </form>
      </section>

      <div class="q-split">
        <section class="q-section" aria-label="품질검사 목록">
          <h2>품질검사 목록</h2>
          <p v-if="items.length === 0" class="q-empty">이 작형에는 등록된 품질검사가 없습니다.{{ canCreate ? ' 위 등록 폼에서 등록해 주세요.' : '' }}</p>
          <div v-else class="q-scroll" tabindex="0" role="group" aria-label="품질검사 표(가로 스크롤)">
            <table class="q-table">
              <thead>
                <tr>
                  <th scope="col">검사일</th>
                  <th scope="col">공식 등급</th>
                  <th scope="col">거래처 등급</th>
                  <th scope="col" class="num">수분율(%)</th>
                  <th scope="col" class="num">불량률(%) 표본</th>
                  <th scope="col" class="num">상품률(%) 표본</th>
                  <th scope="col" class="num">완전미율(%)</th>
                  <th scope="col">상태</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="t in items" :key="t.quality_test_id" :class="{ 'is-cancelled': t.cancelled, 'is-selected': t.quality_test_id === selectedId }">
                  <td><button type="button" class="q-rowbtn" :aria-pressed="t.quality_test_id === selectedId ? 'true' : 'false'" @click="open(t)">{{ t.test_date }}</button></td>
                  <td>{{ gradeText(t.official_grade) }}<span v-if="t.official_grade && !t.official_grade.is_confirmed" class="q-badge"> {{ UNCONFIRMED }}</span></td>
                  <td>{{ gradeText(t.buyer_grade) }}<span v-if="t.buyer_grade && !t.buyer_grade.is_confirmed" class="q-badge"> {{ UNCONFIRMED }}</span></td>
                  <td class="num">{{ t.moisture_percent }}</td>
                  <td class="num">{{ pct(t.defect_rate) }}</td>
                  <td class="num">{{ pct(t.marketable_rate) }}</td>
                  <td class="num">{{ pct(t.whole_grain_rate) }}</td>
                  <td><span class="q-badge">{{ statusOf(t) }}</span></td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <section v-if="selected" class="q-section" aria-label="품질검사 상세">
          <h2>{{ selected.test_date }} 품질검사</h2>
          <dl class="q-dl">
            <dt>검사일</dt>
            <dd>{{ selected.test_date }}</dd>
            <dt>공식 등급</dt>
            <dd>{{ gradeText(selected.official_grade) }}<span v-if="selected.official_grade && !selected.official_grade.is_confirmed" class="q-badge"> {{ UNCONFIRMED }}</span></dd>
            <dt>거래처 등급</dt>
            <dd>{{ gradeText(selected.buyer_grade) }}<span v-if="selected.buyer_grade && !selected.buyer_grade.is_confirmed" class="q-badge"> {{ UNCONFIRMED }}</span></dd>
            <dt>수분율</dt>
            <dd>{{ selected.moisture_percent }}%</dd>
            <dt>불량률(표본)</dt>
            <dd>{{ selected.defect_rate === null ? '-' : selected.defect_rate + '%' }}</dd>
            <dt>상품률(표본)</dt>
            <dd>{{ selected.marketable_rate === null ? '-' : selected.marketable_rate + '%' }}</dd>
            <dt>완전미율</dt>
            <dd>{{ selected.whole_grain_rate === null ? '-' : selected.whole_grain_rate + '%' }}</dd>
            <dt>상태</dt>
            <dd>{{ statusOf(selected) }}<template v-if="selected.cancelled && selected.cancel_reason"> ({{ selected.cancel_reason }})</template></dd>
          </dl>
          <div v-if="canCreate" class="q-actions">
            <BaseButton :disabled="!!fixBlocked(selected) || mode === 'fix'" :title="fixBlocked(selected) || undefined" @click="start('fix')">측정값 정정</BaseButton>
            <BaseButton v-if="!selected.cancelled" weight="outline" :to="`/quality/grade-changes?test=${encodeURIComponent(selected.quality_test_id)}`">등급 변경 요청</BaseButton>
            <BaseButton weight="outline" :disabled="!!cancelBlocked(selected) || mode === 'cancel'" :title="cancelBlocked(selected) || undefined" @click="start('cancel')">품질검사 취소</BaseButton>
          </div>
          <p v-if="canCreate && cancelBlocked(selected)" class="q-reason">품질검사 취소: {{ cancelBlocked(selected) }}</p>

          <section v-if="mode === 'fix'" aria-label="측정값 정정">
            <form class="q-form" novalidate @submit.prevent="saveFix">
              <p class="q-hint">마감 전 기록만 정정할 수 있습니다. 정정 사유는 이력에 남습니다. 등급은 정정으로 바꿀 수 없습니다. 등급 변경 요청을 이용해 주세요.</p>
              <div class="q-fields">
                <div class="form-field">
                  <label class="form-label form-label--required" for="qf-date">검사일</label>
                  <input id="qf-date" v-model="fix.test_date" type="date" :max="today" class="form-control" :aria-invalid="fixErrors.test_date ? 'true' : undefined" :aria-describedby="fixErrors.test_date ? 'qf-date-e' : undefined" />
                  <p v-if="fixErrors.test_date" id="qf-date-e" class="form-error-msg">{{ fixErrors.test_date }}</p>
                </div>
                <div class="form-field">
                  <label class="form-label form-label--required" for="qf-moisture">수분율(%)</label>
                  <input id="qf-moisture" v-model="fix.moisture_percent" type="text" inputmode="decimal" autocomplete="off" class="form-control" :aria-invalid="fixErrors.moisture_percent ? 'true' : undefined" :aria-describedby="fixErrors.moisture_percent ? 'qf-moisture-e' : undefined" />
                  <p v-if="fixErrors.moisture_percent" id="qf-moisture-e" class="form-error-msg">{{ fixErrors.moisture_percent }}</p>
                </div>
                <div class="form-field">
                  <label class="form-label" for="qf-defect">불량률(%)</label>
                  <input id="qf-defect" v-model="fix.defect_rate" type="text" inputmode="decimal" autocomplete="off" class="form-control" :aria-invalid="fixErrors.defect_rate ? 'true' : undefined" :aria-describedby="fixErrors.defect_rate ? 'qf-defect-e' : undefined" />
                  <p v-if="fixErrors.defect_rate" id="qf-defect-e" class="form-error-msg">{{ fixErrors.defect_rate }}</p>
                </div>
                <div class="form-field">
                  <label class="form-label" for="qf-marketable">상품률(%)</label>
                  <input id="qf-marketable" v-model="fix.marketable_rate" type="text" inputmode="decimal" autocomplete="off" class="form-control" :aria-invalid="fixErrors.marketable_rate ? 'true' : undefined" :aria-describedby="fixErrors.marketable_rate ? 'qf-marketable-e' : undefined" />
                  <p v-if="fixErrors.marketable_rate" id="qf-marketable-e" class="form-error-msg">{{ fixErrors.marketable_rate }}</p>
                </div>
                <div class="form-field">
                  <label class="form-label" for="qf-whole">완전미율(%)</label>
                  <input id="qf-whole" v-model="fix.whole_grain_rate" type="text" inputmode="decimal" autocomplete="off" class="form-control" :aria-invalid="fixErrors.whole_grain_rate ? 'true' : undefined" :aria-describedby="fixErrors.whole_grain_rate ? 'qf-whole-e' : undefined" />
                  <p v-if="fixErrors.whole_grain_rate" id="qf-whole-e" class="form-error-msg">{{ fixErrors.whole_grain_rate }}</p>
                </div>
              </div>
              <div class="form-field">
                <label class="form-label form-label--required" for="qf-reason">정정 사유</label>
                <textarea id="qf-reason" v-model="reason" class="form-control" :class="{ 'is-error': !!reasonError }" rows="2" aria-required="true" :aria-invalid="reasonError ? 'true' : undefined" :aria-describedby="reasonError ? 'qf-reason-e' : undefined" @input="reasonError = ''" />
                <p v-if="reasonError" id="qf-reason-e" class="form-error-msg">{{ reasonError }}</p>
              </div>
              <div class="q-actions q-actions--end">
                <BaseButton weight="outline" @click="closePanel()">닫기</BaseButton>
                <BaseButton type="submit" :disabled="busy">정정 저장</BaseButton>
              </div>
            </form>
          </section>

          <section v-if="mode === 'cancel'" aria-label="품질검사 취소">
            <form class="q-form" novalidate @submit.prevent="confirmCancel">
              <p class="q-hint">취소한 검사는 목록에 취소됨으로 남고 표본 평균에서 빠집니다. 취소는 되돌릴 수 없습니다.</p>
              <div class="form-field">
                <label class="form-label form-label--required" for="qx-reason">취소 사유</label>
                <textarea id="qx-reason" v-model="reason" class="form-control" :class="{ 'is-error': !!reasonError }" rows="2" aria-required="true" :aria-invalid="reasonError ? 'true' : undefined" :aria-describedby="reasonError ? 'qx-reason-e' : undefined" @input="reasonError = ''" />
                <p v-if="reasonError" id="qx-reason-e" class="form-error-msg">{{ reasonError }}</p>
              </div>
              <div class="q-actions q-actions--end">
                <BaseButton weight="outline" @click="closePanel()">닫기</BaseButton>
                <BaseButton type="submit" :disabled="busy">취소 확정</BaseButton>
              </div>
            </form>
          </section>
        </section>
      </div>
    </template>
  </div>
</template>
