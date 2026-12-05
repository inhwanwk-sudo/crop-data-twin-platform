<script setup lang="ts">
// @trace FR-WORK-06 FR-WORK-07 FR-MATERIAL-07 FR-LABOR-05 FR-EQUIP-07 FR-AUTH-04
// 투입 기록 of one work log inside the SCR-WORK-01 detail panel: material, labor and equipment usages with their correction forms
// (PATCH /material-usages/{id}, /labor-usages/{id}, /equipment-usages/{id}; reason mandatory, before the close, cost and stock recalculated
// by the server in one transaction, ADR-0054). The lists and forms are the ones their own screens use (features/material, labor,
// equipment); this panel only mounts them. Amounts are shown only with COST_VIEW. A section is shown only to a role that may read it.
import { computed, reactive, ref, watch } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import UsageCorrectionForm from '@/features/equipment/components/UsageCorrectionForm.vue'
import LaborUsageCorrectForm from '@/features/labor/components/LaborUsageCorrectForm.vue'
import LaborUsageList from '@/features/labor/components/LaborUsageList.vue'
import MaterialUsageCorrectForm from '@/features/material/components/UsageCorrectForm.vue'
import { listUsages as listEquipment, patchUsage as patchEquipment } from '@/features/equipment/api'
import { basisLabel, correctionAction as equipmentAction, formatNumber, ownershipLabel } from '@/features/equipment/rules'
import type { UsageRecord as EquipmentUsage } from '@/features/equipment/types'
import { correctUsage as correctLabor, getFarmHours, getLaborSettings, listUsages as listLabor } from '@/features/labor/api'
import { DEFAULT_HOURS_PER_DAY, correctionAction as laborAction } from '@/features/labor/rules'
import type { UsageRecord as LaborUsage } from '@/features/labor/types'
import { listUsages as listMaterial } from '@/features/material/api'
import { typeLabel, usageActions } from '@/features/material/rules'
import type { UsageRow as MaterialUsage } from '@/features/material/types'
import { describeError, loadMessage } from '../errors'
import '@/features/equipment/equipment.css'
import '@/features/labor/labor.css'
import '@/features/material/material.css'

const props = defineProps<{
  workLogId: string
  farmId: string
  /** The month/season of the log is closed (the server said so, or the cycle is closed). */
  closed: boolean
  /** The work log itself is cancelled: nothing can be corrected any more. */
  frozen: boolean
  can: { money: boolean; materialView: boolean; materialEdit: boolean; laborView: boolean; laborEdit: boolean; equipmentView: boolean; equipmentEdit: boolean; farmHours: boolean; hoursViaSettings?: boolean }
}>()
const emit = defineEmits<{ closedPeriod: []; status: [message: string] }>()

const materials = ref<MaterialUsage[]>([])
const labor = ref<LaborUsage[]>([])
const equipment = ref<EquipmentUsage[]>([])
const errors = reactive({ material: '', labor: '', equipment: '' })
const loading = ref(false)
const hoursPerDay = ref(DEFAULT_HOURS_PER_DAY)
const sel = reactive<{ material: string | null; labor: string | null; equipment: string | null }>({ material: null, labor: null, equipment: null })
const open = reactive<{ material: null | 'correct' | 'cancel'; labor: boolean; equipment: boolean }>({ material: null, labor: false, equipment: false })
const busy = ref(false)
const formError = ref('')
const formFields = ref<Record<string, string>>({})

