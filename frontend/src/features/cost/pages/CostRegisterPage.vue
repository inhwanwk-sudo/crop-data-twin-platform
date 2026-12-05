<script setup lang="ts">
// @trace FR-COST-02 FR-COST-03 FR-COST-04 FR-COST-05 FR-COST-06 FR-COST-07 FR-EQUIP-03
// SCR-COST-02 비용 등록 (PC, DOM-09): 기타 비용(작형에 직접 귀속, 장비 세부비용·임차료 포함) / 공동배분 / 보조금. Labor and material costs are NOT entered here
// (they come from the work log, ADR-0067). The amount is the total paid, no VAT split (FR-COST-05). Subsidy = FARM_OWNER only: the tab stays visible but
// disabled with the reason for other roles (ADR-0061). Every save is a money request: one Idempotency-Key per intent, the same key for a retry of the same
// content, no second request while one is open. A closed month guides to the reopen request. Needs COST_CREATE; the server judges every rule.
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { useAccessStore } from '@/shell/access'
import { createAllocation, createCost, createSubsidy, listCostCodes, listCycles, listEquipmentTypes } from '../api'
import AllocationForm from '../components/AllocationForm.vue'
import { describeError } from '../errors'
import { createIntent } from '../intent'
import {
  LAND_RENT_CODE,
  SUBSIDY_TYPES,
  buildAllocationBody,
  buildOtherBody,
  buildSubsidyBody,
  categoryOfItem,
  costItemOptions,
  isEquipmentItem,
  PREP_REGISTER_REASON,
  subsidyTypeHelp,
  validateOther,
  validateSubsidy,
  type AllocForm,
  type CodeNode,
  type OtherForm,
  type SubsidyForm,
} from '../rules'
import type { CycleOption } from '../types'
import '../cost.css'

type Tab = 'other' | 'allocation' | 'subsidy'
const access = useAccessStore()
const route = useRoute()
const router = useRouter()

const today = (): string => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
const q = (k: string): string => (typeof route.query[k] === 'string' ? (route.query[k] as string) : '')

const cycles = ref<CycleOption[]>([])
const codes = ref<CodeNode[]>([])
const machines = ref<CodeNode[]>([])
const tab = ref<Tab>('other')
const busy = ref(false)
const banner = ref('')
const fieldErrors = ref<Record<string, string>>({})
const touched = ref(false)

const canMaster = computed(() => access.can('CODE_MASTER_VIEW'))
/** ADR-0179 decision 2: the account type comes with /auth/me; a preparation account cannot register costs (the server answers 403 as well). */
const prep = computed(() => access.isPrepAccount)
const isOwner = computed(() => access.activeRoles.includes('FARM_OWNER'))
const items = computed(() => costItemOptions(codes.value))
const cycleIds = computed(() => {
  const ids = cycles.value.map((c) => c.crop_cycle_id)
  const first = q('crop_cycle_id')
  return first && !ids.includes(first) ? [first, ...ids] : ids
})
const groups = computed(() => {
  const m = new Map<string, typeof items.value>()
  for (const o of items.value) m.set(o.categoryName, [...(m.get(o.categoryName) ?? []), o])
  return [...m.entries()]
})
const leafMachines = computed(() => machines.value.filter((d) => d.parent_detail_id !== null))

const other = reactive<OtherForm>({ crop_cycle_id: q('crop_cycle_id'), cost_detail_code_id: '', amount: '', incurred_date: today(), equipment_code_id: '' })
const subsidy = reactive<SubsidyForm>({ crop_cycle_id: q('crop_cycle_id'), subsidy_type_code: '', subsidy_name: '', amount: '', incurred_date: today() })
const allocInitial = ref<AllocForm>({ cost_detail_code_id: '', amount: '', allocation_basis: '', incurred_date: today(), targets: [] })
const allocKey = ref(0)

const otherErrors = computed(() => (touched.value ? validateOther(other) : {}))
const subsidyErrors = computed(() => (touched.value ? validateSubsidy(subsidy) : {}))
const err = (src: Record<string, string>, k: string): string => src[k] || fieldErrors.value[k] || ''
const selectedItem = computed(() => items.value.find((o) => o.id === other.cost_detail_code_id))
const showMachine = computed(() => isEquipmentItem(selectedItem.value?.code))
const isLandRent = computed(() => selectedItem.value?.code === LAND_RENT_CODE)

