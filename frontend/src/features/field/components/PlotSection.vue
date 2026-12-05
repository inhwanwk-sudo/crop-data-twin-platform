<script setup lang="ts">
// @trace FR-FIELD-02 FR-AUTH-02
// SCR-FIELD-01 상세 패널 '재배구획' 섹션 (v1.33, ADR-0156 section 2). 추가 FIELD_CREATE, 수정·취소 FIELD_UPDATE.
// - 면적 합 > 필지 면적 / 코드 중복은 서버 422/409를 필드 아래에 표시한다.
// - 진행 중 작형이 있는 구획의 취소는 비활성 + 사유(작형 정보를 알 수 있을 때만; 모르면 서버 409 안내).
// - 취소는 삭제가 아니다: 사유 필수. FIELD_WORKER는 보기만(버튼 없음), 조회 전용 역할은 비활성 + 사유.
import { computed, reactive, ref, watch } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import { cancelPlot, createPlot, listPlots, patchPlot } from '../api'
import { describeError } from '../errors'
import {
  buildPlotCreateBody,
  buildPlotPatchBody,
  emptyPlotForm,
  formFromPlot,
  formatNumber,
  plotAreaSum,
  validatePlotForm,
  type PlotForm,
  type PlotFormErrors,
} from '../rules'
import type { PlotRecord } from '../types'
import InlineReason from './InlineReason.vue'

const props = defineProps<{
  fieldId: string
  fieldArea: number | null
  canCreate: boolean
  canUpdate: boolean
  /** Read-only role (CONSULTANT): buttons stay visible but disabled with a reason. */
  readOnlyRole: boolean
  /** Plot ids that have a running crop cycle; null = unknown (crop-cycle list not available). */
  busyPlotIds: Set<string> | null
  /** The field itself is cancelled: no changes. */
  frozen: boolean
}>()
const emit = defineEmits<{ status: [message: string]; changed: [] }>()

const plots = ref<PlotRecord[]>([])
const loading = ref(true)
const loadError = ref('')
const mode = ref<'idle' | 'add' | 'edit' | 'cancel'>('idle')
const target = ref<PlotRecord | null>(null)
const form = reactive<PlotForm>(emptyPlotForm())
const clientErrors = ref<PlotFormErrors>({})
const serverErrors = ref<Record<string, string>>({})
const banner = ref('')
const busy = ref(false)
const READ_ONLY_REASON = '조회 전용 역할은 등록·수정할 수 없습니다.'
const BUSY_REASON = '진행 중인 작형이 있어 취소할 수 없습니다.'

let token = 0
async function load() {
  const mine = ++token
  loading.value = true
  loadError.value = ''
  try {
    const rows = await listPlots(props.fieldId)
    if (mine === token) plots.value = rows
  } catch (e) {
    if (mine === token) loadError.value = describeError(e, []).banner
  } finally {
    if (mine === token) loading.value = false
  }
}
watch(
  () => props.fieldId,
  () => {
    reset()
    plots.value = []
    void load()
  },
  { immediate: true },
)

function reset() {
  mode.value = 'idle'
  target.value = null
  clientErrors.value = {}
  serverErrors.value = {}
  banner.value = ''
}
const err = (k: keyof PlotForm) => clientErrors.value[k] ?? serverErrors.value[k]
const state = (k: keyof PlotForm) => (err(k) ? 'error' : 'default')

const sum = computed(() => plotAreaSum(plots.value))
const showAdd = computed(() => !props.frozen && (props.canCreate || props.readOnlyRole))
const cancelDisabled = (p: PlotRecord) => props.busyPlotIds?.has(p.plot_id) ?? false

function startAdd() {
  reset()
  Object.assign(form, emptyPlotForm())
  mode.value = 'add'
}
function startEdit(p: PlotRecord) {
  reset()
  Object.assign(form, formFromPlot(p))
  target.value = p
  mode.value = 'edit'
}
function startCancel(p: PlotRecord) {
  reset()
  target.value = p
  mode.value = 'cancel'
}

async function save() {
  clientErrors.value = validatePlotForm(form, mode.value === 'edit' ? 'edit' : 'create')
  serverErrors.value = {}
  banner.value = ''
  if (Object.keys(clientErrors.value).length > 0) return
  busy.value = true
  try {
    if (mode.value === 'add') {
      await createPlot(props.fieldId, buildPlotCreateBody(form))
      emit('status', '구획을 등록했습니다.')
    } else if (target.value) {
      await patchPlot(target.value.plot_id, buildPlotPatchBody(target.value, form))
      emit('status', '구획을 수정했습니다.')
    }
    reset()
    await load()
    emit('changed')
  } catch (e) {
    const v = describeError(e, ['plot_code', 'plot_name', 'area_m2', 'reason'])
    serverErrors.value = v.fields
    banner.value = v.banner
  } finally {
    busy.value = false
  }
}

