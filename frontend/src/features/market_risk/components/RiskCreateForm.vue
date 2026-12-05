<script setup lang="ts">
// @trace FR-RISK-01 FR-RISK-02 FR-RISK-04 FR-DATASRC-02
// SCR-RISK-01 registration form (screen design Extended v1.15 field table + HG-15/16/17). Crop (required) and cycle (optional: empty = crop level); the internal cost is PRE-FILLED from the
// server (cycle: its own cost; crop level: the production-weighted average of the cycles, with the number left out) and stays editable; the market price is typed in by hand (FR-RISK-03);
// the price source (registry, PROHIBITED not selectable) AND its memo are mandatory; the risk level is the user's choice (ADR-0056), the reference gap is only a preview (the server's value is
// shown after saving). A HIGH level asks for a confirmation ("알림이 발송됩니다"). ONLINE ONLY: offline the save button is disabled with the reason and everything typed stays. After an
// unanswered attempt the next save first looks for the record the attempt may have stored (the POST is not an Idempotency-Key API), so a retry never creates a second one.
import { computed, onMounted, reactive, ref, watch } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import FormSelect from '@/features/master/components/FormSelect.vue'
import type { Crop } from '@/features/master/types'
import { createRisk, cropUnitCost, cycleUnitCost, listRisks } from '../api'
import { describeError, OFFLINE_REASON } from '../errors'
import { DECISIONS, DECISION_LABEL, RISK_LEVELS, RISK_LEVEL_LABEL, RISK_TYPES, RISK_TYPE_LABEL, alertsOnSave, blankForm, createBody, fmtPct, parseAmount, previewGap, validateCreate } from '../rules'
import type { CycleOption, MarketRisk, Source } from '../types'
import ChangeConfirmDialog from './ChangeConfirmDialog.vue'
import DateField from './DateField.vue'
import SourcePicker from './SourcePicker.vue'

const props = defineProps<{ crops: Crop[]; cycles: CycleOption[]; sources: Source[]; farm: string | null; today: string; online: boolean; initialCropId?: string }>()
const emit = defineEmits<{ saved: [risk: MarketRisk]; cancel: [] }>()

const form = reactive(blankForm(props.today))
form.crop_id = props.initialCropId ?? ''
const submitted = ref(false)
const serverErrors = ref<Record<string, string>>({})
const banner = ref('')
const closed = ref(false)
const networkFailed = ref(false)
const saving = ref(false)
const confirmHigh = ref(false)
const costNote = ref('')
const costSeq = ref(0)
const known = ref<Set<string> | null>(null)
const attemptStartedAt = ref(0)
const headingRef = ref<HTMLElement | null>(null)

const KNOWN = ['crop_id', 'crop_cycle_id', 'observed_date', 'market_price', 'price_source', 'price_source_id', 'internal_cost_per_kg', 'target_price', 'risk_type', 'risk_level', 'decision_action', 'note']
const clientErrors = computed(() => validateCreate(form, props.today))
const shown = computed<Record<string, string>>(() => {
  const out: Record<string, string> = {}
  if (submitted.value) Object.assign(out, clientErrors.value)
  for (const [k, v] of Object.entries(serverErrors.value)) if (!out[k]) out[k] = v
  return out
})
const state = (k: string) => (shown.value[k] ? 'error' : 'default')
const cropOptions = computed(() => props.crops.filter((c) => !c.cancelled_at).map((c) => ({ value: c.crop_id, label: c.name })))
const cycleOptions = computed(() => props.cycles.filter((c) => c.crop_id === form.crop_id).map((c) => ({ value: c.crop_cycle_id, label: c.crop_cycle_id })))
const typeOptions = RISK_TYPES.map((t) => ({ value: t, label: RISK_TYPE_LABEL[t] }))
const levelOptions = RISK_LEVELS.map((l) => ({ value: l, label: RISK_LEVEL_LABEL[l] }))
const decisionOptions = DECISIONS.map((d) => ({ value: d, label: DECISION_LABEL[d] }))
const gap = computed(() => previewGap(parseAmount(form.market_price), parseAmount(form.internal_cost_per_kg), parseAmount(form.target_price)))
const gapText = computed(() => {
  const parts: string[] = []
  if (gap.value.cost_gap_pct !== null) parts.push(`시장가 대비 원가 ${fmtPct(gap.value.cost_gap_pct)}`)
  if (gap.value.target_gap_pct !== null) parts.push(`목표가 ${fmtPct(gap.value.target_gap_pct)}`)
  return parts.length > 0 ? `참고 차이율(미리보기): ${parts.join(' · ')}` : ''
})