const intents = { other: createIntent(), allocation: createIntent(), subsidy: createIntent() }

async function init() {
  const farm = access.activeFarmId
  if (!farm) return
  const tasks: Array<Promise<void>> = []
  if (access.can('CROP_CYCLE_VIEW')) tasks.push(listCycles(farm).then((c) => void (cycles.value = c)).catch(() => void (cycles.value = [])))
  if (canMaster.value) {
    tasks.push(listCostCodes().then((c) => void (codes.value = c)).catch(() => void (codes.value = [])))
    tasks.push(listEquipmentTypes().then((c) => void (machines.value = c)).catch(() => void (machines.value = [])))
  }
  await Promise.all(tasks)
  allocInitial.value = { ...allocInitial.value, targets: cycleIds.value.map((c) => ({ crop_cycle_id: c, selected: false, amount: '' })) }
  allocKey.value += 1
  const want = q('item')
  if (want) {
    const hit = items.value.find((o) => o.code === want)
    if (hit) other.cost_detail_code_id = hit.id
  }
}
watch(() => access.activeFarmId, () => void init(), { immediate: true })

function pick(t: Tab) {
  if (t === 'subsidy' && !isOwner.value) return
  tab.value = t
  banner.value = ''
  fieldErrors.value = {}
  touched.value = false
}
const order: Tab[] = ['other', 'allocation', 'subsidy']
function onKey(e: KeyboardEvent) {
  const enabled = order.filter((t) => t !== 'subsidy' || isOwner.value)
  const i = enabled.indexOf(tab.value)
  const next = e.key === 'ArrowRight' ? enabled[(i + 1) % enabled.length] : e.key === 'ArrowLeft' ? enabled[(i - 1 + enabled.length) % enabled.length] : null
  if (!next) return
  e.preventDefault()
  pick(next)
  document.getElementById(`cs-rt-${next}`)?.focus()
}

async function save(kind: Tab, known: string[], body: Record<string, unknown>, call: (key: string) => Promise<unknown>, cycle: string) {
  if (busy.value || prep.value) return
  busy.value = true
  banner.value = ''
  fieldErrors.value = {}
  try {
    await call(intents[kind].keyFor(JSON.stringify(body)))
    intents[kind].done()
    await router.push({ path: '/cost', query: { crop_cycle_id: cycle, saved: kind } })
  } catch (e) {
    const v = describeError(e, known)
    fieldErrors.value = v.fields
    banner.value = v.banner
  } finally {
    busy.value = false
  }
}
function saveOther() {
  touched.value = true
  if (Object.keys(validateOther(other)).length > 0) return
  const body = buildOtherBody(other, categoryOfItem(items.value, other.cost_detail_code_id) ?? '')
  void save('other', ['crop_cycle_id', 'cost_detail_code_id', 'amount', 'incurred_date', 'equipment_code_id'], body, (k) => createCost(body, k), other.crop_cycle_id)
}
function saveAllocation(f: AllocForm) {
  const body = buildAllocationBody(f, categoryOfItem(items.value, f.cost_detail_code_id) ?? '')
  const first = (body.target_crop_cycle_ids as string[])[0]
  void save('allocation', ['cost_detail_code_id', 'amount', 'allocation_basis', 'incurred_date', 'target_crop_cycle_ids', 'allocated_amounts'], body, (k) => createAllocation(body, k), first)
}
function saveSubsidy() {
  touched.value = true
  if (Object.keys(validateSubsidy(subsidy)).length > 0) return
  const body = buildSubsidyBody(subsidy)
  void save('subsidy', ['crop_cycle_id', 'subsidy_type_code', 'subsidy_name', 'amount', 'incurred_date'], body, (k) => createSubsidy(body, k), subsidy.crop_cycle_id)
}
</script>

