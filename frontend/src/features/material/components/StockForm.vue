<script setup lang="ts">
// @trace FR-MATERIAL-04 FR-MATERIAL-05
// 입고 등록 / 구매·입고 등록 (SCR-MATERIAL-01): POST /materials/stock with txn_type PURCHASE or INBOUND. Inline form (no modal,
// ADR-0134). The item name is free text; a different spelling of an existing item (same normalised key) is only hinted.
import { computed, reactive, ref } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { postStock } from '../api'
import { describeError } from '../errors'
import { MATERIAL_TYPES, emptyInbound, inboundBody, similarSpelling, validateInbound, type FormErrors, type InboundForm } from '../rules'
import type { CycleOption, StockItem, Warning } from '../types'

const props = defineProps<{
  label: string
  farm: string
  today: string
  withPrice: boolean
  items: StockItem[]
  cycles: CycleOption[]
  preset?: Partial<InboundForm>
}>()
const emit = defineEmits<{ saved: [message: string, warnings: Warning[]]; close: [] }>()

const form = reactive<InboundForm>(emptyInbound(props.today, props.preset))
const errors = ref<FormErrors<InboundForm>>({})
const banner = ref('')
const busy = ref(false)
const KNOWN = ['material_type', 'material_name', 'txn_type', 'txn_qty', 'unit', 'unit_price_amount', 'txn_date', 'crop_cycle_id']
const hint = computed(() => similarSpelling(props.items, form.material_type, form.material_name))
const id = (n: string) => `mt-in-${props.label.length}-${n}`

async function submit() {
  banner.value = ''
  errors.value = validateInbound(form, props.today)
  if (Object.keys(errors.value).length > 0 || busy.value) return
  busy.value = true
  try {
    const saved = await postStock(inboundBody(props.farm, form, props.withPrice))
    emit('saved', form.txn_type === 'PURCHASE' ? '구매를 등록했습니다.' : '입고를 등록했습니다.', saved.warnings)
  } catch (e) {
    const v = describeError(e, KNOWN)
    errors.value = v.fields as FormErrors<InboundForm>
    banner.value = v.banner
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <form class="mt-form" :aria-label="label" novalidate @submit.prevent="submit">
    <div class="mt-row2">
      <div class="form-field">
        <label class="form-label form-label--required" :for="id('type')">거래구분</label>
        <select :id="id('type')" v-model="form.txn_type" class="form-control">
          <option value="PURCHASE">구매</option>
          <option value="INBOUND">입고</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label form-label--required" :for="id('class')">대분류</label>
        <select :id="id('class')" v-model="form.material_type" class="form-control" :class="{ 'is-error': !!errors.material_type }" aria-required="true" :aria-invalid="errors.material_type ? 'true' : undefined" :aria-describedby="errors.material_type ? id('class-e') : undefined">
          <option value="">선택</option>
          <option v-for="[v, l] in MATERIAL_TYPES" :key="v" :value="v">{{ l }}</option>
        </select>
        <p v-if="errors.material_type" :id="id('class-e')" class="form-error-msg">{{ errors.material_type }}</p>
      </div>
    </div>
    <div class="form-field">
      <label class="form-label form-label--required" :for="id('name')">자재명</label>
      <input :id="id('name')" v-model="form.material_name" class="form-control" :class="{ 'is-error': !!errors.material_name }" list="mt-name-list" autocomplete="off" aria-required="true" :aria-invalid="errors.material_name ? 'true' : undefined" :aria-describedby="errors.material_name ? id('name-e') : undefined" />
      <datalist id="mt-name-list">
        <option v-for="i in items" :key="`${i.material_type}|${i.material_name_key}|${i.unit}`" :value="i.material_name" />
      </datalist>
      <p v-if="errors.material_name" :id="id('name-e')" class="form-error-msg">{{ errors.material_name }}</p>
      <p v-else-if="hint" class="mt-hint">같은 품목으로 보이는 기존 표기가 있습니다: '{{ hint }}'. 기존 표기를 쓰면 재고가 한 줄로 관리됩니다(그대로 저장도 가능합니다).</p>
    </div>
    <div class="mt-row2">
      <div class="form-field">
        <label class="form-label form-label--required" :for="id('qty')">수량</label>
        <input :id="id('qty')" v-model="form.txn_qty" class="form-control" inputmode="decimal" :class="{ 'is-error': !!errors.txn_qty }" aria-required="true" :aria-invalid="errors.txn_qty ? 'true' : undefined" :aria-describedby="errors.txn_qty ? id('qty-e') : undefined" />
        <p v-if="errors.txn_qty" :id="id('qty-e')" class="form-error-msg">{{ errors.txn_qty }}</p>
      </div>
      <div class="form-field">
        <label class="form-label form-label--required" :for="id('unit')">단위</label>
        <input :id="id('unit')" v-model="form.unit" class="form-control" :class="{ 'is-error': !!errors.unit }" aria-required="true" :aria-invalid="errors.unit ? 'true' : undefined" :aria-describedby="errors.unit ? id('unit-e') : undefined" />
        <p v-if="errors.unit" :id="id('unit-e')" class="form-error-msg">{{ errors.unit }}</p>
      </div>
    </div>
    <div class="mt-row2">
      <div v-if="withPrice" class="form-field">
        <label class="form-label" :for="id('price')">단가(원)</label>
        <input :id="id('price')" v-model="form.unit_price_amount" class="form-control" inputmode="decimal" :class="{ 'is-error': !!errors.unit_price_amount }" :aria-invalid="errors.unit_price_amount ? 'true' : undefined" :aria-describedby="errors.unit_price_amount ? id('price-e') : undefined" />
        <p v-if="errors.unit_price_amount" :id="id('price-e')" class="form-error-msg">{{ errors.unit_price_amount }}</p>
      </div>
      <div class="form-field">
        <label class="form-label form-label--required" :for="id('date')">거래일</label>
        <input :id="id('date')" v-model="form.txn_date" type="date" :max="today" class="form-control" :class="{ 'is-error': !!errors.txn_date }" aria-required="true" :aria-invalid="errors.txn_date ? 'true' : undefined" :aria-describedby="errors.txn_date ? id('date-e') : undefined" />
        <p v-if="errors.txn_date" :id="id('date-e')" class="form-error-msg">{{ errors.txn_date }}</p>
      </div>
    </div>
    <div v-if="form.txn_type === 'PURCHASE'" class="form-field">
      <label class="form-label" :for="id('cycle')">비용 귀속 작형</label>
      <select :id="id('cycle')" v-model="form.crop_cycle_id" class="form-control">
        <option value="">지정 안 함</option>
        <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
      </select>
      <p class="mt-hint">작형을 지정하면 구매 비용이 그 작형의 현금 기준 비용으로 기록됩니다. 지정하지 않으면 비용은 기록되지 않습니다.</p>
    </div>
    <ClosedAwareBanner v-if="banner" :text="banner" />
    <div class="mt-actions mt-actions--end">
      <button type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('close')">닫기</button>
      <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">저장</button>
    </div>
  </form>
</template>
