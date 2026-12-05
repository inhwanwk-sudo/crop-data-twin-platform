<script setup lang="ts">
// @trace FR-RISK-02 FR-RISK-04 FR-DATASRC-02 FR-AUTH-25
// SCR-RISK-01 correction ("정정", mode fix: level, decision, memo, price, price source) and sales decision ("판매 결정 남기기", mode decision: only the decision and a memo; recording only, the sale
// itself is SCR-SALE-01). Both are a PATCH with the CHANGED fields and a mandatory reason: "변경 내용 확인" opens the before/after dialog (정정 사유 모달); a record that turns HIGH says that an alert
// goes out. A closed month ends in the reopen-request guidance instead of a generic failure. ONLINE ONLY: offline the dialog's confirm button is disabled with the reason, nothing typed is lost.
// After an unanswered attempt the retry first reads the record: if it already holds the intended values the earlier attempt succeeded and nothing is sent again.
import { computed, reactive, ref } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import FormSelect from '@/features/master/components/FormSelect.vue'
import { getRisk, patchRisk } from '../api'
import { describeError, OFFLINE_REASON } from '../errors'
import { DECISIONS, DECISION_LABEL, RISK_LEVELS, RISK_LEVEL_LABEL, alertsOnSave, changeRows, correctFormOf, correctionPatch, validateCorrection, type CorrectForm } from '../rules'
import type { MarketRisk, Source } from '../types'
import ChangeConfirmDialog from './ChangeConfirmDialog.vue'
import SourcePicker from './SourcePicker.vue'

const props = defineProps<{ risk: MarketRisk; mode: 'fix' | 'decision'; sources: Source[]; farm: string | null; online: boolean }>()
const emit = defineEmits<{ saved: [risk: MarketRisk]; cancel: [] }>()

const form = reactive<CorrectForm>(correctFormOf(props.risk))
const submitted = ref(false)
const info = ref('')
const open = ref(false)
const patch = ref<Record<string, unknown>>({})
const busy = ref(false)
const error = ref('')
const closed = ref(false)
const networkFailed = ref(false)
const serverErrors = ref<Record<string, string>>({})
const headingRef = ref<HTMLElement | null>(null)

const decisionMode = computed(() => props.mode === 'decision')
const title = computed(() => (decisionMode.value ? '판매 결정 기록' : '시장위험 기록 정정'))
const dialogTitle = computed(() => (decisionMode.value ? '판매 결정 기록 확인' : '정정 사유 확인'))
const confirmLabel = computed(() => (decisionMode.value ? '기록 저장' : '정정 저장'))
const levelOptions = RISK_LEVELS.map((l) => ({ value: l, label: RISK_LEVEL_LABEL[l] }))
const decisionOptions = DECISIONS.map((d) => ({ value: d, label: DECISION_LABEL[d] }))
const clientErrors = computed(() => (decisionMode.value ? (form.decision_action === '' ? { decision_action: '의사결정을 선택해 주세요.' } : {}) : validateCorrection(form)))
const shown = computed<Record<string, string>>(() => ({ ...serverErrors.value, ...(submitted.value ? clientErrors.value : {}) }))
const sourceName = (id: string) => props.sources.find((s) => s.source_id === id)?.source_name ?? '알 수 없는 출처'
const rows = computed(() => changeRows(props.risk, patch.value, sourceName))
const notice = computed(() => (alertsOnSave(props.risk.risk_level, patch.value.risk_level as string | undefined) ? "위험등급이 '높음'으로 바뀌어 담당자에게 알림이 발송됩니다." : ''))
const closedMonth = computed(() => props.risk.observed_date.slice(0, 7))

