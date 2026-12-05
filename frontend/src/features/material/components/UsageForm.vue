<script setup lang="ts">
// @trace FR-MATERIAL-01 FR-MATERIAL-02 FR-MATERIAL-05 FR-AUTH-04
// One material row of a work log: POST /work-logs/{id}/materials. Used by SCR-MATERIAL-01 (투입 추가, PC) and by the mobile host
// page of SCR-WORK-M-01. Class is one of the four fixed values; the fertilizer / pesticide detail block follows the class
// (FR-MATERIAL-02). Without a price right (withPrice false: FIELD_WORKER) there is no price field and no price is sent
// (ADR-0176 section 2). A lost connection keeps every input; the retry first asks the server whether the lost attempt was saved
// (only when the user may read the list), so a retry cannot double-save. One request at a time.
import { reactive, ref } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { createUsage } from '../api'
import { describeError } from '../errors'
import { MATERIAL_TYPES, emptyUsage, usageBody, validateUsage, type FormErrors, type UsageForm } from '../rules'
import type { UsageRow } from '../types'

const props = defineProps<{
  label: string
  workLogId: string
  withPrice: boolean
  submitLabel: string
  savedMessage: string
  /** Reads the rows the server holds now (users with MATERIAL_VIEW); absent for FIELD_WORKER. */
  recheck?: () => Promise<UsageRow[]>
  /** Ids already known on screen: a row with another id and the same content is the lost attempt. */
  knownIds?: () => Set<string>
  showClose?: boolean
}>()
const emit = defineEmits<{ saved: [row: UsageRow, message: string]; close: [] }>()

const form = reactive<UsageForm>(emptyUsage())
const errors = ref<FormErrors<UsageForm>>({})
const banner = ref('')
const busy = ref(false)
let lostAttempt: { type: string; name: string; qty: number; unit: string } | null = null
const SHOWN = ['material_type', 'material_name', 'quantity', 'unit', 'unit_price_amount', 'npk_ratio', 'application_method', 'application_amount_per_area', 'target_pest', 'active_ingredient', 'phi_days', 'dilution_ratio']

function reset() {
  Object.assign(form, emptyUsage())
  errors.value = {}
  lostAttempt = null
}

async function savedEarlier(body: Record<string, unknown>): Promise<UsageRow | null> {
  if (!lostAttempt || !props.recheck) return null
  const mine = lostAttempt
  try {
    const known = props.knownIds?.() ?? new Set<string>()
    const rows = await props.recheck()
    return rows.find((r) => !known.has(r.input_usage_id) && !r.is_cancelled && r.material_type === mine.type && r.material_name === mine.name && r.quantity === mine.qty && r.unit === mine.unit && body.quantity === mine.qty) ?? null
  } catch {
    return null // cannot tell: send again (the server is the judge)
  }
}