<template>
  <div class="cs-page">
    <h1>비용 등록</h1>
    <p class="cs-lead">기타 비용, 공동배분 비용, 보조금을 등록합니다. 인건비와 자재비는 작업일지에서 자동으로 생성됩니다(여기서 등록하지 않습니다).</p>

    <p v-if="prep" class="cs-hint" role="note">{{ PREP_REGISTER_REASON }}</p>

    <div class="cs-tabs" role="tablist" aria-label="등록 유형" @keydown="onKey">
      <button id="cs-rt-other" type="button" role="tab" class="cs-tab" :aria-selected="tab === 'other'" :tabindex="tab === 'other' ? 0 : -1" @click="pick('other')">기타 비용</button>
      <button id="cs-rt-allocation" type="button" role="tab" class="cs-tab" :aria-selected="tab === 'allocation'" :tabindex="tab === 'allocation' ? 0 : -1" @click="pick('allocation')">공동배분</button>
      <button id="cs-rt-subsidy" type="button" role="tab" class="cs-tab" :aria-selected="tab === 'subsidy'" :disabled="!isOwner" :tabindex="tab === 'subsidy' ? 0 : -1" @click="pick('subsidy')">보조금</button>
    </div>
    <p v-if="!isOwner" class="cs-hint">보조금은 농장 대표(FARM_OWNER)만 등록할 수 있습니다.</p>
    <p v-if="!canMaster" class="cs-hint">기준정보 조회 권한이 없어 비용 항목을 고를 수 없습니다.</p>
    <ClosedAwareBanner v-if="banner && tab !== 'allocation'" :text="banner" />

    <form v-if="tab === 'other'" class="cs-form" aria-label="기타 비용 등록" novalidate @submit.prevent="saveOther">
      <p class="cs-hint">작형에 직접 발생한 비용을 그 작형에 귀속합니다. 장비 감가상각·연료·수리·보험·임차료도 여기서 장비를 골라 등록합니다. 부가세 구분 없이 실제 지급한 총액을 입력합니다.</p>
      <div class="cs-grid">
        <div class="form-field">
          <label class="form-label form-label--required" for="cs-o-cycle">작형</label>
          <select id="cs-o-cycle" v-model="other.crop_cycle_id" class="form-control" :aria-invalid="err(otherErrors, 'crop_cycle_id') ? 'true' : undefined">
            <option value="">작형 선택</option>
            <option v-for="c in cycleIds" :key="c" :value="c">{{ c }}</option>
          </select>
          <p v-if="err(otherErrors, 'crop_cycle_id')" class="form-error-msg">{{ err(otherErrors, 'crop_cycle_id') }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="cs-o-item">비용 항목</label>
          <select id="cs-o-item" v-model="other.cost_detail_code_id" class="form-control" :aria-invalid="err(otherErrors, 'cost_detail_code_id') ? 'true' : undefined">
            <option value="">비용 항목 선택</option>
            <optgroup v-for="[name, list] in groups" :key="name" :label="name">
              <option v-for="o in list" :key="o.id" :value="o.id">{{ o.name }}</option>
            </optgroup>
          </select>
          <p v-if="isLandRent" class="cs-hint">임차료(농지)는 임대 필지의 작형에만 기록할 수 있습니다.</p>
          <p v-if="err(otherErrors, 'cost_detail_code_id')" class="form-error-msg">{{ err(otherErrors, 'cost_detail_code_id') }}</p>
        </div>
        <div v-if="showMachine" class="form-field">
          <label class="form-label" for="cs-o-eq">장비</label>
          <select id="cs-o-eq" v-model="other.equipment_code_id" class="form-control">
            <option value="">장비 선택 안 함</option>
            <option v-for="m in leafMachines" :key="m.detail_id" :value="m.detail_id">{{ m.detail_name }}</option>
          </select>
          <p v-if="err(otherErrors, 'equipment_code_id')" class="form-error-msg">{{ err(otherErrors, 'equipment_code_id') }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="cs-o-amount">금액(원)</label>
          <input id="cs-o-amount" v-model="other.amount" class="form-control" :class="{ 'is-error': !!err(otherErrors, 'amount') }" type="text" inputmode="decimal" :aria-invalid="err(otherErrors, 'amount') ? 'true' : undefined" />
          <p v-if="err(otherErrors, 'amount')" class="form-error-msg">{{ err(otherErrors, 'amount') }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="cs-o-date">발생일</label>
          <input id="cs-o-date" v-model="other.incurred_date" class="form-control" type="date" :aria-invalid="err(otherErrors, 'incurred_date') ? 'true' : undefined" />
          <p v-if="err(otherErrors, 'incurred_date')" class="form-error-msg">{{ err(otherErrors, 'incurred_date') }}</p>
        </div>
      </div>
      <div class="cs-actions cs-actions--end">
        <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="busy || prep" :aria-busy="busy ? 'true' : undefined">저장</button>
      </div>
    </form>

    <template v-if="tab === 'allocation'">
      <AllocationForm :key="allocKey" mode="create" :initial="allocInitial" :items="items" :busy="busy" :locked="prep" :error="banner" :field-errors="fieldErrors" @submit="saveAllocation" />
    </template>

    <form v-if="tab === 'subsidy'" class="cs-form" aria-label="보조금 등록" novalidate @submit.prevent="saveSubsidy">
      <p class="cs-hint">보조금은 경제적 실질에 따라 세 가지 유형으로 분류하고, 명칭은 자유롭게 입력합니다. 농장 대표만 등록할 수 있습니다.</p>
      <div class="cs-grid">
        <div class="form-field">
          <label class="form-label form-label--required" for="cs-s-cycle">작형</label>
          <select id="cs-s-cycle" v-model="subsidy.crop_cycle_id" class="form-control" :aria-invalid="err(subsidyErrors, 'crop_cycle_id') ? 'true' : undefined">
            <option value="">작형 선택</option>
            <option v-for="c in cycleIds" :key="c" :value="c">{{ c }}</option>
          </select>
          <p v-if="err(subsidyErrors, 'crop_cycle_id')" class="form-error-msg">{{ err(subsidyErrors, 'crop_cycle_id') }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="cs-s-type">보조금 유형</label>
          <select id="cs-s-type" v-model="subsidy.subsidy_type_code" class="form-control" :aria-invalid="err(subsidyErrors, 'subsidy_type_code') ? 'true' : undefined">
            <option value="">유형 선택</option>
            <option v-for="t in SUBSIDY_TYPES" :key="t.code" :value="t.code">{{ t.label }}</option>
          </select>
          <p v-if="subsidy.subsidy_type_code" class="cs-hint">{{ subsidyTypeHelp(subsidy.subsidy_type_code) }}</p>
          <p v-if="err(subsidyErrors, 'subsidy_type_code')" class="form-error-msg">{{ err(subsidyErrors, 'subsidy_type_code') }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="cs-s-name">보조금 명칭</label>
          <input id="cs-s-name" v-model="subsidy.subsidy_name" class="form-control" :class="{ 'is-error': !!err(subsidyErrors, 'subsidy_name') }" type="text" :aria-invalid="err(subsidyErrors, 'subsidy_name') ? 'true' : undefined" />
          <p v-if="err(subsidyErrors, 'subsidy_name')" class="form-error-msg">{{ err(subsidyErrors, 'subsidy_name') }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="cs-s-amount">금액(원)</label>
          <input id="cs-s-amount" v-model="subsidy.amount" class="form-control" :class="{ 'is-error': !!err(subsidyErrors, 'amount') }" type="text" inputmode="decimal" :aria-invalid="err(subsidyErrors, 'amount') ? 'true' : undefined" />
          <p v-if="err(subsidyErrors, 'amount')" class="form-error-msg">{{ err(subsidyErrors, 'amount') }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="cs-s-date">발생일</label>
          <input id="cs-s-date" v-model="subsidy.incurred_date" class="form-control" type="date" :aria-invalid="err(subsidyErrors, 'incurred_date') ? 'true' : undefined" />
          <p v-if="err(subsidyErrors, 'incurred_date')" class="form-error-msg">{{ err(subsidyErrors, 'incurred_date') }}</p>
        </div>
      </div>
      <div class="cs-actions cs-actions--end">
        <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="busy || prep" :aria-busy="busy ? 'true' : undefined">보조금 저장</button>
      </div>
    </form>
  </div>
</template>