function review() {
  submitted.value = true
  info.value = ''
  error.value = ''
  closed.value = false
  if (Object.keys(clientErrors.value).length > 0) return
  // the decision form edits only the decision and the memo: everything else stays as it was
  const f: CorrectForm = decisionMode.value ? { ...correctFormOf(props.risk), decision_action: form.decision_action, note: form.note } : { ...form }
  const p = correctionPatch(props.risk, f)
  if (Object.keys(p).length === 0) {
    info.value = '변경한 내용이 없습니다.'
    return
  }
  patch.value = p
  networkFailed.value = false
  open.value = true
}
/** The record already holds every intended value: the earlier, unanswered attempt was applied. */
function holds(r: MarketRisk, p: Record<string, unknown>): boolean {
  const cur = r as unknown as Record<string, unknown>
  return Object.entries(p).every(([k, v]) => (cur[k] ?? null) === v)
}
async function confirm(reason: string) {
  busy.value = true
  error.value = ''
  try {
    if (networkFailed.value) {
      const now = await getRisk(props.risk.risk_id, props.farm)
      if (holds(now, patch.value)) {
        open.value = false
        emit('saved', now)
        return
      }
    }
    const saved = await patchRisk(props.risk.risk_id, patch.value, reason, props.farm)
    open.value = false
    emit('saved', saved)
  } catch (e) {
    const v = describeError(e, ['risk_level', 'decision_action', 'note', 'market_price', 'price_source_id', 'reason'])
    networkFailed.value = v.network
    if (v.closed) {
      open.value = false
      closed.value = true
      error.value = v.banner
    } else {
      // a field the form owns is shown at its field (dialog closes); everything else (reason, 409, network) stays in the dialog so the typed reason is kept
      const own = Object.keys(v.fields).filter((k) => k !== 'reason')
      if (own.length > 0) {
        serverErrors.value = v.fields
        open.value = false
        submitted.value = true
      }
      error.value = v.fields.reason ?? v.banner
    }
  } finally {
    busy.value = false
  }
}
defineExpose({ headingRef })
</script>

<template>
  <form class="rk-form" :aria-label="title" novalidate @submit.prevent="review">
    <h2 ref="headingRef" tabindex="-1">{{ title }}</h2>
    <ClosedAwareBanner v-if="closed" :text="error" :month="closedMonth" :crop-cycle-id="risk.crop_cycle_id ?? undefined" />
    <BaseBanner v-else-if="error && !open" tone="danger">{{ error }}</BaseBanner>
    <template v-if="decisionMode">
      <FormSelect id="rk-fix-decision" v-model="form.decision_action" label="의사결정" required placeholder="선택" :options="decisionOptions" :error-message="shown.decision_action" helper-text="판매 결정은 기록만 남깁니다. 실제 판매는 판매 관리에서 등록합니다." />
      <BaseInput id="rk-fix-note" v-model="form.note" label="메모" :maxlength="2000" :state="shown.note ? 'error' : 'default'" :error-message="shown.note" />
    </template>
    <template v-else>
      <FormSelect id="rk-fix-level" v-model="form.risk_level" label="위험등급" required :options="levelOptions" :error-message="shown.risk_level" />
      <FormSelect id="rk-fix-decision" v-model="form.decision_action" label="의사결정" placeholder="아직 정하지 않음" :options="decisionOptions" :error-message="shown.decision_action" />
      <BaseInput id="rk-fix-note" v-model="form.note" label="메모" :maxlength="2000" :state="shown.note ? 'error' : 'default'" :error-message="shown.note" />
      <BaseInput id="rk-fix-price" v-model="form.market_price" label="시장가격(원/kg)" required :state="shown.market_price ? 'error' : 'default'" :error-message="shown.market_price" />
      <SourcePicker id="rk-fix-source" v-model="form.price_source_id" label="가격 출처" required :sources="sources" :error-message="shown.price_source_id" />
    </template>
    <p v-if="info" class="rk-hint" role="status">{{ info }}</p>
    <div class="rk-form__actions">
      <BaseButton weight="outline" @click="emit('cancel')">취소</BaseButton>
      <BaseButton type="submit">변경 내용 확인</BaseButton>
    </div>
  </form>
  <ChangeConfirmDialog
    :open="open"
    :title="dialogTitle"
    :confirm-label="confirmLabel"
    :rows="rows"
    :notice="notice"
    :busy="busy"
    :error="open ? error : ''"
    :network="networkFailed"
    :blocked="online ? '' : OFFLINE_REASON"
    @confirm="confirm"
    @cancel="open = false"
  />
</template>
