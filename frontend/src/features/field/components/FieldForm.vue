<script setup lang="ts">
// @trace FR-FIELD-01 FR-FIELD-03 FR-FIELD-05
// SCR-FIELD-01 필지 등록/수정 폼 (상세 패널 안). Field names = API names (screen spec v1.33 field table).
// 필지코드 is shown read-only: the server numbers it (A01~Z99, PD-30) and the request never carries it.
// area_m2 / soil_type / irrigation_type have no PATCH path in API spec v1.26, so an edit shows them read-only.
import { computed, reactive, ref, watch } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import { DRAINAGE_LABEL, OWNERSHIP_LABEL, emptyFieldForm, formFromField, validateFieldForm, type FieldForm, type FieldFormErrors } from '../rules'
import type { Drainage, FieldRecord, Ownership } from '../types'

const props = defineProps<{
  mode: 'create' | 'edit'
  field?: FieldRecord
  busy: boolean
  /** Messages the server attached to fields (standard error model), keyed by form field. */
  serverErrors: Record<string, string>
  banner: string
}>()
const emit = defineEmits<{ submit: [form: FieldForm]; cancel: [] }>()

const form = reactive<FieldForm>(props.mode === 'edit' && props.field ? formFromField(props.field) : emptyFieldForm())
const clientErrors = ref<FieldFormErrors>({})
watch(
  () => props.field?.field_id,
  () => {
    Object.assign(form, props.mode === 'edit' && props.field ? formFromField(props.field) : emptyFieldForm())
    clientErrors.value = {}
  },
)

const edit = computed(() => props.mode === 'edit')
const err = (k: keyof FieldForm): string | undefined => clientErrors.value[k] ?? props.serverErrors[k]
const state = (k: keyof FieldForm) => (err(k) ? 'error' : 'default')
const lockedState = (k: keyof FieldForm) => (err(k) ? 'error' : edit.value ? 'locked' : 'default')
const NOT_EDITABLE = '등록 후에는 수정할 수 없습니다.'

function submit() {
  clientErrors.value = validateFieldForm(form, props.mode, props.field)
  if (Object.keys(clientErrors.value).length > 0) return
  emit('submit', { ...form })
}
const drainageOptions = Object.entries(DRAINAGE_LABEL) as Array<[Drainage, string]>
const ownershipOptions = Object.entries(OWNERSHIP_LABEL) as Array<[Ownership, string]>
</script>

<template>
  <form class="fld-form" novalidate @submit.prevent="submit">
    <h2 id="field-form-title" tabindex="-1" data-panel-heading>{{ edit ? '필지 수정' : '필지 등록' }}</h2>
    <BaseBanner v-if="banner" tone="danger">{{ banner }}</BaseBanner>

    <BaseInput
      id="f-field-code"
      label="필지코드"
      :model-value="edit && field ? field.field_code : '(등록 시 자동 부여)'"
      state="locked"
      locked-message="필지코드는 서버가 순서대로 부여하며 입력·수정할 수 없습니다."
    />
    <BaseInput id="f-name" v-model="form.name" label="필지명" required :state="state('name')" :error-message="err('name')" autocomplete="off" />

    <div class="form-field">
      <label class="form-label form-label--required" for="f-location">위치(좌표)</label>
      <textarea
        id="f-location"
        v-model="form.location_text"
        class="form-control"
        :class="{ 'is-error': !!err('location_text') }"
        rows="4"
        placeholder="126.46, 34.99"
        aria-required="true"
        :aria-invalid="err('location_text') ? 'true' : undefined"
        :aria-describedby="err('location_text') ? 'f-location-error f-location-helper' : 'f-location-helper'"
      />
      <p v-if="err('location_text')" id="f-location-error" class="form-error-msg">{{ err('location_text') }}</p>
      <p id="f-location-helper" class="form-helper">필지 모서리를 한 줄에 하나씩 "경도, 위도"로 적습니다. 마지막 점은 자동으로 닫힙니다(지도 입력은 지원 전).</p>
    </div>

    <BaseInput
      id="f-area"
      v-model="form.area_m2"
      label="면적(㎡)"
      required
      inputmode="numeric"
      :state="lockedState('area_m2')"
      :error-message="err('area_m2')"
      :locked-message="NOT_EDITABLE"
    />
    <BaseInput id="f-soil" v-model="form.soil_type" label="토양유형" required :state="lockedState('soil_type')" :error-message="err('soil_type')" :locked-message="NOT_EDITABLE" />
    <BaseInput id="f-irrigation" v-model="form.irrigation_type" label="관수방식" :state="lockedState('irrigation_type')" :error-message="err('irrigation_type')" :locked-message="NOT_EDITABLE" />

    <fieldset class="fld-fieldset">
      <legend class="form-label--required">소유형태</legend>
      <div class="fld-radios" role="radiogroup" aria-label="소유형태">
        <label v-for="[value, text] in ownershipOptions" :key="value">
          <input v-model="form.ownership_type" type="radio" name="ownership_type" :value="value" />
          {{ text }}
        </label>
      </div>
      <p v-if="err('ownership_type')" class="form-error-msg">{{ err('ownership_type') }}</p>
      <p v-if="form.ownership_type === 'LEASED'" class="form-helper">임대를 선택하면 저장 후 상세 패널의 '임대차 계약'에서 계약을 등록합니다.</p>
    </fieldset>

    <div class="form-field">
      <label class="form-label" for="f-drainage">배수상태</label>
      <select id="f-drainage" v-model="form.drainage_type" class="form-control" :aria-invalid="err('drainage_type') ? 'true' : undefined">
        <option value="">선택 안 함</option>
        <option v-for="[value, text] in drainageOptions" :key="value" :value="value">{{ text }}</option>
      </select>
      <p v-if="err('drainage_type')" class="form-error-msg">{{ err('drainage_type') }}</p>
    </div>

    <BaseInput id="f-address" v-model="form.address" label="주소" :state="state('address')" :error-message="err('address')" autocomplete="off" />
    <BaseInput id="f-lot" v-model="form.lot_number" label="지번" :state="state('lot_number')" :error-message="err('lot_number')" autocomplete="off" />
    <BaseInput v-if="edit" id="f-reason" v-model="form.reason" label="변경 사유" required :state="state('reason')" :error-message="err('reason')" helper-text="필수. 변경 이력(audit_log)에 사유로 남습니다." />

    <div class="fld-actions fld-actions--end">
      <BaseButton weight="outline" @click="emit('cancel')">취소</BaseButton>
      <BaseButton type="submit" :loading="busy">저장</BaseButton>
    </div>
  </form>
</template>
