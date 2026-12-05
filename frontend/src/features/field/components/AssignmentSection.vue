<script setup lang="ts">
// @trace FR-AUTH-02 FR-FIELD-01
// SCR-FIELD-01 상세 패널 '담당자 배정' 섹션 (ADR-0108: SCR-FIELD-01의 배정 관리, ADR-0168: 작형+사용자 단위).
// 지정·종료는 FIELD_ASSIGN(FARM_OWNER·FARM_MANAGER). 작형이 없는 필지에는 배정할 수 없다(비활성 + 사유).
// 종료는 삭제가 아니라 사유를 남기는 종료다(ADR-0019): 행은 이력으로 남는다.
// ASSUMPTION (RESULT-WO-114): the API has no member list, so the assignee is typed as a login id (user_id); the server
// answers 422 for anybody who is not an active FIELD_WORKER / FARM_MANAGER member of the account.
import { computed, reactive, ref, watch } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import { createAssignment, endAssignment, listAssignments } from '../api'
import { describeError } from '../errors'
import { validateAssign, type AssignErrors, type AssignForm } from '../rules'
import type { AssignmentRecord, CycleRef } from '../types'
import InlineReason from './InlineReason.vue'

const props = defineProps<{
  fieldId: string
  /** Running cycles of the field; null = could not be read (crop-cycle list not available). */
  cycles: CycleRef[] | null
  frozen: boolean
}>()
const emit = defineEmits<{ status: [message: string] }>()

const rows = ref<AssignmentRecord[]>([])
const loading = ref(true)
const loadError = ref('')
const form = reactive<AssignForm>({ crop_cycle_id: '', user_id: '' })
const clientErrors = ref<AssignErrors>({})
const serverErrors = ref<Record<string, string>>({})
const banner = ref('')
const busy = ref(false)
const ending = ref<AssignmentRecord | null>(null)
const endBanner = ref('')

let token = 0
async function load() {
  const mine = ++token
  loading.value = true
  loadError.value = ''
  try {
    const list = await listAssignments(props.fieldId)
    if (mine === token) rows.value = list
  } catch (e) {
    if (mine === token) loadError.value = describeError(e, []).banner
  } finally {
    if (mine === token) loading.value = false
  }
}
watch(
  () => props.fieldId,
  () => {
    rows.value = []
    ending.value = null
    banner.value = ''
    serverErrors.value = {}
    clientErrors.value = {}
    form.crop_cycle_id = ''
    form.user_id = ''
    void load()
  },
  { immediate: true },
)
watch(
  () => props.cycles,
  (c) => {
    if (c && !c.some((x) => x.crop_cycle_id === form.crop_cycle_id)) form.crop_cycle_id = c[0]?.crop_cycle_id ?? ''
  },
  { immediate: true },
)

const noCycle = computed(() => !props.cycles || props.cycles.length === 0)
const noCycleReason = computed(() =>
  props.cycles === null ? '작형 정보를 불러오지 못해 배정할 수 없습니다.' : '작형이 없는 필지에는 배정할 수 없습니다.',
)
const err = (k: keyof AssignForm) => clientErrors.value[k] ?? serverErrors.value[k]
const state = (k: keyof AssignForm) => (err(k) ? 'error' : 'default')
const fmtDate = (s: string) => (s ? s.slice(0, 10) : '-')

async function assign() {
  clientErrors.value = validateAssign(form)
  serverErrors.value = {}
  banner.value = ''
  if (Object.keys(clientErrors.value).length > 0) return
  busy.value = true
  try {
    await createAssignment(props.fieldId, { user_id: form.user_id.trim(), crop_cycle_id: form.crop_cycle_id })
    form.user_id = ''
    emit('status', '담당자를 배정했습니다.')
    await load()
  } catch (e) {
    const v = describeError(e, ['crop_cycle_id', 'user_id'])
    serverErrors.value = v.fields
    banner.value = v.banner
  } finally {
    busy.value = false
  }
}

async function confirmEnd(reason: string) {
  if (!ending.value) return
  busy.value = true
  endBanner.value = ''
  try {
    await endAssignment(ending.value.field_assignment_id, reason)
    ending.value = null
    emit('status', '배정을 종료했습니다.')
    await load()
  } catch (e) {
    endBanner.value = describeError(e, ['reason']).banner
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="fld-sub" aria-label="담당자 배정">
    <h3>담당자 배정</h3>
    <p class="fld-hint">배정은 작형과 사용자 단위입니다. 배정된 담당자만 이 필지를 볼 수 있습니다(현장작업자). 종료해도 이력은 남습니다.</p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>
    <p v-if="loading" class="fld-empty" aria-busy="true">불러오는 중입니다.</p>
    <p v-else-if="rows.length === 0 && !loadError" class="fld-empty">배정된 담당자가 없습니다.</p>
    <table v-else-if="rows.length > 0" class="fld-table">
      <thead>
        <tr>
          <th scope="col">담당자</th>
          <th scope="col">작형</th>
          <th scope="col">배정일</th>
          <th scope="col">상태</th>
          <th v-if="!frozen" scope="col"><span class="sr-only">작업</span></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="a in rows" :key="a.field_assignment_id">
          <td data-label="담당자">{{ a.user_id }}<template v-if="a.username && a.username !== a.user_id"> ({{ a.username }})</template></td>
          <td data-label="작형">{{ a.crop_cycle_id }}</td>
          <td data-label="배정일">{{ fmtDate(a.assigned_at) }}</td>
          <td data-label="상태">{{ a.is_current ? '현재' : `종료${a.end_reason ? ` (${a.end_reason})` : ''}` }}</td>
          <td v-if="!frozen">
            <BaseButton v-if="a.is_current" weight="outline" intent="danger" size="sm" :aria-label="`${a.user_id} 배정 종료`" @click="ending = a">배정 종료</BaseButton>
          </td>
        </tr>
      </tbody>
    </table>

    <InlineReason
      v-if="ending"
      :key="ending.field_assignment_id"
      id="assign-end-reason"
      label="배정 종료 사유"
      confirm-label="배정 종료 확정"
      :note="`${ending.user_id}의 배정을 종료합니다. 삭제가 아니며 사유가 기록됩니다.`"
      :busy="busy"
      :error="endBanner"
      @confirm="confirmEnd"
      @back="ending = null"
    />

    <form v-if="!frozen" class="fld-inline" novalidate @submit.prevent="assign">
      <h4>배정 지정</h4>
      <BaseBanner v-if="banner" tone="danger">{{ banner }}</BaseBanner>
      <div class="form-field">
        <label class="form-label form-label--required" for="assign-cycle">작형</label>
        <select
          id="assign-cycle"
          v-model="form.crop_cycle_id"
          class="form-control"
          :disabled="noCycle"
          aria-required="true"
          :aria-invalid="err('crop_cycle_id') ? 'true' : undefined"
        >
          <option v-for="c in cycles ?? []" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
        <p v-if="err('crop_cycle_id')" class="form-error-msg">{{ err('crop_cycle_id') }}</p>
      </div>
      <BaseInput id="assign-user" v-model="form.user_id" label="담당자 로그인 ID" required :state="state('user_id')" :error-message="err('user_id')" helper-text="같은 계정의 활성 구성원(현장작업자·농장 관리자)만 배정할 수 있습니다." autocomplete="off" />
      <p v-if="noCycle" class="fld-hint">{{ noCycleReason }}</p>
      <div class="fld-actions fld-actions--end">
        <BaseButton type="submit" :disabled="noCycle" :loading="busy" :title="noCycle ? noCycleReason : undefined">배정 지정</BaseButton>
      </div>
    </form>
  </section>
</template>
