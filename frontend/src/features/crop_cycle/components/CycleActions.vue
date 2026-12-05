<script setup lang="ts">
// @trace FR-CYCLE-03 FR-CYCLE-06 FR-CYCLE-07
// Actions of one crop cycle (screen spec Core v1.33 SCR-CYCLE-01 detail panel + SCR-CYCLE-02 Action table, ADR-0061):
//   Primary = the next step (작업 시작 / 수확 완료), 작형 중단 (중단(취소) or 실패, reason required), 정보 수정 (SCR-CYCLE-02 only).
// Every transition asks for a reason (the API requires one) and explains the effect first. A refused action stays visible
// but disabled with its reason; a role without CROP_CYCLE_UPDATE does not see the buttons (조회 전용 역할 sees them disabled).
// A 409 shows the spec text and a refresh action; a closed season shows the reopen request procedure (ADR-0043).
import { computed, ref, watch } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { transitionCycle } from '../api'
import { describeCycleError } from '../errors'
import { interruptReason, nextStep, targetEditReason } from '../rules'
import { STATUS_LABEL, type CycleRecord, type CycleStatus } from '../types'

const props = defineProps<{
  cycle: CycleRecord
  /** panel = SCR-CYCLE-01 side panel (상세 보기 link, 작형 중단 inline); detail = SCR-CYCLE-02 (더보기 menu). */
  variant: 'panel' | 'detail'
  canUpdate: boolean
  /** CONSULTANT: sees the actions disabled with the reason instead of not at all. */
  readOnlyRole: boolean
  /** The target edit form of SCR-CYCLE-02 is open: the reason boxes stay closed (one reason field at a time). */
  editing?: boolean
}>()
const emit = defineEmits<{ changed: [cycle: CycleRecord, message: string]; refresh: []; edit: []; opened: [] }>()

const READ_ONLY_REASON = '조회 전용 역할은 작형을 등록·수정할 수 없습니다.'
const sub = ref<null | 'next' | 'stop'>(null)
const more = ref(false)
const reason = ref('')
const stopTo = ref<'CANCELLED' | 'FAILED'>('CANCELLED')
const touched = ref(false)
const busy = ref(false)
const banner = ref('')
const serverReason = ref('')
const needsRefresh = ref(false)

const step = computed(() => nextStep(props.cycle.status))
const stopWhy = computed(() => interruptReason(props.cycle.status))
const editWhy = computed(() => targetEditReason(props.cycle.status))
const offered = computed(() => props.canUpdate || props.readOnlyRole)
const reasonError = computed(() => (touched.value && reason.value.trim() === '' ? '사유를 입력해 주세요.' : serverReason.value))
const detailPath = computed(() => `/crop-cycles/${encodeURIComponent(props.cycle.crop_cycle_id)}`)

function reset() {
  sub.value = null
  reason.value = ''
  touched.value = false
  banner.value = ''
  serverReason.value = ''
  needsRefresh.value = false
  stopTo.value = 'CANCELLED'
}
watch(() => props.cycle.crop_cycle_id + props.cycle.status, reset)
watch(() => props.editing, (v) => {
  if (v) reset()
})

function open(kind: 'next' | 'stop') {
  const same = sub.value === kind
  reset()
  if (!same) {
    sub.value = kind
    emit('opened')
  }
}

async function confirm() {
  const to: CycleStatus | undefined = sub.value === 'next' ? step.value?.to : stopTo.value
  touched.value = true
  if (!to || reason.value.trim() === '') return
  busy.value = true
  banner.value = ''
  serverReason.value = ''
  try {
    const updated = await transitionCycle(props.cycle.crop_cycle_id, to, reason.value.trim())
    const message = `작형 상태를 '${STATUS_LABEL[updated.status]}'(으)로 바꿨습니다.`
    reset()
    more.value = false
    emit('changed', updated, message)
  } catch (e) {
    const v = describeCycleError(e, ['reason', 'new_status'])
    serverReason.value = v.fields.reason ?? ''
    banner.value = v.banner || v.fields.new_status || ''
    needsRefresh.value = v.refresh
  } finally {
    busy.value = false
  }
}

function startEdit() {
  more.value = false
  reset()
  emit('edit')
}

const confirmLabel = computed(() => (sub.value === 'next' ? `${step.value?.label ?? ''} 확정` : '작형 중단 확정'))
</script>

