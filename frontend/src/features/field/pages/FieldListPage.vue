<script setup lang="ts">
// @trace FR-FIELD-01 FR-FIELD-02 FR-FIELD-03 FR-FIELD-05 FR-AUTH-02
// SCR-FIELD-01 필지 목록/등록/수정 (PC, DOM-02). Spec: screen design Core v1.33 + API Core v1.26 section 2, ADR-0115 pattern:
// 좌(목록)·우(상세 패널). Every row action lives in the detail panel (수정, 사용 종료, 임대차 계약, 소유자 변경, 재배구획,
// 담당자 배정), none in the rows. Roles: FIELD_VIEW to enter; buttons by FIELD_CREATE/UPDATE/LEASE_MANAGE/ASSIGN; no
// permission = hidden, 조회 전용(CONSULTANT) = visible but disabled with the reason (spec 역할별 노출 제어 + ADR-0061).
// The server is the final judge of every rule; the UI only guides. FIELD_WORKER sees assigned fields only (server) and
// no price/payment/profit data exists on this screen at all.
import { computed, nextTick, reactive, ref, watch } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import { useAccessStore } from '@/shell/access'
import AssignmentSection from '../components/AssignmentSection.vue'
import FieldForm from '../components/FieldForm.vue'
import InlineReason from '../components/InlineReason.vue'
import PlotSection from '../components/PlotSection.vue'
import { cancelField, createField, listCyclesOfField, listFields, patchField } from '../api'
import { describeError } from '../errors'
import {
  DRAINAGE_LABEL,
  OWNERSHIP_LABEL,
  buildCreateBody,
  buildPatchBody,
  canChangeOwner,
  formatNumber,
  validateOwnerChange,
  type FieldForm as FieldFormValues,
  type OwnerChangeErrors,
} from '../rules'
import { runningCycles, type CycleRef, type FieldRecord } from '../types'
import '../field.css'

const access = useAccessStore()
const fields = ref<FieldRecord[]>([])
const loading = ref(true)
const loadError = ref('')
const status = ref('')
const filter = reactive({ name: '', includeCancelled: false })
const applied = reactive({ name: '', includeCancelled: false })
const selectedId = ref<string | null>(null)
const panel = ref<'none' | 'view' | 'create' | 'edit'>('none')
const sub = ref<null | 'cancel' | 'owner'>(null)
const busy = ref(false)
const formServerErrors = ref<Record<string, string>>({})
const formBanner = ref('')
const subBanner = ref('')
const ownerForm = reactive({ owner_id: '', reason: '' })
const ownerClientErrors = ref<OwnerChangeErrors>({})
const ownerServerErrors = ref<Record<string, string>>({})
const cancelReasonError = ref('')
const cycles = ref<CycleRef[] | null>(null)
const panelRef = ref<HTMLElement | null>(null)

const READ_ONLY_REASON = '조회 전용 역할은 등록·수정할 수 없습니다.'
const BUSY_REASON = '진행 중인 작형(계획·진행·수확)이 있어 사용 종료할 수 없습니다.'

// ---- permissions (UI convenience; the API enforces) -----------------------------------------------------------
const canCreate = computed(() => access.can('FIELD_CREATE'))
const canUpdate = computed(() => access.can('FIELD_UPDATE'))
const canLease = computed(() => access.can('FIELD_LEASE_MANAGE'))
const canAssign = computed(() => access.can('FIELD_ASSIGN'))
const readOnlyRole = computed(() => access.activeRoles.includes('CONSULTANT') && !canCreate.value && !canUpdate.value)
const canOwnerChange = computed(() => canUpdate.value && canChangeOwner(access.activeRoles))