async function confirmCancel(reason: string) {
  if (!target.value) return
  busy.value = true
  banner.value = ''
  try {
    await cancelPlot(target.value.plot_id, reason)
    emit('status', '구획을 취소했습니다.')
    reset()
    await load()
    emit('changed')
  } catch (e) {
    banner.value = describeError(e, ['reason']).banner
    if (isConflict(e)) void load()
  } finally {
    busy.value = false
  }
}
const isConflict = (e: unknown) => typeof e === 'object' && e !== null && (e as { status?: number }).status === 409
</script>

<template>
  <section class="fld-sub" aria-label="재배구획">
    <h3>재배구획</h3>
    <p class="fld-hint">구획 면적 합 {{ formatNumber(sum) }} / 필지 면적 {{ formatNumber(fieldArea) }}㎡. 구획 코드는 필지 안에서 유일하며 등록 후 바꿀 수 없습니다.</p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>
    <p v-if="loading" class="fld-empty" aria-busy="true">불러오는 중입니다.</p>
    <p v-else-if="plots.length === 0 && !loadError" class="fld-empty">등록된 재배구획이 없습니다.</p>
    <table v-else-if="plots.length > 0" class="fld-table">
      <thead>
        <tr>
          <th scope="col">구획 코드</th>
          <th scope="col">구획명</th>
          <th scope="col" class="num">면적(㎡)</th>
          <th v-if="!frozen && (canUpdate || readOnlyRole)" scope="col"><span class="sr-only">작업</span></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="p in plots" :key="p.plot_id">
          <td data-label="구획 코드">{{ p.plot_code }}</td>
          <td data-label="구획명">{{ p.plot_name ?? '-' }}</td>
          <td data-label="면적(㎡)" class="num">{{ formatNumber(p.area_m2) }}</td>
          <td v-if="!frozen && (canUpdate || readOnlyRole)">
            <div class="fld-cell-actions">
              <BaseButton weight="outline" size="sm" :disabled="!canUpdate" :title="!canUpdate ? READ_ONLY_REASON : undefined" :aria-label="`구획 ${p.plot_code} 수정`" @click="startEdit(p)">수정</BaseButton>
              <BaseButton
                weight="outline"
                intent="danger"
                size="sm"
                :disabled="!canUpdate || cancelDisabled(p)"
                :title="!canUpdate ? READ_ONLY_REASON : cancelDisabled(p) ? BUSY_REASON : undefined"
                :aria-label="`구획 ${p.plot_code} 취소`"
                :aria-describedby="cancelDisabled(p) ? `plot-busy-${p.plot_id}` : undefined"
                @click="startCancel(p)"
              >
                취소
              </BaseButton>
              <span v-if="cancelDisabled(p)" :id="`plot-busy-${p.plot_id}`" class="fld-hint">{{ BUSY_REASON }}</span>
            </div>
          </td>
        </tr>
      </tbody>
    </table>

    <div v-if="showAdd && mode === 'idle'" class="fld-actions">
      <BaseButton weight="outline" :disabled="!canCreate" :title="!canCreate ? READ_ONLY_REASON : undefined" @click="startAdd">재배구획 추가</BaseButton>
      <span v-if="!canCreate" class="fld-hint">{{ READ_ONLY_REASON }}</span>
    </div>

    <form v-if="mode === 'add' || mode === 'edit'" class="fld-inline" novalidate @submit.prevent="save">
      <h4>{{ mode === 'add' ? '재배구획 추가' : `구획 ${target?.plot_code} 수정` }}</h4>
      <BaseBanner v-if="banner" tone="danger">{{ banner }}</BaseBanner>
      <BaseInput id="plot-code" v-model="form.plot_code" label="구획 코드" :required="mode === 'add'" :state="mode === 'edit' ? 'locked' : state('plot_code')" :error-message="err('plot_code')" locked-message="구획 코드는 수정할 수 없습니다." />
      <BaseInput id="plot-name" v-model="form.plot_name" label="구획 명" :state="state('plot_name')" :error-message="err('plot_name')" />
      <BaseInput id="plot-area" v-model="form.area_m2" label="구획 면적(㎡)" required inputmode="numeric" :state="state('area_m2')" :error-message="err('area_m2')" />
      <BaseInput v-if="mode === 'edit'" id="plot-reason" v-model="form.reason" label="변경 사유" required :state="state('reason')" :error-message="err('reason')" />
      <div class="fld-actions fld-actions--end">
        <BaseButton weight="outline" @click="reset">취소</BaseButton>
        <BaseButton type="submit" :loading="busy">구획 저장</BaseButton>
      </div>
    </form>

    <InlineReason
      v-if="mode === 'cancel' && target"
      :key="target.plot_id"
      id="plot-cancel-reason"
      label="구획 취소 사유"
      confirm-label="구획 취소 확정"
      :note="`구획 ${target.plot_code}을(를) 취소합니다. 삭제가 아니며 사유가 기록됩니다.`"
      :busy="busy"
      :error="banner"
      @confirm="confirmCancel"
      @back="reset"
    />
  </section>
</template>