<template>
  <div class="cyc-actions">
    <div class="cyc-buttons">
      <template v-if="offered">
        <BaseButton
          v-if="step"
          :disabled="!canUpdate"
          :title="!canUpdate ? READ_ONLY_REASON : undefined"
          :aria-expanded="canUpdate ? (sub === 'next' ? 'true' : 'false') : undefined"
          @click="open('next')"
        >
          {{ step.label }}
        </BaseButton>
      </template>
      <BaseButton v-if="variant === 'panel'" weight="outline" :to="detailPath">상세 보기</BaseButton>
      <template v-if="offered && variant === 'panel'">
        <BaseButton
          weight="outline"
          intent="danger"
          :disabled="!canUpdate || !!stopWhy"
          :title="!canUpdate ? READ_ONLY_REASON : (stopWhy ?? undefined)"
          :aria-expanded="canUpdate && !stopWhy ? (sub === 'stop' ? 'true' : 'false') : undefined"
          @click="open('stop')"
        >
          작형 중단
        </BaseButton>
      </template>
      <BaseButton v-if="offered && variant === 'detail'" weight="outline" :aria-expanded="more ? 'true' : 'false'" @click="more = !more">더보기</BaseButton>
    </div>

    <div v-if="offered && variant === 'detail' && more" class="cyc-more">
      <BaseButton weight="outline" :disabled="!canUpdate || !!editWhy" :title="!canUpdate ? READ_ONLY_REASON : (editWhy ?? undefined)" @click="startEdit">정보 수정</BaseButton>
      <BaseButton
        weight="outline"
        intent="danger"
        :disabled="!canUpdate || !!stopWhy"
        :title="!canUpdate ? READ_ONLY_REASON : (stopWhy ?? undefined)"
        :aria-expanded="canUpdate && !stopWhy ? (sub === 'stop' ? 'true' : 'false') : undefined"
        @click="open('stop')"
      >
        작형 중단
      </BaseButton>
    </div>

    <p v-if="offered && !canUpdate" class="cyc-hint">{{ READ_ONLY_REASON }}</p>
    <template v-else-if="offered">
      <p v-if="cycle.status === 'HARVESTED'" class="cyc-hint">정산 대기 중입니다. 시즌 마감은 마감 관리에서 진행합니다.</p>
      <p v-if="stopWhy && (variant === 'panel' || more)" class="cyc-hint">{{ stopWhy }}</p>
      <p v-if="editWhy && variant === 'detail' && more && stopWhy !== editWhy" class="cyc-hint">정보 수정: {{ editWhy }}</p>
    </template>

    <form v-if="sub && !editing" class="cyc-inline" novalidate @submit.prevent="confirm">
      <h3>{{ sub === 'next' ? `${step?.label} 확인` : '작형 중단 확인' }}</h3>
      <p v-if="sub === 'next' && step" class="cyc-hint">{{ step.explain }}</p>
      <template v-else>
        <p class="cyc-hint">중단은 삭제가 아닙니다. 작형은 상태값으로 남고 이력에 사유가 기록됩니다. 되돌릴 수 없습니다.</p>
        <fieldset class="cyc-fieldset">
          <legend>중단 유형</legend>
          <div class="cyc-radios">
            <label><input v-model="stopTo" type="radio" name="stop-to" value="CANCELLED" /> 중단(취소)</label>
            <label><input v-model="stopTo" type="radio" name="stop-to" value="FAILED" /> 실패</label>
          </div>
        </fieldset>
      </template>
      <div class="form-field">
        <label class="form-label form-label--required" for="cyc-reason">사유</label>
        <textarea
          id="cyc-reason"
          v-model="reason"
          class="form-control cyc-textarea"
          :class="{ 'is-error': !!reasonError }"
          rows="3"
          aria-required="true"
          :aria-invalid="reasonError ? 'true' : undefined"
          :aria-describedby="reasonError ? 'cyc-reason-error' : undefined"
        />
        <p v-if="reasonError" id="cyc-reason-error" class="form-error-msg">{{ reasonError }}</p>
      </div>
      <ClosedAwareBanner v-if="banner" :text="banner" />
      <div class="cyc-buttons cyc-buttons--end">
        <BaseButton v-if="needsRefresh" weight="outline" @click="emit('refresh')">새로고침</BaseButton>
        <BaseButton weight="outline" @click="reset">돌아가기</BaseButton>
        <BaseButton type="submit" :intent="sub === 'stop' ? 'danger' : 'neutral'" :loading="busy">{{ confirmLabel }}</BaseButton>
      </div>
    </form>
  </div>
</template>