let token = 0
async function load() {
  const mine = ++token
  loading.value = true
  errors.material = errors.labor = errors.equipment = ''
  const id = props.workLogId
  await Promise.all([
    props.can.materialView
      ? listMaterial(id).then((r) => void (mine === token && (materials.value = r))).catch((e) => void (mine === token && (errors.material = loadMessage(e, '자재 투입'))))
      : Promise.resolve(),
    props.can.laborView
      ? listLabor(id, props.farmId).then((r) => void (mine === token && (labor.value = r))).catch((e) => void (mine === token && (errors.labor = loadMessage(e, '인력 투입'))))
      : Promise.resolve(),
    props.can.equipmentView
      ? listEquipment(id).then((r) => void (mine === token && (equipment.value = r))).catch((e) => void (mine === token && (errors.equipment = loadMessage(e, '장비 사용'))))
      : Promise.resolve(),
  ])
  if (mine === token) loading.value = false
}
watch(
  () => props.workLogId,
  () => {
    materials.value = []
    labor.value = []
    equipment.value = []
    sel.material = sel.labor = sel.equipment = null
    open.material = null
    open.labor = open.equipment = false
    formError.value = ''
    void load()
  },
  { immediate: true },
)
watch(
  () => [props.can.laborEdit, props.can.farmHours],
  async () => {
    if (!props.can.laborEdit || !props.can.farmHours) return
    try {
      hoursPerDay.value = (props.can.hoursViaSettings ? (await getLaborSettings(props.farmId)).hours : await getFarmHours(props.farmId)) ?? DEFAULT_HOURS_PER_DAY
    } catch {
      hoursPerDay.value = DEFAULT_HOURS_PER_DAY
    }
  },
  { immediate: true },
)

const selMaterial = computed(() => materials.value.find((u) => u.input_usage_id === sel.material) ?? null)
const selLabor = computed(() => labor.value.find((u) => u.labor_usage_id === sel.labor) ?? null)
const selEquipment = computed(() => equipment.value.find((u) => u.equipment_usage_id === sel.equipment) ?? null)
const materialActions = computed(() => (selMaterial.value ? usageActions(selMaterial.value, { canCorrect: props.can.materialEdit && !props.frozen, cycleClosed: false, periodClosed: props.closed }) : null))
const laborState = computed(() => (selLabor.value ? laborAction({ canEdit: props.can.laborEdit && !props.frozen, closedMonth: props.closed, cancelled: selLabor.value.is_cancelled }) : null))
const equipmentState = computed(() => (selEquipment.value ? equipmentAction(selEquipment.value, { canEdit: props.can.equipmentEdit && !props.frozen, locked: props.closed }) : null))

function pickMaterial(id: string) {
  sel.material = id
  open.material = null
}
function pickLabor(id: string) {
  sel.labor = id
  open.labor = false
  formError.value = ''
}
function pickEquipment(id: string) {
  sel.equipment = id
  open.equipment = false
  formError.value = ''
  formFields.value = {}
}

function onMaterialSaved(_row: MaterialUsage, message: string) {
  open.material = null
  emit('status', message)
  void load()
}

async function saveLabor(body: Record<string, unknown>) {
  const u = selLabor.value
  if (!u) return
  busy.value = true
  formError.value = ''
  try {
    await correctLabor(u.labor_usage_id, body, props.farmId)
    open.labor = false
    emit('status', '인력 투입을 정정했습니다. 인건비가 다시 계산되었습니다.')
    await load()
  } catch (e) {
    const v = describeError(e, ['work_hours', 'work_days', 'unit_rate_amount', 'reason', 'pay_basis'])
    formError.value = v.banner || Object.values(v.fields).join(' ')
    if (v.kind === 'closed') emit('closedPeriod')
    if (v.kind === 'concurrent') await load()
  } finally {
    busy.value = false
  }
}
async function saveEquipment(body: Record<string, unknown>, cancelled: boolean) {
  const u = selEquipment.value
  if (!u) return
  busy.value = true
  formError.value = ''
  formFields.value = {}
  try {
    await patchEquipment(u.equipment_usage_id, body)
    open.equipment = false
    emit('status', cancelled ? '장비 사용을 취소(0 정정)했습니다. 장비비가 다시 계산되었습니다.' : '장비 사용을 정정했습니다. 장비비가 다시 계산되었습니다.')
    await load()
  } catch (e) {
    const v = describeError(e, ['reason', 'usage_hours', 'usage_area_m2', 'rate_basis', 'unit_rate_amount', 'ownership_type'])
    formFields.value = v.fields
    formError.value = v.banner
    if (v.kind === 'closed') emit('closedPeriod')
    if (v.kind === 'concurrent') await load()
  } finally {
    busy.value = false
  }
}
const won = (n: number | null | undefined) => (n === null || n === undefined ? '-' : `${formatNumber(n)}원`)
</script>