// The crop chooses the cycles of the list; a cycle (or none) chooses which internal cost is pre-filled from the server.
watch(
  () => form.crop_id,
  () => {
    if (form.crop_cycle_id && !cycleOptions.value.some((c) => c.value === form.crop_cycle_id)) form.crop_cycle_id = ''
    void loadCost()
  },
)
watch(() => form.crop_cycle_id, () => void loadCost())
onMounted(() => {
  if (form.crop_id) void loadCost()
})

async function loadCost() {
  const seq = ++costSeq.value
  form.internal_cost_per_kg = ''
  costNote.value = ''
  if (!form.crop_id) return
  try {
    if (form.crop_cycle_id) {
      const c = await cycleUnitCost(form.crop_cycle_id, props.farm)
      if (seq !== costSeq.value) return
      form.internal_cost_per_kg = c.internal_cost_per_kg === null ? '' : String(c.internal_cost_per_kg)
      costNote.value = c.internal_cost_per_kg === null ? '이 작형은 상품 수량이 없어 내부원가를 계산하지 못했습니다. 직접 입력해 주세요.' : '작형 내부원가를 불러왔습니다(경영원가 기준). 수정할 수 있습니다.'
    } else {
      const c = await cropUnitCost(form.crop_id, props.farm)
      if (seq !== costSeq.value) return
      form.internal_cost_per_kg = c.internal_cost_per_kg === null ? '' : String(c.internal_cost_per_kg)
      const left = c.excluded_cycle_count > 0 ? ` 제외 작형 ${c.excluded_cycle_count}개(상품 수량 없음).` : ''
      costNote.value =
        c.internal_cost_per_kg === null
          ? '상품 수량이 있는 작형이 없어 작물 단위 내부원가를 계산하지 못했습니다. 직접 입력해 주세요.'
          : `작물 단위: 작형 원가의 생산량 가중평균(경영원가 기준)입니다.${left} 수정할 수 있습니다.`
    }
  } catch {
    if (seq === costSeq.value) costNote.value = '내부원가를 불러오지 못했습니다. 직접 입력할 수 있습니다.'
  }
}

function touchServer(f: string) {
  if (!serverErrors.value[f]) return
  const next = { ...serverErrors.value }
  delete next[f]
  serverErrors.value = next
}
watch(() => form.price_source_id, (id) => {
  touchServer('price_source_id')
  const s = props.sources.find((x) => x.source_id === id)
  if (s && form.price_source.trim() === '') form.price_source = s.source_name // the memo names the source by default; the user may refine it
})

const sameRecord = (r: MarketRisk): boolean =>
  r.observed_date === form.observed_date &&
  r.market_price === parseAmount(form.market_price) &&
  r.price_source_id === form.price_source_id &&
  r.risk_level === form.risk_level &&
  r.risk_type === form.risk_type &&
  (r.crop_cycle_id ?? '') === form.crop_cycle_id &&
  r.crop_id === form.crop_id
async function snapshot() {
  try {
    known.value = new Set((await listRisks(props.farm, { cropId: form.crop_id })).items.map((r) => r.risk_id))
  } catch {
    known.value = null
  }
}
/** The record an unanswered attempt may have stored: same content, and not there before the first attempt (or, without a snapshot, created since it). */
async function findStored(): Promise<MarketRisk | null> {
  const list = await listRisks(props.farm, { cropId: form.crop_id })
  return (
    list.items.find((r) => {
      if (!sameRecord(r)) return false
      if (known.value) return !known.value.has(r.risk_id)
      return r.created_at !== null && new Date(r.created_at).getTime() >= attemptStartedAt.value - 120_000
    }) ?? null
  )
}

function submit() {
  submitted.value = true
  banner.value = ''
  closed.value = false
  if (Object.keys(clientErrors.value).length > 0) return
  if (!props.online) return
  if (alertsOnSave(null, form.risk_level)) {
    confirmHigh.value = true
    return
  }
  void send()
}
function confirmed() {
  confirmHigh.value = false
  void send()
}

