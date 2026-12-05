<script setup lang="ts">
// @trace FR-CYCLE-01 FR-CYCLE-02 FR-CYCLE-04 FR-CYCLE-05 FR-CYCLE-07 FR-CYCLE-08
// SCR-CYCLE-02 작형 등록 (PC, DOM-03). Spec: screen design Core v1.33 + API Core v1.26 section 3, ADR-0050/0159.
// The five choices (재배연도·필지·작물·품종·재배방식) plus the optional 재배구획 and the targets. The identifier is composed by the
// server and only shown after registration (no input for it, FR-CYCLE-08); the format and the no-hyphen rule are explained
// before. The same combination is not refused: the server numbers it (작형 순번, FR-CYCLE-02). 기간·면적 중복 is the server's
// 409/422 and is shown under 계획 시작일 / 재배면적 (FR-CYCLE-05). Entry from SCR-FIELD-01 passes `?field_id=` (필지 미리 선택).
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import FormSelect from '@/features/master/components/FormSelect.vue'
import type { PlotRecord } from '@/features/field/types'
import type { Variety } from '@/features/master/types'
import { useAccessStore } from '@/shell/access'
import { createCycle } from '../api'
import CycleContext from '../components/CycleContext.vue'
import { describeCycleError } from '../errors'
import { loadChoices, loadPlotChoices, loadVarietyChoices, provisional, type Choices } from '../lookups'
import { buildCreateBody, emptyCycleForm, formatNumber, validateCycleForm, type CycleForm, type CycleFormErrors } from '../rules'
import '../crop_cycle.css'

const access = useAccessStore()
const route = useRoute()
const router = useRouter()

const form = reactive<CycleForm>(emptyCycleForm())
const choices = ref<Choices>({ fields: [], crops: [], cultivation: [] })
const plots = ref<PlotRecord[]>([])
const varieties = ref<Variety[]>([])
const clientErrors = ref<CycleFormErrors>({})
const serverErrors = ref<Record<string, string>>({})
const banner = ref('')
const loadError = ref('')
const busy = ref(false)

const KNOWN = ['field_id', 'field_plot_id', 'season_year', 'crop_id', 'variety_id', 'cultivation_type', 'planned_start_date', 'end_date', 'cultivation_area_m2', 'target_harvest_qty', 'target_revenue_amount']
const err = (k: keyof CycleForm): string | undefined => clientErrors.value[k] ?? serverErrors.value[k]
const state = (k: keyof CycleForm) => (err(k) ? 'error' : 'default')

const farmName = computed(() => access.activeFarm?.farm_name ?? '')
const fieldOptions = computed(() => choices.value.fields.map((f) => ({ value: f.field_id, label: `${f.name} (${f.field_code})` })))
const plotOptions = computed(() => plots.value.map((p) => ({ value: p.plot_id, label: `구획 ${p.plot_code}${p.plot_name ? ` · ${p.plot_name}` : ''} (${formatNumber(p.area_m2)}㎡)` })))
const cropOptions = computed(() => choices.value.crops.map((c) => ({ value: c.crop_id, label: c.name })))
const varietyOptions = computed(() => varieties.value.map((v) => ({ value: v.variety_id, label: `${v.variety_name}${provisional(v.review_status)}` })))
const cultivationOptions = computed(() => choices.value.cultivation.map((d) => ({ value: d.detail_code, label: `${d.detail_name}${provisional(d.review_status)}` })))

async function loadAll() {
  const farm = access.activeFarmId
  if (!farm) return
  loadError.value = ''
  try {
    choices.value = await loadChoices(farm)
    const pre = typeof route.query.field_id === 'string' ? route.query.field_id : ''
    if (pre && choices.value.fields.some((f) => f.field_id === pre)) form.field_id = pre
  } catch (e) {
    loadError.value = describeCycleError(e, []).banner
  }
}
watch(() => access.activeFarmId, () => void loadAll(), { immediate: true })

let plotToken = 0
watch(
  () => form.field_id,
  async (id) => {
    const mine = ++plotToken
    form.field_plot_id = ''
    plots.value = []
    if (!id) return
    try {
      const list = await loadPlotChoices(id)
      if (mine === plotToken) plots.value = list
    } catch {
      if (mine === plotToken) plots.value = [] // no plot list = the whole field (the optional choice just stays empty)
    }
  },
)
let varietyToken = 0
watch(
  () => form.crop_id,
  async (id) => {
    const mine = ++varietyToken
    form.variety_id = ''
    varieties.value = []
    if (!id) return
    try {
      const list = await loadVarietyChoices(id)
      if (mine === varietyToken) varieties.value = list
    } catch (e) {
      if (mine === varietyToken) banner.value = describeCycleError(e, []).banner
    }
  },
)

