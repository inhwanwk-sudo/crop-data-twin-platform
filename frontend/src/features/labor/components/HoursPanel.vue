<script setup lang="ts">
// @trace FR-LABOR-07
// 하루 환산 시간 (SCR-LABOR-01 secondary action, PATCH /farm-businesses/{id} labor_hours_per_day, 1~24, default 8; the API needs a reason).
// Who may use it (QA-D-064, ADR-0177 #5): ACCOUNT_MANAGE keeps the full farm call as before; a LABOR_MANAGE holder without ACCOUNT_MANAGE (FARM_MANAGER) reads
// GET /farm-businesses/{id}/labor-settings and saves labor_hours_per_day alone with reason + expected_updated_at. With neither, nothing is requested and the
// button stays visible but disabled with the reason.
import { ref, watch } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { getFarmHours, getLaborSettings, saveFarmHours, saveLaborSettings } from '../api'
import { describeError } from '../errors'
import { DEFAULT_HOURS_PER_DAY, validateHours } from '../rules'

const emit = defineEmits<{ hours: [value: number]; status: [text: string] }>()
const access = useAccessStore()
const DENIED = '하루 환산 시간은 인력 관리 또는 영농경영체 관리 권한이 있어야 확인·변경할 수 있습니다. 설정 전에는 기본 8시간으로 안내합니다.'

const stored = ref<number | null>(null)
const updatedAt = ref<string | null>(null)
const viaAccount = () => access.can('ACCOUNT_MANAGE')
const allowed = () => access.can('ACCOUNT_MANAGE') || access.can('LABOR_MANAGE')
const input = ref(String(DEFAULT_HOURS_PER_DAY))
const reason = ref('')
const errors = ref<Record<string, string>>({})
const banner = ref('')
const busy = ref(false)
const loadError = ref('')

async function load() {
  const farm = access.activeFarmId
  if (!farm || !allowed()) return
  loadError.value = ''
  try {
    if (viaAccount()) stored.value = await getFarmHours(farm)
    else {
      const s = await getLaborSettings(farm)
      stored.value = s.hours
      updatedAt.value = s.updatedAt
    }
    input.value = String(stored.value ?? DEFAULT_HOURS_PER_DAY)
    emit('hours', stored.value ?? DEFAULT_HOURS_PER_DAY)
  } catch (e) {
    loadError.value = describeError(e, []).banner
  }
}
watch(() => access.activeFarmId, () => void load(), { immediate: true })

async function save() {
  const farm = access.activeFarmId
  if (!farm) return
  errors.value = {}
  banner.value = ''
  const e: Record<string, string> = {}
  const h = validateHours(String(input.value))
  if (h) e.labor_hours_per_day = h
  if (reason.value.trim() === '') e.reason = '사유를 입력해 주세요.'
  errors.value = e
  if (Object.keys(e).length > 0) return
  busy.value = true
  try {
    if (viaAccount()) stored.value = await saveFarmHours(farm, Number(input.value), reason.value.trim())
    else {
      const s = await saveLaborSettings(farm, Number(input.value), reason.value.trim(), updatedAt.value)
      stored.value = s.hours
      updatedAt.value = s.updatedAt
    }
    const now = stored.value ?? Number(input.value)
    input.value = String(now)
    reason.value = ''
    emit('hours', now)
    emit('status', '하루 환산 시간을 저장했습니다.')
  } catch (err) {
    const v = describeError(err, ['labor_hours_per_day', 'reason'])
    errors.value = v.fields
    banner.value = v.banner
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="lb-box" aria-label="하루 환산 시간">
    <h2>하루 환산 시간</h2>
    <template v-if="allowed()">
      <p class="lb-hint">작업시간만 입력된 인력 투입은 이 시간으로 나누어 작업일수로 환산합니다(1~24시간). <template v-if="stored === null">아직 설정하지 않아 기본 8시간을 적용합니다.</template><template v-else>현재 설정: 하루 {{ stored }}시간.</template></p>
      <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>
      <form class="lb-row" novalidate @submit.prevent="save">
        <div class="form-field">
          <label class="form-label form-label--required" for="lb-hours">하루 환산 시간(시간)</label>
          <input id="lb-hours" v-model="input" class="form-control" :class="{ 'is-error': !!errors.labor_hours_per_day }" type="number" step="0.25" inputmode="decimal" aria-required="true" :aria-invalid="errors.labor_hours_per_day ? 'true' : undefined" :aria-describedby="errors.labor_hours_per_day ? 'lb-hours-error' : undefined" />
          <p v-if="errors.labor_hours_per_day" id="lb-hours-error" class="form-error-msg">{{ errors.labor_hours_per_day }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="lb-hours-reason">변경 사유</label>
          <input id="lb-hours-reason" v-model="reason" class="form-control" :class="{ 'is-error': !!errors.reason }" type="text" autocomplete="off" aria-required="true" :aria-invalid="errors.reason ? 'true' : undefined" :aria-describedby="errors.reason ? 'lb-hours-reason-error' : undefined" />
          <p v-if="errors.reason" id="lb-hours-reason-error" class="form-error-msg">{{ errors.reason }}</p>
        </div>
        <BaseButton type="submit" :loading="busy">하루 환산 시간 저장</BaseButton>
      </form>
      <ClosedAwareBanner v-if="banner" :text="banner" />
    </template>
    <template v-else>
      <p class="lb-hint">{{ DENIED }}</p>
      <div class="lb-actions"><BaseButton :disabled="true" :title="DENIED">하루 환산 시간 저장</BaseButton></div>
    </template>
  </section>
</template>