async function send() {
  saving.value = true
  banner.value = ''
  closed.value = false
  serverErrors.value = {}
  try {
    if (attemptStartedAt.value === 0) attemptStartedAt.value = Date.now()
    if (networkFailed.value) {
      const found = await findStored()
      if (found) {
        emit('saved', found)
        return
      }
      if (known.value === null) await snapshot() // nothing stored yet: from here on a stored record would be new
    } else if (known.value === null) await snapshot()
    const made = await createRisk(createBody(form), props.farm)
    emit('saved', made)
  } catch (e) {
    const v = describeError(e, KNOWN)
    serverErrors.value = v.fields
    banner.value = v.banner
    closed.value = v.closed
    networkFailed.value = v.network
  } finally {
    saving.value = false
  }
}
const closedMonth = computed(() => form.observed_date.slice(0, 7))
defineExpose({ headingRef })
</script>

<template>
  <form class="rk-form" aria-label="시장위험 기록 입력" novalidate @submit.prevent="submit">
    <h2 ref="headingRef" tabindex="-1">시장위험 기록</h2>
    <ClosedAwareBanner v-if="closed" :text="banner" :month="closedMonth" :crop-cycle-id="form.crop_cycle_id || undefined" />
    <BaseBanner v-else-if="banner" tone="danger">{{ banner }}</BaseBanner>
    <FormSelect id="rk-crop" v-model="form.crop_id" label="작물" required placeholder="작물을 선택하세요" :options="cropOptions" :error-message="shown.crop_id" />
    <FormSelect id="rk-cycle" v-model="form.crop_cycle_id" label="작형" placeholder="작물 단위(작형 선택 안 함)" :options="cycleOptions" helper-text="작형을 고르면 그 작형의 원가를, 비우면 같은 작물 작형의 가중평균 원가를 불러옵니다." />
    <DateField id="rk-date" v-model="form.observed_date" label="관찰일" required :max="today" :error-message="shown.observed_date" />
    <BaseInput id="rk-price" v-model="form.market_price" label="시장가격(원/kg)" required inputmode="text" :state="state('market_price')" :error-message="shown.market_price" helper-text="직접 확인한 시장가를 입력합니다(자동 수집 없음)." />
    <SourcePicker id="rk-source" v-model="form.price_source_id" label="가격 출처" required :sources="sources" :error-message="shown.price_source_id" />
    <BaseInput id="rk-source-memo" v-model="form.price_source" label="가격 출처 메모" required :maxlength="200" :state="state('price_source')" :error-message="shown.price_source" helper-text="어디서 확인한 시세인지 적습니다. 출처를 고르면 이름이 채워집니다." />
    <BaseInput id="rk-cost" v-model="form.internal_cost_per_kg" label="내부원가(원/kg)" inputmode="text" :state="state('internal_cost_per_kg')" :error-message="shown.internal_cost_per_kg" />
    <p v-if="costNote" class="rk-hint">{{ costNote }}</p>
    <BaseInput id="rk-target" v-model="form.target_price" label="목표가(원/kg)" inputmode="text" :state="state('target_price')" :error-message="shown.target_price" />
    <p v-if="gapText" class="rk-gap" aria-live="polite">{{ gapText }}</p>
    <FormSelect id="rk-type" v-model="form.risk_type" label="위험유형" required placeholder="선택" :options="typeOptions" :error-message="shown.risk_type" />
    <FormSelect id="rk-level" v-model="form.risk_level" label="위험등급" required placeholder="선택" :options="levelOptions" :error-message="shown.risk_level" helper-text="등급은 직접 고릅니다. 시장가 대비 차이율은 참고용입니다. 높음을 고르면 담당자에게 알림이 갑니다." />
    <FormSelect id="rk-decision" v-model="form.decision_action" label="의사결정" placeholder="아직 정하지 않음" :options="decisionOptions" :error-message="shown.decision_action" />
    <BaseInput id="rk-note" v-model="form.note" label="메모" :maxlength="2000" :state="state('note')" :error-message="shown.note" />
    <p v-if="!online" id="rk-offline" class="rk-notice" role="status">{{ OFFLINE_REASON }}</p>
    <div class="rk-form__actions">
      <BaseButton weight="outline" @click="emit('cancel')">취소</BaseButton>
      <BaseButton type="submit" :loading="saving" :disabled="!online" :aria-describedby="online ? undefined : 'rk-offline'">{{ networkFailed ? '다시 시도' : '저장' }}</BaseButton>
    </div>
  </form>
  <ChangeConfirmDialog
    :open="confirmHigh"
    title="높음 등급 저장 확인"
    confirm-label="확인하고 저장"
    :reason-required="false"
    message="위험등급이 '높음'이면 시장위험 알림 대상 담당자에게 알림이 발송됩니다. 저장하면 알림이 발송됩니다."
    @confirm="confirmed"
    @cancel="confirmHigh = false"
  />
</template>
