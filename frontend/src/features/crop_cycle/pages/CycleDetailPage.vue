<script setup lang="ts">
// @trace FR-CYCLE-02 FR-CYCLE-03 FR-CYCLE-05 FR-CYCLE-06 FR-CYCLE-07 FR-CYCLE-08
// SCR-CYCLE-02 작형 상세 (PC, DOM-03). Spec: screen design Core v1.33 + API Core v1.26 section 3, ADR-0050/0061/0062.
// 작형 맥락 헤더, the server-composed identifier (read-only), the core attributes (read-only after registration: a change
// means a new cycle, FR-CYCLE-08), the two targets (editable only while the cycle is PLANNED, FR-CYCLE-07), the primary
// next step + [더보기] (정보 수정, 작형 중단), and the 상태 전이 이력. FIELD_WORKER gets assigned cycles only and never the
// target revenue (the server sends none; no field for it is rendered when it is missing).
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import { useAccessStore } from '@/shell/access'
import { getCycle, getHistory, patchCycle } from '../api'
import CycleActions from '../components/CycleActions.vue'
import CycleContext from '../components/CycleContext.vue'
import CycleHistory from '../components/CycleHistory.vue'
import { describeCycleError } from '../errors'
import { emptyBook, fieldName, loadNameBook, namesOf, provisional, type NameBook } from '../lookups'
import { buildTargetPatch, cycleTitle, formFromCycle, targetEditReason, validateTargetForm, type CycleForm, type CycleFormErrors } from '../rules'
import type { CycleRecord, HistoryRecord } from '../types'
import '../crop_cycle.css'

const access = useAccessStore()
const route = useRoute()

const cycle = ref<CycleRecord | null>(null)
const book = ref<NameBook>(emptyBook())
const loading = ref(true)
const loadError = ref('')
const status = ref(route.query.created === '1' ? '작형을 등록했습니다.' : '')
const editing = ref(false)
const busy = ref(false)
const banner = ref('')
const clientErrors = ref<CycleFormErrors>({})
const serverErrors = ref<Record<string, string>>({})
const reason = ref('')
const form = reactive<CycleForm>(formFromCycle(placeholderCycle()))
const historyOpen = ref(false)
const history = ref<HistoryRecord[]>([])
const historyLoading = ref(false)
const historyError = ref('')
const NO_NAME = '-'

function placeholderCycle(): CycleRecord {
  return {
    crop_cycle_id: '', farm_business_id: null, field_id: '', field_plot_id: null, plot_code: null, season_year: 0, crop_id: '', variety_id: null,
    cultivation_type: '', cycle_seq: 0, cultivation_area_m2: null, status: 'PLANNED', planned_start_date: null, actual_start_date: null, end_date: null,
    target_harvest_qty: null, target_revenue_amount: null, crop_code: '', variety_code: null, variety_review_status: null, cultivation_type_review_status: null,
  }
}

const READ_ONLY_REASON = '조회 전용 역할은 작형을 등록·수정할 수 없습니다.'
const canUpdate = computed(() => access.can('CROP_CYCLE_UPDATE'))
const canCreate = computed(() => access.can('CROP_CYCLE_CREATE'))
const readOnlyRole = computed(() => access.activeRoles.includes('CONSULTANT') && !canCreate.value && !canUpdate.value)
const farmName = computed(() => access.activeFarm?.farm_name ?? '')
const names = computed(() => (cycle.value ? namesOf(cycle.value, book.value) : {}))
const title = computed(() => (cycle.value ? cycleTitle(cycle.value, names.value) : ''))
const showRevenue = computed(() => cycle.value !== null && cycle.value.target_revenue_amount !== undefined)
const editWhy = computed(() => (cycle.value ? targetEditReason(cycle.value.status) : null))
const finished = computed(() => cycle.value !== null && ['CLOSED', 'CANCELLED', 'FAILED'].includes(cycle.value.status))
const lastReason = computed(() => {
  const c = cycle.value
  if (!c || !finished.value) return null
  return [...history.value].reverse().find((h) => h.new_status === c.status)?.reason ?? null
})
const err = (k: keyof CycleForm): string | undefined => clientErrors.value[k] ?? serverErrors.value[k]
const targetState = (k: keyof CycleForm) => (err(k) ? 'error' : editing.value ? 'default' : 'readonly')
const plotText = computed(() => (cycle.value?.plot_code ? `구획 ${cycle.value.plot_code}` : '(구획 없음)'))
const cultivationText = computed(() => `${names.value.cultivation ?? cycle.value?.cultivation_type ?? NO_NAME}${provisional(cycle.value?.cultivation_type_review_status)}`)
const varietyText = computed(() => `${names.value.variety ?? cycle.value?.variety_code ?? '미지정'}${provisional(cycle.value?.variety_review_status)}`)
const cropText = computed(() => names.value.crop ?? cycle.value?.crop_code ?? NO_NAME)
const fieldText = computed(() => (cycle.value ? (fieldName(cycle.value.field_id, book.value) ?? NO_NAME) : NO_NAME))