// ---- data -----------------------------------------------------------------------------------------------------
/** Newest first: codes are numbered in creation order, so the field just registered is the top row. */
const rows = computed(() => {
  const q = applied.name.trim().toLowerCase()
  return fields.value
    .filter((f) => q === '' || f.name.toLowerCase().includes(q))
    .sort((a, b) => b.field_code.localeCompare(a.field_code, 'en', { numeric: true }))
})
const selected = computed(() => fields.value.find((f) => f.field_id === selectedId.value) ?? null)
const frozen = computed(() => !!selected.value?.cancelled_at)
const running = computed(() => (cycles.value ? runningCycles(cycles.value) : null))
/** SCR-FIELD-01 '작형 만들기': only when this year has no live cycle on the field (known answer) and CROP_CYCLE_CREATE is held. */
const canMakeCycle = computed(() => {
  if (!access.can('CROP_CYCLE_CREATE') || !cycles.value) return false
  const year = new Date().getFullYear()
  return !cycles.value.some((c) => c.season_year === year && c.status !== 'CANCELLED' && c.status !== 'FAILED')
})
const fieldBusy = computed(() => (running.value ? running.value.length > 0 : false))
const busyPlotIds = computed(() => (running.value ? new Set(running.value.flatMap((c) => (c.field_plot_id ? [c.field_plot_id] : []))) : null))

let loadToken = 0
async function load() {
  const farm = access.activeFarmId
  if (!farm) return
  const mine = ++loadToken
  loading.value = true
  loadError.value = ''
  try {
    const list = await listFields(farm, applied.includeCancelled)
    if (mine !== loadToken) return
    fields.value = list
    if (selectedId.value && !list.some((f) => f.field_id === selectedId.value) && panel.value !== 'create') {
      selectedId.value = null
      panel.value = 'none'
    }
  } catch (e) {
    if (mine === loadToken) loadError.value = describeError(e, []).banner
  } finally {
    if (mine === loadToken) loading.value = false
  }
}
watch(() => access.activeFarmId, () => {
  selectedId.value = null
  panel.value = 'none'
  void load()
}, { immediate: true })

let cycleToken = 0
async function loadCycles(fieldId: string) {
  const mine = ++cycleToken
  cycles.value = null
  if (!access.can('CROP_CYCLE_VIEW')) return
  try {
    const list = await listCyclesOfField(fieldId)
    if (mine === cycleToken) cycles.value = list
  } catch {
    // Not permitted or the call failed: running cycles stay unknown and the server's 409/422 answers guide the user instead.
    if (mine === cycleToken) cycles.value = null
  }
}

async function focusHeading() {
  await nextTick()
  panelRef.value?.querySelector<HTMLElement>('[data-panel-heading]')?.focus()
}

function resetSub() {
  sub.value = null
  subBanner.value = ''
  cancelReasonError.value = ''
  ownerClientErrors.value = {}
  ownerServerErrors.value = {}
  ownerForm.owner_id = ''
  ownerForm.reason = ''
}

function applyFilter() {
  applied.name = filter.name
  applied.includeCancelled = filter.includeCancelled
  status.value = ''
  void load()
}
function resetFilter() {
  filter.name = ''
  filter.includeCancelled = false
  applyFilter()
}

function select(f: FieldRecord) {
  status.value = ''
  resetSub()
  selectedId.value = f.field_id
  panel.value = 'view'
  void loadCycles(f.field_id)
  void focusHeading()
}
function startCreate() {
  status.value = ''
  resetSub()
  formServerErrors.value = {}
  formBanner.value = ''
  panel.value = 'create'
  void focusHeading()
}
function startEdit() {
  status.value = ''
  resetSub()
  formServerErrors.value = {}
  formBanner.value = ''
  panel.value = 'edit'
  void focusHeading()
}
function closeForm() {
  panel.value = selected.value ? 'view' : 'none'
  formServerErrors.value = {}
  formBanner.value = ''
  void focusHeading()
}

const FORM_KEYS = ['name', 'location_text', 'address', 'lot_number', 'area_m2', 'soil_type', 'irrigation_type', 'drainage_type', 'ownership_type', 'reason']
const FORM_ALIAS = { location: 'location_text' }