async function submit() {
  const farm = access.activeFarmId
  if (!farm) return
  clientErrors.value = validateCycleForm(form)
  serverErrors.value = {}
  banner.value = ''
  if (Object.keys(clientErrors.value).length > 0) return
  busy.value = true
  try {
    const created = await createCycle(farm, buildCreateBody(form))
    await router.push({ path: `/crop-cycles/${encodeURIComponent(created.crop_cycle_id)}`, query: { created: '1' } })
  } catch (e) {
    const v = describeCycleError(e, KNOWN)
    serverErrors.value = v.fields
    banner.value = v.banner
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="cyc-page">
    <h1>작형 등록</h1>
    <p class="cyc-lead">재배연도·필지·작물·품종·재배방식을 정해 계획 단계의 작형을 등록합니다. 목표값은 선택입니다.</p>
    <CycleContext :farm="farmName" />
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <form class="cyc-form" novalidate @submit.prevent="submit">
      <ClosedAwareBanner v-if="banner" :text="banner" />
      <div class="cyc-form__grid">
        <BaseInput id="cyc-year" v-model="form.season_year" label="재배연도" required inputmode="numeric" :maxlength="4" autocomplete="off" :state="state('season_year')" :error-message="err('season_year')" />
        <FormSelect id="cyc-field" v-model="form.field_id" label="필지" required placeholder="필지를 선택하세요" :options="fieldOptions" :error-message="err('field_id')" />
        <FormSelect
          id="cyc-plot"
          v-model="form.field_plot_id"
          label="재배구획"
          placeholder="구획 없음(필지 전체)"
          :options="plotOptions"
          :disabled="!form.field_id"
          :error-message="err('field_plot_id')"
          helper-text="구획을 지정하면 같은 구획 안에서 기간·면적 중복을 검증합니다."
        />
        <FormSelect id="cyc-crop" v-model="form.crop_id" label="작물" required placeholder="작물을 선택하세요" :options="cropOptions" :error-message="err('crop_id')" />
        <FormSelect id="cyc-variety" v-model="form.variety_id" label="품종" required placeholder="품종을 선택하세요" :options="varietyOptions" :disabled="!form.crop_id" :error-message="err('variety_id')" />
        <FormSelect id="cyc-ct" v-model="form.cultivation_type" label="재배방식" required placeholder="재배방식을 선택하세요" :options="cultivationOptions" :error-message="err('cultivation_type')" />

        <div class="form-field">
          <label class="form-label" for="cyc-start">계획 시작일</label>
          <input id="cyc-start" v-model="form.planned_start_date" class="form-control" :class="{ 'is-error': !!err('planned_start_date') }" type="date" :aria-invalid="err('planned_start_date') ? 'true' : undefined" :aria-describedby="err('planned_start_date') ? 'cyc-start-error' : undefined" />
          <p v-if="err('planned_start_date')" id="cyc-start-error" class="form-error-msg">{{ err('planned_start_date') }}</p>
        </div>
        <div class="form-field">
          <label class="form-label" for="cyc-end">종료 예정일</label>
          <input id="cyc-end" v-model="form.end_date" class="form-control" :class="{ 'is-error': !!err('end_date') }" type="date" :aria-invalid="err('end_date') ? 'true' : undefined" :aria-describedby="err('end_date') ? 'cyc-end-error' : undefined" />
          <p v-if="err('end_date')" id="cyc-end-error" class="form-error-msg">{{ err('end_date') }}</p>
        </div>
        <BaseInput
          id="cyc-area"
          v-model="form.cultivation_area_m2"
          label="재배면적(㎡)"
          inputmode="numeric"
          autocomplete="off"
          :state="state('cultivation_area_m2')"
          :error-message="err('cultivation_area_m2')"
          helper-text="비우면 필지(구획) 전체 면적으로 계산합니다. 기간이 겹치는 작형의 면적 합이 필지(구획) 면적을 넘을 수 없습니다."
        />
        <div class="cyc-wide cyc-help">기간과 면적은 같은 필지(구획) 안의 중복 검증(FR-CYCLE-05)에 쓰입니다. 날짜를 모르면 비워 두어도 등록할 수 있습니다.</div>
        <BaseInput id="cyc-target-qty" v-model="form.target_harvest_qty" label="목표수확량(kg)" inputmode="numeric" autocomplete="off" :state="state('target_harvest_qty')" :error-message="err('target_harvest_qty')" helper-text="선택. 계획 확정(작업 시작) 전까지 수정할 수 있습니다." />
        <BaseInput id="cyc-target-rev" v-model="form.target_revenue_amount" label="목표수익(원)" inputmode="numeric" autocomplete="off" :state="state('target_revenue_amount')" :error-message="err('target_revenue_amount')" helper-text="선택. 계획 확정(작업 시작) 전까지 수정할 수 있습니다." />
      </div>

      <section class="cyc-section cyc-idbox" aria-label="작형 식별자">
        <h2>작형 식별자</h2>
        <p class="cyc-help">등록하면 서버가 부여합니다(입력·수정 불가). 형식: 연도-필지코드-작물코드-품종코드-재배방식코드-순번(4자리).</p>
        <p class="cyc-help">각 코드에는 하이픈(-)을 쓸 수 없습니다. 같은 조합은 작형 순번으로 구분됩니다(0001, 0002 …).</p>
      </section>

      <div class="cyc-buttons cyc-buttons--end">
        <BaseButton weight="outline" to="/crop-cycles">취소</BaseButton>
        <BaseButton type="submit" :loading="busy">작형 만들기</BaseButton>
      </div>
    </form>
  </div>
</template>