let loadToken = 0
async function load() {
  const id = String(route.params.cycleId ?? '')
  const mine = ++loadToken
  loading.value = true
  loadError.value = ''
  try {
    const c = await getCycle(id)
    const b = await loadNameBook({ master: access.can('CODE_MASTER_VIEW'), fields: access.can('FIELD_VIEW'), farmId: access.activeFarmId }, [c])
    if (mine !== loadToken) return
    cycle.value = c
    book.value = b
    Object.assign(form, formFromCycle(c))
    if (['CLOSED', 'CANCELLED', 'FAILED'].includes(c.status) || historyOpen.value) await loadHistory()
  } catch (e) {
    if (mine === loadToken) loadError.value = describeCycleError(e, []).banner
  } finally {
    if (mine === loadToken) loading.value = false
  }
}
onMounted(load)
watch(() => route.params.cycleId, (id) => {
  if (typeof id !== 'string' || id === cycle.value?.crop_cycle_id) return
  editing.value = false
  historyOpen.value = false
  history.value = []
  void load()
})

async function loadHistory() {
  const id = cycle.value?.crop_cycle_id
  if (!id) return
  historyLoading.value = true
  historyError.value = ''
  try {
    history.value = await getHistory(id)
  } catch (e) {
    historyError.value = describeCycleError(e, []).banner
  } finally {
    historyLoading.value = false
  }
}
async function toggleHistory() {
  historyOpen.value = !historyOpen.value
  if (historyOpen.value) await loadHistory()
}

function startEdit() {
  if (!cycle.value) return
  Object.assign(form, formFromCycle(cycle.value))
  reason.value = ''
  clientErrors.value = {}
  serverErrors.value = {}
  banner.value = ''
  status.value = ''
  editing.value = true
}
function cancelEdit() {
  editing.value = false
  if (cycle.value) Object.assign(form, formFromCycle(cycle.value))
  clientErrors.value = {}
  serverErrors.value = {}
  banner.value = ''
}

async function save() {
  const c = cycle.value
  if (!c) return
  clientErrors.value = validateTargetForm(form, reason.value, c)
  serverErrors.value = {}
  banner.value = ''
  if (Object.keys(clientErrors.value).length > 0) return
  const patch = buildTargetPatch(c, form, reason.value)
  if (Object.keys(patch).length === 0) {
    status.value = '변경된 내용이 없습니다.'
    editing.value = false
    return
  }
  busy.value = true
  try {
    cycle.value = await patchCycle(c.crop_cycle_id, patch)
    Object.assign(form, formFromCycle(cycle.value))
    status.value = '목표값을 수정했습니다.'
    editing.value = false
  } catch (e) {
    const v = describeCycleError(e, ['target_harvest_qty', 'target_revenue_amount', 'reason'])
    serverErrors.value = v.fields
    banner.value = v.banner
    if (v.refresh) await load()
  } finally {
    busy.value = false
  }
}

async function onChanged(updated: CycleRecord, message: string) {
  cycle.value = updated
  Object.assign(form, formFromCycle(updated))
  editing.value = false
  status.value = message
  if (historyOpen.value || ['CLOSED', 'CANCELLED', 'FAILED'].includes(updated.status)) await loadHistory()
}
async function onRefresh() {
  status.value = ''
  await load()
}
</script>