async function submitForm(form: FieldFormValues) {
  const farm = access.activeFarmId
  if (!farm) return
  busy.value = true
  formServerErrors.value = {}
  formBanner.value = ''
  try {
    if (panel.value === 'create') {
      const created = (await createField(farm, buildCreateBody(form))) as { field_id?: string } | null
      status.value = '필지를 등록했습니다.'
      await load()
      const id = created?.field_id
      if (id && fields.value.some((f) => f.field_id === id)) {
        selectedId.value = id
        panel.value = 'view'
        void loadCycles(id)
      } else {
        panel.value = 'none'
      }
    } else if (selected.value) {
      const body = buildPatchBody(selected.value, form)
      if (Object.keys(body).length === 0) {
        status.value = '변경된 내용이 없습니다.'
        panel.value = 'view'
        return
      }
      await patchField(selected.value.field_id, body)
      status.value = '필지를 수정했습니다.'
      await load()
      panel.value = 'view'
    }
    void focusHeading()
  } catch (e) {
    const v = describeError(e, FORM_KEYS, FORM_ALIAS)
    formServerErrors.value = v.fields
    formBanner.value = v.banner
  } finally {
    busy.value = false
  }
}

async function confirmCancel(reason: string) {
  if (!selected.value) return
  busy.value = true
  subBanner.value = ''
  cancelReasonError.value = ''
  try {
    await cancelField(selected.value.field_id, reason)
    status.value = '필지를 사용 종료했습니다.'
    resetSub()
    await load()
  } catch (e) {
    const v = describeError(e, ['reason'])
    cancelReasonError.value = v.fields.reason ?? ''
    subBanner.value = v.banner
    if (v.banner) void loadCycles(selected.value.field_id) // the answer may mean the cycle state changed
  } finally {
    busy.value = false
  }
}

async function confirmOwner() {
  if (!selected.value) return
  ownerClientErrors.value = validateOwnerChange(ownerForm, selected.value.owner_id)
  ownerServerErrors.value = {}
  subBanner.value = ''
  if (Object.keys(ownerClientErrors.value).length > 0) return
  busy.value = true
  try {
    await patchField(selected.value.field_id, { owner_id: ownerForm.owner_id.trim(), reason: ownerForm.reason.trim() })
    status.value = '소유자를 변경했습니다.'
    resetSub()
    await load()
  } catch (e) {
    const v = describeError(e, ['owner_id', 'reason'])
    ownerServerErrors.value = v.fields
    subBanner.value = v.banner
  } finally {
    busy.value = false
  }
}
const ownerErr = (k: 'owner_id' | 'reason') => ownerClientErrors.value[k] ?? ownerServerErrors.value[k]

function toggleSub(kind: 'cancel' | 'owner') {
  const next = sub.value === kind ? null : kind
  resetSub()
  sub.value = next
}
const ownershipText = (f: FieldRecord) => (f.ownership_type ? OWNERSHIP_LABEL[f.ownership_type] : '-')
const drainageText = (f: FieldRecord) => (f.drainage_type ? DRAINAGE_LABEL[f.drainage_type] : '-')
const coordText = (f: FieldRecord) => (f.location ? `${Math.max(0, (f.location.coordinates[0]?.length ?? 1) - 1)}개 좌표` : '-')
</script>