<template>
  <div class="wl-usages">
    <h3>투입 기록</h3>
    <p class="wl-hint">자재·인력·장비 투입은 여기서 사유와 함께 정정합니다. 정정하면 연결된 비용과 재고가 한 번에 다시 계산됩니다.</p>
    <p v-if="loading" class="wl-empty" aria-busy="true">투입 기록을 불러오는 중입니다.</p>

    <section v-if="can.materialView" class="wl-usage" aria-label="자재 투입">
      <h4>자재 투입</h4>
      <BaseBanner v-if="errors.material" tone="danger">
        {{ errors.material }}
        <button type="button" class="btn btn--outline btn--neutral btn--sm" @click="load">다시 시도</button>
      </BaseBanner>
      <p v-else-if="!loading && materials.length === 0" class="wl-empty">자재 투입 기록이 없습니다.</p>
      <table role="table" v-else-if="materials.length > 0" class="wl-table wl-table--compact" aria-label="자재 투입 목록">
        <thead>
          <tr role="row">
            <th role="columnheader" scope="col">자재</th>
            <th role="columnheader" scope="col">구분</th>
            <th role="columnheader" scope="col" class="num">수량</th>
            <template v-if="can.money">
              <th role="columnheader" scope="col" class="num">단가</th>
              <th role="columnheader" scope="col" class="num">자재비</th>
            </template>
            <th role="columnheader" scope="col">상태</th>
          </tr>
        </thead>
        <tbody>
          <tr role="row" v-for="u in materials" :key="u.input_usage_id" :class="{ 'is-selected': u.input_usage_id === sel.material, 'is-cancelled': u.is_cancelled }">
            <td role="cell" data-label="자재"><button type="button" class="wl-link" @click="pickMaterial(u.input_usage_id)">{{ u.material_name }}</button></td>
            <td role="cell" data-label="구분">{{ typeLabel(u.material_type) }}</td>
            <td role="cell" data-label="수량" class="num">{{ formatNumber(u.quantity) }} {{ u.unit }}</td>
            <template v-if="can.money">
              <td role="cell" data-label="단가" class="num">{{ won(u.unit_price_amount) }}</td>
              <td role="cell" data-label="자재비" class="num">{{ won(u.total_cost_amount) }}</td>
            </template>
            <td role="cell" data-label="상태"><span v-if="u.is_cancelled" class="wl-badge">취소 정정</span></td>
          </tr>
        </tbody>
      </table>
      <template v-if="selMaterial && materialActions">
        <div v-if="materialActions.correct.visible" class="wl-actions">
          <button type="button" class="btn btn--outline btn--neutral btn--md" :disabled="!materialActions.correct.enabled" :title="materialActions.correct.reason || undefined" @click="open.material = 'correct'">자재 정정</button>
          <button type="button" class="btn btn--outline btn--danger btn--md" :disabled="!materialActions.cancel.enabled" :title="materialActions.cancel.reason || undefined" @click="open.material = 'cancel'">자재 취소</button>
        </div>
        <p v-if="materialActions.correct.visible && !materialActions.correct.enabled" class="wl-hint">{{ materialActions.correct.reason }}</p>
        <MaterialUsageCorrectForm
          v-if="open.material"
          :key="`${selMaterial.input_usage_id}-${open.material}`"
          :row="selMaterial"
          :mode="open.material"
          :with-price="can.money"
          @saved="onMaterialSaved"
          @close="open.material = null"
          @closed="emit('closedPeriod')"
        />
      </template>
    </section>

    <section v-if="can.laborView" class="wl-usage" aria-label="인력 투입">
      <h4>인력 투입</h4>
      <BaseBanner v-if="errors.labor" tone="danger">
        {{ errors.labor }}
        <button type="button" class="btn btn--outline btn--neutral btn--sm" @click="load">다시 시도</button>
      </BaseBanner>
      <LaborUsageList v-else :items="labor" :can-see-amounts="can.money" :selected-id="sel.labor" @select="pickLabor" />
      <template v-if="selLabor && laborState">
        <div v-if="laborState.visible" class="wl-actions">
          <button type="button" class="btn btn--outline btn--neutral btn--md" :disabled="!laborState.enabled" :title="laborState.reason || undefined" @click="open.labor = true">인력 정정</button>
        </div>
        <p v-if="laborState.visible && !laborState.enabled" class="wl-hint">{{ laborState.reason }}</p>
        <LaborUsageCorrectForm
          v-if="open.labor"
          :key="selLabor.labor_usage_id"
          :usage="selLabor"
          :can-see-amounts="can.money"
          :hours-per-day="hoursPerDay"
          :busy="busy"
          :error="formError"
          @submit="saveLabor"
          @back="open.labor = false"
        />
      </template>
    </section>

    <section v-if="can.equipmentView" class="wl-usage" aria-label="장비 사용">
      <h4>장비 사용</h4>
      <BaseBanner v-if="errors.equipment" tone="danger">
        {{ errors.equipment }}
        <button type="button" class="btn btn--outline btn--neutral btn--sm" @click="load">다시 시도</button>
      </BaseBanner>
      <p v-else-if="!loading && equipment.length === 0" class="wl-empty">장비 사용 기록이 없습니다.</p>
      <table role="table" v-else-if="equipment.length > 0" class="wl-table wl-table--compact" aria-label="장비 사용 목록">
        <thead>
          <tr role="row">
            <th role="columnheader" scope="col">장비</th>
            <th role="columnheader" scope="col">보유/임차</th>
            <th role="columnheader" scope="col" class="num">사용시간</th>
            <th role="columnheader" scope="col" class="num">작업면적(㎡)</th>
            <template v-if="can.money">
              <th role="columnheader" scope="col">단가 기준</th>
              <th role="columnheader" scope="col" class="num">단가</th>
              <th role="columnheader" scope="col" class="num">장비비</th>
            </template>
            <th role="columnheader" scope="col">상태</th>
          </tr>
        </thead>
        <tbody>
          <tr role="row" v-for="u in equipment" :key="u.equipment_usage_id" :class="{ 'is-selected': u.equipment_usage_id === sel.equipment, 'is-cancelled': u.is_cancelled }">
            <td role="cell" data-label="장비"><button type="button" class="wl-link" @click="pickEquipment(u.equipment_usage_id)">{{ u.equipment_name }}</button></td>
            <td role="cell" data-label="보유/임차">{{ ownershipLabel(u.ownership_type) }}</td>
            <td role="cell" data-label="사용시간" class="num">{{ formatNumber(u.usage_hours) }}</td>
            <td role="cell" data-label="작업면적(㎡)" class="num">{{ formatNumber(u.usage_area_m2) }}</td>
            <template v-if="can.money">
              <td role="cell" data-label="단가 기준">{{ basisLabel(u.rate_basis) }}</td>
              <td role="cell" data-label="단가" class="num">{{ won(u.unit_rate_amount) }}</td>
              <td role="cell" data-label="장비비" class="num">{{ formatNumber(u.total_cost_amount) }}</td>
            </template>
            <td role="cell" data-label="상태">
              <span v-if="u.is_cancelled" class="wl-badge">취소 정정</span>
              <span v-for="w in u.warnings" :key="w.code" class="wl-badge wl-badge--warn" role="note">{{ w.message }}</span>
            </td>
          </tr>
        </tbody>
      </table>
      <template v-if="selEquipment && equipmentState">
        <div v-if="equipmentState.visible" class="wl-actions">
          <button type="button" class="btn btn--outline btn--neutral btn--md" :disabled="!equipmentState.enabled" :title="equipmentState.reason || undefined" @click="open.equipment = true">장비 정정</button>
        </div>
        <p v-if="equipmentState.visible && !equipmentState.enabled" class="wl-hint">{{ equipmentState.reason }}</p>
        <UsageCorrectionForm
          v-if="open.equipment"
          :key="selEquipment.equipment_usage_id"
          :usage="selEquipment"
          :show-money="can.money"
          :busy="busy"
          :error="formError"
          :field-errors="formFields"
          @submit="saveEquipment"
          @back="open.equipment = false"
        />
      </template>
    </section>
  </div>
</template>