<template>
  <div class="cyc-page">
    <h1>작형 상세</h1>
    <div class="cyc-buttons">
      <BaseButton weight="outline" to="/crop-cycles">목록으로</BaseButton>
    </div>
    <p v-if="status" class="cyc-status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>
    <p v-if="loading && !cycle" class="cyc-empty" aria-busy="true">불러오는 중입니다.</p>

    <template v-if="cycle">
      <CycleContext :farm="farmName" :field="fieldText === NO_NAME ? null : fieldText" :title="title" :status="cycle.status" />

      <section class="cyc-section cyc-idbox" aria-label="작형 식별자">
        <h2>작형 식별자</h2>
        <p><code class="cyc-id">{{ cycle.crop_cycle_id }}</code></p>
        <p class="cyc-help">서버가 부여한 읽기 전용 값입니다. 핵심 속성은 등록 후 수정할 수 없습니다. 바꾸려면 새 작형을 만드세요.</p>
      </section>

      <form class="cyc-form" novalidate aria-label="작형 정보" @submit.prevent="save">
        <ClosedAwareBanner v-if="banner && editing" :text="banner" />
        <div class="cyc-form__grid">
          <BaseInput id="cyc-year" :model-value="String(cycle.season_year)" label="재배연도" state="readonly" />
          <BaseInput id="cyc-field" :model-value="fieldText" label="필지" state="readonly" />
          <BaseInput id="cyc-plot" :model-value="plotText" label="재배구획" state="readonly" />
          <BaseInput id="cyc-crop" :model-value="cropText" label="작물" state="readonly" />
          <BaseInput id="cyc-variety" :model-value="varietyText" label="품종" state="readonly" />
          <BaseInput id="cyc-ct" :model-value="cultivationText" label="재배방식" state="readonly" />
          <BaseInput id="cyc-start" :model-value="cycle.planned_start_date ?? '-'" label="계획 시작일" state="readonly" />
          <BaseInput id="cyc-end" :model-value="cycle.end_date ?? '-'" label="종료 예정일" state="readonly" />
          <BaseInput id="cyc-area" :model-value="cycle.cultivation_area_m2 === null ? '-' : String(cycle.cultivation_area_m2)" label="재배면적(㎡)" state="readonly" />
          <div />
          <BaseInput
            id="cyc-target-qty"
            v-model="form.target_harvest_qty"
            label="목표수확량(kg)"
            inputmode="numeric"
            autocomplete="off"
            :state="targetState('target_harvest_qty')"
            :error-message="err('target_harvest_qty')"
            :helper-text="editWhy ?? undefined"
          />
          <BaseInput
            v-if="showRevenue"
            id="cyc-target-rev"
            v-model="form.target_revenue_amount"
            label="목표수익(원)"
            inputmode="numeric"
            autocomplete="off"
            :state="targetState('target_revenue_amount')"
            :error-message="err('target_revenue_amount')"
            :helper-text="editWhy ?? undefined"
          />
        </div>
        <template v-if="editing">
          <BaseInput id="cyc-edit-reason" v-model="reason" label="수정 사유" required :state="err('reason') ? 'error' : 'default'" :error-message="err('reason')" helper-text="필수. 변경 이력(audit_log)에 사유로 남습니다." />
          <div class="cyc-buttons cyc-buttons--end">
            <BaseButton weight="outline" @click="cancelEdit">취소</BaseButton>
            <BaseButton type="submit" :loading="busy">저장</BaseButton>
          </div>
        </template>
      </form>

      <section class="cyc-section" aria-label="작형 처리">
        <p v-if="finished" class="cyc-hint">종료·취소·실패한 작형은 읽기 전용입니다. 마지막 변경 사유: {{ lastReason ?? '-' }}</p>
        <CycleActions
          variant="detail"
          :cycle="cycle"
          :can-update="canUpdate"
          :read-only-role="readOnlyRole"
          :editing="editing"
          @changed="onChanged"
          @refresh="onRefresh"
          @edit="startEdit"
          @opened="editing = false"
        />
        <div class="cyc-buttons">
          <BaseButton weight="outline" :aria-expanded="historyOpen ? 'true' : 'false'" @click="toggleHistory">상태 전이 이력</BaseButton>
        </div>
      </section>

      <CycleHistory v-if="historyOpen" :rows="history" :loading="historyLoading" :error="historyError" />
    </template>
  </div>
</template>