<template>
  <div class="fld-page">
    <h1>필지 관리</h1>
    <p class="fld-lead">필지를 등록하고 위치·면적·소유형태·배수상태를 관리하며, 필지 안의 재배구획을 구분해 관리합니다.</p>
    <p v-if="status" class="fld-status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <form class="fld-filter" aria-label="필지 조회 조건" @submit.prevent="applyFilter">
      <BaseInput id="flt-name" v-model="filter.name" label="이름 검색" autocomplete="off" />
      <label class="fld-check"><input v-model="filter.includeCancelled" type="checkbox" /> 취소 포함</label>
      <div class="fld-actions">
        <BaseButton type="submit">조회</BaseButton>
        <BaseButton weight="outline" @click="resetFilter">초기화</BaseButton>
      </div>
    </form>

    <div class="fld-split">
      <section class="fld-list" aria-label="필지 목록">
        <div class="fld-list__bar">
          <span class="fld-hint">{{ rows.length }}개 필지</span>
          <div v-if="canCreate || readOnlyRole" class="fld-actions">
            <BaseButton :disabled="!canCreate" :title="!canCreate ? READ_ONLY_REASON : undefined" aria-describedby="flt-create-hint" @click="startCreate">필지 등록</BaseButton>
          </div>
        </div>
        <p v-if="readOnlyRole" id="flt-create-hint" class="fld-hint">{{ READ_ONLY_REASON }}</p>

        <p v-if="loading" class="fld-empty" aria-busy="true">불러오는 중입니다.</p>
        <p v-else-if="rows.length === 0 && !loadError" class="fld-empty">
          {{ fields.length > 0 ? '조건에 맞는 필지가 없습니다.' : canCreate ? '등록된 필지가 없습니다. [필지 등록]으로 시작하세요.' : '등록된 필지가 없습니다.' }}
        </p>
        <table v-else-if="rows.length > 0" class="fld-table">
          <thead>
            <tr>
              <th scope="col">필지코드</th>
              <th scope="col">필지명</th>
              <th scope="col" class="num">면적(㎡)</th>
              <th scope="col">소유형태</th>
              <th scope="col">배수상태</th>
              <th scope="col">소유자</th>
              <th scope="col">상태</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="f in rows" :key="f.field_id" :class="{ 'is-selected': f.field_id === selectedId, 'is-cancelled': !!f.cancelled_at }">
              <td data-label="필지코드">{{ f.field_code }}</td>
              <td data-label="필지명">
                <button type="button" class="fld-link" :aria-current="f.field_id === selectedId ? 'true' : undefined" @click="select(f)">{{ f.name }}</button>
              </td>
              <td data-label="면적(㎡)" class="num">{{ formatNumber(f.area_m2) }}</td>
              <td data-label="소유형태">{{ ownershipText(f) }}</td>
              <td data-label="배수상태">{{ drainageText(f) }}</td>
              <td data-label="소유자">{{ f.owner_id ?? '-' }}</td>
              <td data-label="상태">{{ f.cancelled_at ? '사용 종료' : '사용 중' }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section v-if="panel !== 'none'" ref="panelRef" class="fld-panel" :aria-label="panel === 'view' ? '필지 상세' : '필지 입력'">
        <FieldForm
          v-if="panel === 'create' || panel === 'edit'"
          :key="`${panel}-${selected?.field_id ?? 'new'}`"
          :mode="panel"
          :field="selected ?? undefined"
          :busy="busy"
          :server-errors="formServerErrors"
          :banner="formBanner"
          @submit="submitForm"
          @cancel="closeForm"
        />

        <template v-else-if="panel === 'view' && selected">
          <h2 tabindex="-1" data-panel-heading>{{ selected.name }}</h2>
          <dl class="fld-dl">
            <dt>필지코드</dt>
            <dd>{{ selected.field_code }}</dd>
            <dt>위치(좌표)</dt>
            <dd>{{ coordText(selected) }}</dd>
            <dt>면적(㎡)</dt>
            <dd>{{ formatNumber(selected.area_m2) }}</dd>
            <dt>토양유형</dt>
            <dd>{{ selected.soil_type ?? '-' }}</dd>
            <dt>관수방식</dt>
            <dd>{{ selected.irrigation_type ?? '-' }}</dd>
            <dt>소유형태</dt>
            <dd>{{ ownershipText(selected) }}</dd>
            <dt>배수상태</dt>
            <dd>{{ drainageText(selected) }}</dd>
            <dt>주소</dt>
            <dd>{{ selected.address ?? '-' }}</dd>
            <dt>지번</dt>
            <dd>{{ selected.lot_number ?? '-' }}</dd>
            <dt>소유자</dt>
            <dd>{{ selected.owner_id ?? '-' }}</dd>
            <dt>상태</dt>
            <dd>{{ selected.cancelled_at ? `사용 종료(사유: ${selected.cancel_reason ?? '-'})` : '사용 중' }}</dd>
          </dl>

          <template v-if="!frozen">
            <div v-if="canUpdate || readOnlyRole || canLease" class="fld-actions">
              <BaseButton v-if="canUpdate || readOnlyRole" weight="outline" :disabled="!canUpdate" :title="!canUpdate ? READ_ONLY_REASON : undefined" @click="startEdit">수정</BaseButton>
              <BaseButton
                v-if="canUpdate || readOnlyRole"
                weight="outline"
                intent="danger"
                :disabled="!canUpdate || fieldBusy"
                :title="!canUpdate ? READ_ONLY_REASON : fieldBusy ? BUSY_REASON : undefined"
                :aria-describedby="fieldBusy ? 'fld-busy-hint' : undefined"
                :aria-expanded="canUpdate && !fieldBusy ? (sub === 'cancel' ? 'true' : 'false') : undefined"
                @click="toggleSub('cancel')"
              >
                사용 종료
              </BaseButton>
              <BaseButton v-if="canOwnerChange" weight="outline" :aria-expanded="sub === 'owner' ? 'true' : 'false'" @click="toggleSub('owner')">소유자 변경</BaseButton>
              <BaseButton v-if="canLease && selected.ownership_type === 'LEASED'" weight="outline" :to="`/fields/${selected.field_id}/leases`">임대차 계약</BaseButton>
              <BaseButton v-if="canMakeCycle" weight="outline" :to="`/crop-cycles/new?field_id=${selected.field_id}`">작형 만들기</BaseButton>
            </div>
            <p v-if="fieldBusy" id="fld-busy-hint" class="fld-hint">{{ BUSY_REASON }}</p>
            <p v-if="readOnlyRole" class="fld-hint">{{ READ_ONLY_REASON }}</p>

            <InlineReason
              v-if="sub === 'cancel'"
              :key="`cancel-${selected.field_id}`"
              id="field-cancel-reason"
              label="사용 종료 사유"
              confirm-label="사용 종료 확정"
              note="사용 종료는 삭제가 아닙니다. 사유가 기록되고 기본 목록에서 숨겨지며, '취소 포함'으로 다시 볼 수 있습니다."
              :busy="busy"
              :error="subBanner"
              :reason-error="cancelReasonError"
              @confirm="confirmCancel"
              @back="resetSub"
            />

            <form v-if="sub === 'owner'" class="fld-inline" novalidate @submit.prevent="confirmOwner">
              <h3>소유자 변경</h3>
              <p class="fld-hint">같은 계정의 활성 구성원만 새 소유자가 될 수 있습니다. 과거 작형·비용 이력은 바뀌지 않습니다. 변경 전후 값은 변경 이력(audit_log)에 기록됩니다.</p>
              <BaseBanner v-if="subBanner" tone="danger">{{ subBanner }}</BaseBanner>
              <BaseInput id="owner-id" v-model="ownerForm.owner_id" label="새 소유자(로그인 ID)" required :state="ownerErr('owner_id') ? 'error' : 'default'" :error-message="ownerErr('owner_id')" autocomplete="off" />
              <BaseInput id="owner-reason" v-model="ownerForm.reason" label="변경 사유" required :state="ownerErr('reason') ? 'error' : 'default'" :error-message="ownerErr('reason')" />
              <div class="fld-actions fld-actions--end">
                <BaseButton weight="outline" @click="resetSub">돌아가기</BaseButton>
                <BaseButton type="submit" :loading="busy">소유자 변경 확정</BaseButton>
              </div>
            </form>
          </template>

          <PlotSection
            :field-id="selected.field_id"
            :field-area="selected.area_m2"
            :can-create="canCreate"
            :can-update="canUpdate"
            :read-only-role="readOnlyRole"
            :busy-plot-ids="busyPlotIds"
            :frozen="frozen"
            @status="status = $event"
          />
          <AssignmentSection
            v-if="canAssign"
            :field-id="selected.field_id"
            :cycles="running"
            :frozen="frozen"
            @status="status = $event"
          />
        </template>
      </section>
    </div>
  </div>
</template>