async function submit() {
  banner.value = ''
  errors.value = validateUsage(form, props.withPrice)
  if (Object.keys(errors.value).length > 0 || busy.value) return
  busy.value = true
  try {
    const body = usageBody(form, props.withPrice)
    const earlier = await savedEarlier(body)
    const row = earlier ?? (await createUsage(props.workLogId, body))
    reset()
    emit('saved', row, props.savedMessage)
  } catch (e) {
    const v = describeError(e, props.withPrice ? SHOWN : SHOWN.filter((f) => f !== 'unit_price_amount'))
    if (v.network) lostAttempt = { type: form.material_type, name: form.material_name.trim(), qty: Number(form.quantity.replace(/,/g, '')), unit: form.unit.trim() }
    errors.value = v.fields as FormErrors<UsageForm>
    banner.value = v.banner
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <form class="mt-form" :aria-label="label" novalidate @submit.prevent="submit">
    <div class="form-field">
      <label class="form-label form-label--required" for="mt-u-class">대분류</label>
      <select id="mt-u-class" v-model="form.material_type" class="form-control" :class="{ 'is-error': !!errors.material_type }" aria-required="true" :aria-invalid="errors.material_type ? 'true' : undefined" :aria-describedby="errors.material_type ? 'mt-u-class-e' : undefined">
        <option value="">선택</option>
        <option v-for="[v, l] in MATERIAL_TYPES" :key="v" :value="v">{{ l }}</option>
      </select>
      <p v-if="errors.material_type" id="mt-u-class-e" class="form-error-msg">{{ errors.material_type }}</p>
    </div>
    <div class="form-field">
      <label class="form-label form-label--required" for="mt-u-name">자재명</label>
      <input id="mt-u-name" v-model="form.material_name" class="form-control" autocomplete="off" :class="{ 'is-error': !!errors.material_name }" aria-required="true" :aria-invalid="errors.material_name ? 'true' : undefined" :aria-describedby="errors.material_name ? 'mt-u-name-e' : undefined" />
      <p v-if="errors.material_name" id="mt-u-name-e" class="form-error-msg">{{ errors.material_name }}</p>
    </div>
    <div class="mt-row2">
      <div class="form-field">
        <label class="form-label form-label--required" for="mt-u-qty">사용량</label>
        <input id="mt-u-qty" v-model="form.quantity" class="form-control" inputmode="decimal" :class="{ 'is-error': !!errors.quantity }" aria-required="true" :aria-invalid="errors.quantity ? 'true' : undefined" :aria-describedby="errors.quantity ? 'mt-u-qty-e' : undefined" />
        <p v-if="errors.quantity" id="mt-u-qty-e" class="form-error-msg">{{ errors.quantity }}</p>
      </div>
      <div class="form-field">
        <label class="form-label form-label--required" for="mt-u-unit">단위</label>
        <input id="mt-u-unit" v-model="form.unit" class="form-control" :class="{ 'is-error': !!errors.unit }" aria-required="true" :aria-invalid="errors.unit ? 'true' : undefined" :aria-describedby="errors.unit ? 'mt-u-unit-e' : undefined" />
        <p v-if="errors.unit" id="mt-u-unit-e" class="form-error-msg">{{ errors.unit }}</p>
      </div>
    </div>
    <div v-if="withPrice" class="mt-row2">
      <div class="form-field">
        <label class="form-label" for="mt-u-ptype">단가 구분</label>
        <select id="mt-u-ptype" v-model="form.unit_price_type" class="form-control">
          <option value="ACTUAL">실거래 단가</option>
          <option value="STANDARD">표준 단가</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="mt-u-price">단가(원)</label>
        <input id="mt-u-price" v-model="form.unit_price_amount" class="form-control" inputmode="decimal" :class="{ 'is-error': !!errors.unit_price_amount }" :aria-invalid="errors.unit_price_amount ? 'true' : undefined" :aria-describedby="errors.unit_price_amount ? 'mt-u-price-e' : undefined" />
        <p v-if="errors.unit_price_amount" id="mt-u-price-e" class="form-error-msg">{{ errors.unit_price_amount }}</p>
      </div>
    </div>

    <fieldset v-if="form.material_type === 'FERTILIZER'" class="mt-form">
      <legend>비료 상세(선택)</legend>
      <div class="form-field">
        <label class="form-label" for="mt-u-npk">성분비(N-P-K)</label>
        <input id="mt-u-npk" v-model="form.npk_ratio" class="form-control" />
      </div>
      <div class="mt-row2">
        <div class="form-field">
          <label class="form-label" for="mt-u-method">시용 방법</label>
          <input id="mt-u-method" v-model="form.application_method" class="form-control" />
        </div>
        <div class="form-field">
          <label class="form-label" for="mt-u-area">면적당 시용량</label>
          <input id="mt-u-area" v-model="form.application_amount_per_area" class="form-control" inputmode="decimal" :class="{ 'is-error': !!errors.application_amount_per_area }" :aria-invalid="errors.application_amount_per_area ? 'true' : undefined" :aria-describedby="errors.application_amount_per_area ? 'mt-u-area-e' : undefined" />
          <p v-if="errors.application_amount_per_area" id="mt-u-area-e" class="form-error-msg">{{ errors.application_amount_per_area }}</p>
        </div>
      </div>
    </fieldset>
    <fieldset v-if="form.material_type === 'PESTICIDE'" class="mt-form">
      <legend>농약 상세(선택)</legend>
      <div class="mt-row2">
        <div class="form-field">
          <label class="form-label" for="mt-u-pest">방제 대상</label>
          <input id="mt-u-pest" v-model="form.target_pest" class="form-control" />
        </div>
        <div class="form-field">
          <label class="form-label" for="mt-u-active">유효성분</label>
          <input id="mt-u-active" v-model="form.active_ingredient" class="form-control" />
        </div>
      </div>
      <div class="mt-row2">
        <div class="form-field">
          <label class="form-label" for="mt-u-phi">안전사용기준(일)</label>
          <input id="mt-u-phi" v-model="form.phi_days" class="form-control" inputmode="numeric" :class="{ 'is-error': !!errors.phi_days }" :aria-invalid="errors.phi_days ? 'true' : undefined" :aria-describedby="errors.phi_days ? 'mt-u-phi-e' : undefined" />
          <p v-if="errors.phi_days" id="mt-u-phi-e" class="form-error-msg">{{ errors.phi_days }}</p>
        </div>
        <div class="form-field">
          <label class="form-label" for="mt-u-dil">희석 배수</label>
          <input id="mt-u-dil" v-model="form.dilution_ratio" class="form-control" />
        </div>
      </div>
    </fieldset>

    <ClosedAwareBanner v-if="banner" :text="banner" />
    <div class="mt-actions mt-actions--end">
      <button v-if="showClose" type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('close')">닫기</button>
      <button type="submit" class="btn btn--filled btn--neutral btn--lg" :disabled="busy" :aria-busy="busy ? 'true' : undefined">{{ submitLabel }}</button>
    </div>
  </form>
</template>
