<script setup lang="ts">
// @trace FR-WORK-01 FR-WORK-02 FR-WORK-03 FR-WORK-04 FR-WORK-05 FR-PLAN-03 FR-AUTH-04
// SCR-WORK-M-01 작업일지 빠른입력 (mobile, route /m/work/new[?plan_id=|?draft=], PD-35). Spec: screen design Core v1.33 + API Core v1.26 section 5.
// Default path = 3 steps (작형 확인 → 작업코드 → 저장); materials, labor, equipment and photos are folded sections. One column, targets >= 48px,
// text >= 16px. NO price, rate or amount field for any role (FR-AUTH-04; FIELD_WORKER is answered 403 for one, ADR-0176).
// Saving = IndexedDB first (nothing typed is lost), then one POST /work-logs/sync item with its sub records when online (idempotent by
// client_temp_id); offline the button says '임시저장' and the outbox sends it when the network is back. Photos are a separate queue.
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { newIdempotencyKey } from '@/api'
import { isOpen, todayKst } from '@/features/work_plan/rules'
import { getStore, outbox, refreshOutbox, saveWorkLog } from '@/offline/service'
import { photoStorageState, readPhotoStorageState, type PhotoStorageState } from '@/offline/storage'
import type { OutboxLog, OutboxPhoto } from '@/offline/types'
import { useAccessStore } from '@/shell/access'
import OutboxBadge from '../components/OutboxBadge.vue'
import {
  LABOR_TYPES,
  MATERIAL_TYPES,
  OWNERSHIP_TYPES,
  applyPlan,
  buildPayload,
  defaultPaid,
  draftFromPayload,
  newDraft,
  newEquipmentRow,
  newLaborRow,
  newMaterialRow,
  planComparison,
  validateDraft,
  type Draft,
} from '../formModel'
import { loadLookups, readLastCycle, writeLastCycle, type Lookups } from '../lookups'
import { CLOSED_PERIOD_GUIDE, badgeOf, failureText, isEditable, photoLines } from '../view'
import '../work_log_mobile.css'

const MAX_PHOTOS = 5
const MAX_PHOTO_BYTES = 10 * 1024 * 1024
const PHOTO_TYPES = new Set(['image/jpeg', 'image/png', 'image/heic', 'image/heif'])
const PHOTO_EXT = /\.(jpe?g|png|heic|heif)$/i

const route = useRoute()
const access = useAccessStore()
const today = todayKst()
const newId = (): string => newIdempotencyKey()

const farmId = computed(() => access.activeFarmId ?? '')
const owner = computed(() => access.me?.user.app_user_id ?? '')
const canPlans = computed(() => access.can('WORK_PLAN_VIEW'))
const canMaterial = computed(() => access.can('MATERIAL_CREATE'))
const canLabor = computed(() => access.can('LABOR_CREATE'))
const canEquipment = computed(() => access.can('EQUIPMENT_CREATE'))

const draft = reactive<Draft>(newDraft(today, newId))
const lookups = ref<Lookups | null>(null)
const loading = ref(true)
const errors = ref<Record<string, string>>({})
const serverNote = ref('')
const planNotice = ref('')
const saving = ref(false)
const editing = ref<OutboxLog | null>(null)
const result = ref<OutboxLog | null>(null)
const newPhotos = ref<Array<{ id: string; file: File; url: string }>>([])
const queuedPhotos = ref<OutboxPhoto[]>([])
const removedPhotoIds = ref<string[]>([])
const photoMsg = ref('')
const storage = ref<PhotoStorageState>({ blocked: false, percent: null })
const open = reactive({ materials: false, labor: false, equipment: false, photos: false })

const photoCount = computed(() => newPhotos.value.length + queuedPhotos.value.filter((p) => !removedPhotoIds.value.includes(p.photo_id)).length)
const keptQueued = computed(() => queuedPhotos.value.filter((p) => !removedPhotoIds.value.includes(p.photo_id)))

const cycleOptions = computed(() => lookups.value?.cycles ?? [])
const selectedCycle = computed(() => cycleOptions.value.find((c) => c.crop_cycle_id === draft.crop_cycle_id) ?? null)
const planOptions = computed(() => {
  const all = lookups.value?.plans ?? []
  return draft.crop_cycle_id ? all.filter((p) => p.crop_cycle_id === draft.crop_cycle_id) : all
})
const selectedPlan = computed(() => (lookups.value?.plans ?? []).find((p) => p.work_plan_id === draft.work_plan_id) ?? null)
const comparison = computed(() => (selectedPlan.value ? planComparison(selectedPlan.value.target_quantity, selectedPlan.value.target_unit, draft.actual_qty, draft.actual_unit) : null))
const recent = computed(() => outbox.logs.slice(0, 5))
const cycleStatusText = (s: string): string => ({ PLANNED: '계획', IN_PROGRESS: '진행 중', HARVESTED: '수확 완료' })[s] ?? s

function photosOf(id: string): OutboxPhoto[] {
  return outbox.photos.filter((p) => p.log_client_temp_id === id)
}

async function init(): Promise<void> {
  loading.value = true
  storage.value = await readPhotoStorageState()
  await refreshOutbox()
  lookups.value = await loadLookups({ farmId: farmId.value, owner: owner.value, plans: canPlans.value, equipment: canEquipment.value })
  const draftId = typeof route.query.draft === 'string' ? route.query.draft : ''
  const planId = typeof route.query.plan_id === 'string' ? route.query.plan_id : ''
  if (draftId) {
    const entry = await getStore().getLog(draftId)
    if (entry && entry.owner === owner.value && isEditable(entry)) {
      editing.value = entry
      Object.assign(draft, draftFromPayload(entry.payload))
      queuedPhotos.value = (await getStore().listPhotosOfLog(draftId)).filter((p) => p.status !== 'DONE')
      if (draft.materials.length) open.materials = true
      if (draft.labor.length) open.labor = true
      if (draft.equipment.length) open.equipment = true
      if (queuedPhotos.value.length) open.photos = true
      serverNote.value = entry.last_error ? failureText(entry.failure_kind, entry.last_error.message) : ''
      mapServerErrors(entry)
    } else {
      planNotice.value = '수정할 수 있는 항목이 아닙니다. 동기화 상태 화면에서 확인해 주세요.'
    }
  } else if (planId) {
    const plan = (lookups.value.plans ?? []).find((p) => p.work_plan_id === planId)
    if (plan) Object.assign(draft, applyPlan(draft, plan))
    else planNotice.value = '선택한 계획을 불러오지 못했습니다(이미 완료·취소되었거나 목록을 받지 못했습니다). 작형과 작업코드를 직접 선택해 주세요.'
  }
  if (!draft.crop_cycle_id) {
    const last = await readLastCycle(owner.value, farmId.value)
    const cycles = lookups.value.cycles
    if (last && cycles.some((c) => c.crop_cycle_id === last)) draft.crop_cycle_id = last
    else if (cycles.length === 1) draft.crop_cycle_id = cycles[0].crop_cycle_id
  }
  loading.value = false
}

onMounted(() => {
  void init()
  void import('./SyncConflictsPage.vue') // keep the sync screen reachable when the network is gone (chunk already loaded)
})
onBeforeUnmount(() => newPhotos.value.forEach((p) => URL.revokeObjectURL(p.url)))

// A plan belongs to one cycle: another cycle clears it.
watch(
  () => draft.crop_cycle_id,
  (c) => {
    if (draft.work_plan_id && selectedPlan.value && selectedPlan.value.crop_cycle_id !== c) {
      draft.work_plan_id = ''
      draft.complete_plan = false
    }
  },
)
watch(
  () => draft.is_exception_work,
  (ex) => {
    if (ex) {
      draft.work_plan_id = ''
      draft.complete_plan = false
    }
  },
)

function onPlanChange(id: string): void {
  if (!id) {
    draft.work_plan_id = ''
    draft.complete_plan = false
    return
  }
  const p = (lookups.value?.plans ?? []).find((x) => x.work_plan_id === id)
  if (p) Object.assign(draft, applyPlan(draft, p))
}

function onLaborTypeChange(row: Draft['labor'][number]): void {
  row.paid_yn = defaultPaid(row.labor_type)
}

function addMaterial(): void {
  draft.materials.push(newMaterialRow(newId))
  open.materials = true
}
function addLabor(): void {
  const row = newLaborRow(newId)
  draft.labor.push(row)
  open.labor = true
}
function addEquipment(): void {
  draft.equipment.push(newEquipmentRow(newId))
  open.equipment = true
}

// ---- photos (max 5, <= 10MB, jpeg/png/heic; ADR-0087) --------------------------------------------------------------------------------
function addFiles(list: FileList | null, input: HTMLInputElement): void {
  photoMsg.value = ''
  const files = list ? [...list] : []
  input.value = ''
  for (const f of files) {
    if (storage.value.blocked) {
      photoMsg.value = '저장 공간이 부족해 새 사진은 저장하지 않습니다.'
      return
    }
    if (photoCount.value >= MAX_PHOTOS) {
      photoMsg.value = `사진은 최대 ${MAX_PHOTOS}장까지 첨부할 수 있습니다.`
      return
    }
    if (!PHOTO_TYPES.has(f.type) && !PHOTO_EXT.test(f.name)) {
      photoMsg.value = `${f.name}: jpeg·png·heic 형식만 올릴 수 있습니다.`
      continue
    }
    if (f.size > MAX_PHOTO_BYTES) {
      photoMsg.value = `${f.name}: 사진은 장당 10MB 이하여야 합니다.`
      continue
    }
    newPhotos.value.push({ id: newId(), file: f, url: URL.createObjectURL(f) })
  }
}
function removeNew(id: string): void {
  const p = newPhotos.value.find((x) => x.id === id)
  if (p) URL.revokeObjectURL(p.url)
  newPhotos.value = newPhotos.value.filter((x) => x.id !== id)
  photoMsg.value = ''
}
function removeQueued(id: string): void {
  removedPhotoIds.value.push(id)
  photoMsg.value = ''
}

// ---- save ----------------------------------------------------------------------------------------------------------------------------
/** Server field errors (`actual_qty`, `materials[0].quantity`) go under their fields; the rest is shown as one line. */
function mapServerErrors(entry: OutboxLog): void {
  const next: Record<string, string> = {}
  const rest: string[] = []
  for (const f of entry.last_error?.field_errors ?? []) {
    if (/^(crop_cycle_id|work_code_id|log_date|actual_qty|actual_unit|details|work_plan_id|(materials|labor|equipment)\[\d+\]\..+)$/.test(f.field)) next[f.field] = f.message
    else rest.push(f.message)
  }
  errors.value = next
  if (rest.length) serverNote.value = rest.join(' ')
}

async function submit(): Promise<void> {
  if (saving.value) return
  serverNote.value = ''
  errors.value = validateDraft(draft, today)
  if (Object.keys(errors.value).length > 0) {
    await Promise.resolve()
    setTimeout(() => document.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus(), 0)
    return
  }
  saving.value = true
  try {
    const code = (lookups.value?.workCodes ?? []).find((w) => w.work_code_id === draft.work_code_id)
    const entry = await saveWorkLog({
      payload: buildPayload(draft),
      display: { cycle: draft.crop_cycle_id, work_name: code?.work_name ?? '', plan_label: selectedPlan.value ? `${selectedPlan.value.planned_date} ${selectedPlan.value.work_name}` : undefined },
      newPhotos: newPhotos.value.map((p) => p.file),
      existing: editing.value,
      removedPhotoIds: removedPhotoIds.value,
    })
    await writeLastCycle(owner.value, farmId.value, draft.crop_cycle_id)
    editing.value = entry
    newPhotos.value.forEach((p) => URL.revokeObjectURL(p.url))
    newPhotos.value = []
    queuedPhotos.value = await getStore().listPhotosOfLog(entry.client_temp_id)
    removedPhotoIds.value = []
    if (entry.status === 'SYNC_FAILED' && entry.failure_kind === 'VALIDATION') {
      mapServerErrors(entry)
      serverNote.value ||= '서버가 입력값을 받지 않았습니다. 표시된 항목을 고쳐 다시 저장해 주세요.'
      setTimeout(() => document.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus(), 0)
    } else {
      result.value = entry
    }
  } finally {
    saving.value = false
  }
}

async function again(): Promise<void> {
  const keepCycle = draft.crop_cycle_id
  Object.assign(draft, newDraft(today, newId), { crop_cycle_id: keepCycle })
  result.value = null
  editing.value = null
  errors.value = {}
  serverNote.value = ''
  queuedPhotos.value = []
  Object.assign(open, { materials: false, labor: false, equipment: false, photos: false })
}

const resultInfo = computed(() => {
  const l = result.value
  if (!l) return null
  const photos = photosOf(l.client_temp_id).length > 0 ? ' 사진은 별도로 올라갑니다.' : ''
  if (l.status === 'SYNCED') return { tone: 'ok', title: '저장되었습니다', body: `서버에 등록했습니다.${photos}` }
  if (l.status === 'SYNC_FAILED' && l.failure_kind === 'CONFLICT')
    return { tone: 'warn', title: '관리자 검토 대기', body: '서버에 이미 있는 기록과 내용이 달라 저장하지 않았습니다. 이 기기의 입력값은 보관되며, PC 작업일지 화면에서 관리자가 검토해 결정합니다.' }
  if (l.status === 'SYNC_FAILED' && l.failure_kind === 'CLOSED_PERIOD') return { tone: 'danger', title: '전송하지 못했습니다', body: CLOSED_PERIOD_GUIDE }
  if (l.status === 'SYNC_FAILED') return { tone: 'danger', title: '전송하지 못했습니다', body: failureText(l.failure_kind, l.last_error?.message ?? '') }
  const why = outbox.online ? '서버에 바로 보내지 못했습니다. 잠시 후 자동으로 다시 보냅니다.' : '연결되면 자동으로 전송합니다.'
  return { tone: 'info', title: '임시 저장되었습니다', body: `이 기기에 안전하게 보관했습니다. ${why}` }
})

const fieldClass = (k: string) => ({ 'wm-field': true, 'wm-field--bad': !!errors.value[k] })
const err = (k: string): string => errors.value[k] ?? ''
const invalid = (k: string): 'true' | undefined => (errors.value[k] ? 'true' : undefined)
const describedBy = (k: string): string | undefined => (errors.value[k] ? `err-${k}` : undefined)
</script>

<template>
  <div class="wm-page">
    <header class="wm-head">
      <div>
        <h1>작업일지 입력</h1>
        <p v-if="access.activeFarm" class="wm-sub">{{ access.activeFarm.farm_name }}</p>
      </div>
      <OutboxBadge always />
    </header>
    <RouterLink v-if="access.can('WORK_LOG_UPDATE')" class="wm-sync-link" to="/m/work/mine">내가 쓴 일지 정정</RouterLink>

    <p v-if="!outbox.online" class="wm-note wm-note--info" aria-live="polite">오프라인입니다. 저장하면 이 기기에 임시저장되고, 연결되면 자동으로 전송합니다.</p>
    <p v-if="storage.percent !== null && storage.blocked" class="wm-note wm-note--danger" role="alert">
      저장 공간이 {{ storage.percent }}% 사용 중이라(80% 초과) 새 사진은 저장하지 않습니다. 입력값 저장은 계속됩니다.
    </p>
    <p v-if="lookups?.fromCache" class="wm-note wm-note--info">연결이 없어 마지막으로 받은 목록(작형·작업코드·계획)을 사용합니다.</p>
    <p v-if="lookups && lookups.missing.length" class="wm-note wm-note--danger" role="alert">
      {{ lookups.missing.join('·') }} 목록을 불러오지 못했습니다. 연결 후 다시 열어 주세요.
    </p>
    <p v-if="planNotice" class="wm-note">{{ planNotice }}</p>

    <!-- Result of the save (the form is hidden until "계속 기록하기") -->
    <section v-if="result && resultInfo" class="wm-result" aria-label="저장 결과">
      <div role="status">
        <h2>{{ resultInfo.title }}</h2>
        <p>{{ resultInfo.body }}</p>
      </div>
      <div class="wm-result__actions">
        <RouterLink class="wm-btn wm-btn--primary" to="/m/home">홈으로</RouterLink>
        <RouterLink v-if="canMaterial && result.status === 'SYNCED' && result.work_log_id" class="wm-btn wm-btn--outline" :to="`/m/work/${result.work_log_id}/materials`">자재 사용 기록 보기·수정</RouterLink>
        <button type="button" class="wm-btn wm-btn--outline" @click="again()">계속 기록하기</button>
      </div>
    </section>

    <form v-else id="wm-form" class="wm-form" novalidate @submit.prevent="submit()">
      <p v-if="serverNote" class="wm-note wm-note--danger" role="alert">{{ serverNote }}</p>

      <div class="wm-ctx" aria-label="작업 맥락">
        <strong>작업 맥락</strong>
        <span>작형 {{ selectedCycle ? selectedCycle.crop_cycle_id : '선택 전' }}</span>
        <span v-if="selectedCycle" class="wm-badge">상태 {{ cycleStatusText(selectedCycle.status) }}</span>
        <span v-if="selectedPlan">계획 {{ selectedPlan.planned_date }} {{ selectedPlan.work_name }}</span>
      </div>

      <div :class="fieldClass('crop_cycle_id')">
        <label for="wm-cycle" class="wm-req">작형</label>
        <select id="wm-cycle" v-model="draft.crop_cycle_id" class="wm-select" :disabled="loading" :aria-invalid="invalid('crop_cycle_id')" :aria-describedby="describedBy('crop_cycle_id')">
          <option value="">선택하세요</option>
          <option v-for="c in cycleOptions" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
        <p v-if="err('crop_cycle_id')" id="err-crop_cycle_id" class="wm-error">{{ err('crop_cycle_id') }}</p>
      </div>

      <div :class="fieldClass('work_code_id')">
        <label for="wm-code" class="wm-req">작업코드</label>
        <select id="wm-code" v-model="draft.work_code_id" class="wm-select" :disabled="loading" :aria-invalid="invalid('work_code_id')" :aria-describedby="describedBy('work_code_id')">
          <option value="">선택하세요</option>
          <option v-for="w in lookups?.workCodes ?? []" :key="w.work_code_id" :value="w.work_code_id">{{ w.work_name }}</option>
        </select>
        <p v-if="err('work_code_id')" id="err-work_code_id" class="wm-error">{{ err('work_code_id') }}</p>
      </div>

      <div :class="fieldClass('log_date')">
        <label for="wm-date" class="wm-req">작업일</label>
        <input id="wm-date" v-model="draft.log_date" type="date" class="wm-input" :max="today" :aria-invalid="invalid('log_date')" :aria-describedby="describedBy('log_date')" />
        <p v-if="err('log_date')" id="err-log_date" class="wm-error">{{ err('log_date') }}</p>
      </div>

      <div v-if="canPlans" class="wm-field">
        <label for="wm-plan">작업계획</label>
        <select id="wm-plan" :value="draft.work_plan_id" class="wm-select" :disabled="draft.is_exception_work" @change="onPlanChange(($event.target as HTMLSelectElement).value)">
          <option value="">계획 없음</option>
          <option v-for="p in planOptions" :key="p.work_plan_id" :value="p.work_plan_id">{{ p.planned_date }} {{ p.work_name }}{{ p.status === 'DELAYED' ? ' (지연)' : '' }}</option>
        </select>
      </div>
      <div v-if="canPlans" class="wm-check">
        <input id="wm-exception" v-model="draft.is_exception_work" type="checkbox" />
        <label for="wm-exception">계획에 없는 작업(예외 작업)</label>
      </div>

      <section v-if="comparison" class="wm-note wm-note--info" aria-label="계획 대비 실적">
        <p>
          {{ comparison.planText }}<template v-if="comparison.actualText"> · {{ comparison.actualText }}</template
          ><template v-if="comparison.rate !== null"> · 달성률 {{ comparison.rate }}%</template>
        </p>
        <p v-if="comparison.note">{{ comparison.note }}</p>
      </section>

      <div class="wm-two">
        <div :class="fieldClass('actual_qty')">
          <label for="wm-qty">작업량</label>
          <input id="wm-qty" v-model="draft.actual_qty" type="text" inputmode="decimal" class="wm-input" autocomplete="off" :aria-invalid="invalid('actual_qty')" :aria-describedby="describedBy('actual_qty')" />
          <p v-if="err('actual_qty')" id="err-actual_qty" class="wm-error">{{ err('actual_qty') }}</p>
        </div>
        <div :class="fieldClass('actual_unit')">
          <label for="wm-unit">단위</label>
          <input id="wm-unit" v-model="draft.actual_unit" type="text" class="wm-input" autocomplete="off" :aria-invalid="invalid('actual_unit')" :aria-describedby="describedBy('actual_unit')" />
          <p v-if="err('actual_unit')" id="err-actual_unit" class="wm-error">{{ err('actual_unit') }}</p>
        </div>
      </div>

      <div :class="fieldClass('details')">
        <label for="wm-details">작업 내용(메모)</label>
        <textarea id="wm-details" v-model="draft.details" class="wm-textarea" :aria-invalid="invalid('details')" :aria-describedby="describedBy('details')"></textarea>
        <p v-if="err('details')" id="err-details" class="wm-error">{{ err('details') }}</p>
      </div>

      <!-- 자재 -->
      <details v-if="canMaterial" class="wm-details" :open="open.materials" @toggle="open.materials = ($event.target as HTMLDetailsElement).open">
        <summary>자재 투입 {{ draft.materials.length }}건</summary>
        <div class="wm-details__body">
          <fieldset v-for="(m, i) in draft.materials" :key="m.id" class="wm-row">
            <legend>자재 {{ i + 1 }}</legend>
            <div :class="fieldClass(`materials[${i}].material_type`)">
              <label :for="`mt-${m.id}`">자재 유형</label>
              <select :id="`mt-${m.id}`" v-model="m.material_type" class="wm-select" :aria-invalid="invalid(`materials[${i}].material_type`)">
                <option value="">선택하세요</option>
                <option v-for="t in MATERIAL_TYPES" :key="t.value" :value="t.value">{{ t.label }}</option>
              </select>
              <p v-if="err(`materials[${i}].material_type`)" class="wm-error">{{ err(`materials[${i}].material_type`) }}</p>
            </div>
            <div :class="fieldClass(`materials[${i}].material_name`)">
              <label :for="`mn-${m.id}`">자재명</label>
              <input :id="`mn-${m.id}`" v-model="m.material_name" type="text" class="wm-input" autocomplete="off" :aria-invalid="invalid(`materials[${i}].material_name`)" />
              <p v-if="err(`materials[${i}].material_name`)" class="wm-error">{{ err(`materials[${i}].material_name`) }}</p>
            </div>
            <div class="wm-two">
              <div :class="fieldClass(`materials[${i}].quantity`)">
                <label :for="`mq-${m.id}`">수량</label>
                <input :id="`mq-${m.id}`" v-model="m.quantity" type="text" inputmode="decimal" class="wm-input" autocomplete="off" :aria-invalid="invalid(`materials[${i}].quantity`)" />
                <p v-if="err(`materials[${i}].quantity`)" class="wm-error">{{ err(`materials[${i}].quantity`) }}</p>
              </div>
              <div :class="fieldClass(`materials[${i}].unit`)">
                <label :for="`mu-${m.id}`">단위</label>
                <input :id="`mu-${m.id}`" v-model="m.unit" type="text" class="wm-input" autocomplete="off" :aria-invalid="invalid(`materials[${i}].unit`)" />
                <p v-if="err(`materials[${i}].unit`)" class="wm-error">{{ err(`materials[${i}].unit`) }}</p>
              </div>
            </div>
            <p v-if="err(`materials[${i}]`)" class="wm-error">{{ err(`materials[${i}]`) }}</p>
            <button type="button" class="wm-btn wm-btn--outline" :aria-label="`자재 ${i + 1} 행 제거`" @click="draft.materials.splice(i, 1)">행 제거</button>
          </fieldset>
          <button type="button" class="wm-btn wm-btn--outline" @click="addMaterial()">자재 추가</button>
        </div>
      </details>

      <!-- 인력 -->
      <details v-if="canLabor" class="wm-details" :open="open.labor" @toggle="open.labor = ($event.target as HTMLDetailsElement).open">
        <summary>인력 투입 {{ draft.labor.length }}건</summary>
        <div class="wm-details__body">
          <fieldset v-for="(l, i) in draft.labor" :key="l.id" class="wm-row">
            <legend>인력 {{ i + 1 }}</legend>
            <div :class="fieldClass(`labor[${i}].labor_type`)">
              <label :for="`lt-${l.id}`">인력 구분</label>
              <select :id="`lt-${l.id}`" v-model="l.labor_type" class="wm-select" :aria-invalid="invalid(`labor[${i}].labor_type`)" @change="onLaborTypeChange(l)">
                <option v-for="t in LABOR_TYPES" :key="t.value" :value="t.value">{{ t.label }}</option>
              </select>
              <p v-if="err(`labor[${i}].labor_type`)" class="wm-error">{{ err(`labor[${i}].labor_type`) }}</p>
            </div>
            <div class="wm-check">
              <input :id="`lp-${l.id}`" v-model="l.paid_yn" type="checkbox" />
              <label :for="`lp-${l.id}`">유급</label>
            </div>
            <div class="wm-two">
              <div class="wm-field">
                <label :for="`lm-${l.id}`">투입 단위</label>
                <select :id="`lm-${l.id}`" v-model="l.measure" class="wm-select">
                  <option value="DAYS">일수</option>
                  <option value="HOURS">시간</option>
                </select>
              </div>
              <div :class="fieldClass(`labor[${i}].amount`)">
                <label :for="`la-${l.id}`">투입량</label>
                <input :id="`la-${l.id}`" v-model="l.amount" type="text" inputmode="decimal" class="wm-input" autocomplete="off" :aria-invalid="invalid(`labor[${i}].amount`)" />
                <p v-if="err(`labor[${i}].amount`)" class="wm-error">{{ err(`labor[${i}].amount`) }}</p>
              </div>
            </div>
            <p v-if="err(`labor[${i}]`)" class="wm-error">{{ err(`labor[${i}]`) }}</p>
            <button type="button" class="wm-btn wm-btn--outline" :aria-label="`인력 ${i + 1} 행 제거`" @click="draft.labor.splice(i, 1)">행 제거</button>
          </fieldset>
          <button type="button" class="wm-btn wm-btn--outline" @click="addLabor()">인력 추가</button>
        </div>
      </details>

      <!-- 장비 -->
      <details v-if="canEquipment" class="wm-details" :open="open.equipment" @toggle="open.equipment = ($event.target as HTMLDetailsElement).open">
        <summary>장비 사용 {{ draft.equipment.length }}건</summary>
        <div class="wm-details__body">
          <fieldset v-for="(q, i) in draft.equipment" :key="q.id" class="wm-row">
            <legend>장비 {{ i + 1 }}</legend>
            <div :class="fieldClass(`equipment[${i}].equipment_code_id`)">
              <label :for="`ec-${q.id}`">장비 코드</label>
              <select :id="`ec-${q.id}`" v-model="q.equipment_code_id" class="wm-select" :aria-invalid="invalid(`equipment[${i}].equipment_code_id`)">
                <option value="">선택하세요</option>
                <option v-for="e in lookups?.equipment ?? []" :key="e.detail_id" :value="e.detail_id">{{ e.detail_name }}</option>
              </select>
              <p v-if="err(`equipment[${i}].equipment_code_id`)" class="wm-error">{{ err(`equipment[${i}].equipment_code_id`) }}</p>
            </div>
            <div class="wm-two">
              <div class="wm-field">
                <label :for="`eo-${q.id}`">소유 구분</label>
                <select :id="`eo-${q.id}`" v-model="q.ownership_type" class="wm-select">
                  <option v-for="t in OWNERSHIP_TYPES" :key="t.value" :value="t.value">{{ t.label }}</option>
                </select>
              </div>
              <div :class="fieldClass(`equipment[${i}].usage_hours`)">
                <label :for="`eh-${q.id}`">사용 시간(시간)</label>
                <input :id="`eh-${q.id}`" v-model="q.usage_hours" type="text" inputmode="decimal" class="wm-input" autocomplete="off" :aria-invalid="invalid(`equipment[${i}].usage_hours`)" />
                <p v-if="err(`equipment[${i}].usage_hours`)" class="wm-error">{{ err(`equipment[${i}].usage_hours`) }}</p>
              </div>
            </div>
            <p v-if="err(`equipment[${i}]`)" class="wm-error">{{ err(`equipment[${i}]`) }}</p>
            <button type="button" class="wm-btn wm-btn--outline" :aria-label="`장비 ${i + 1} 행 제거`" @click="draft.equipment.splice(i, 1)">행 제거</button>
          </fieldset>
          <button type="button" class="wm-btn wm-btn--outline" @click="addEquipment()">장비 추가</button>
        </div>
      </details>

      <!-- 사진 -->
      <details class="wm-details" :open="open.photos" @toggle="open.photos = ($event.target as HTMLDetailsElement).open">
        <summary>사진 {{ photoCount }}장</summary>
        <div class="wm-details__body">
          <p class="wm-hint">{{ photoCount }}/{{ MAX_PHOTOS }}장 · 장당 10MB 이하 · jpeg·png·heic. 사진은 일지와 따로 올라가며 실패하면 다시 시도합니다.</p>
          <p v-if="photoMsg" class="wm-error" role="alert">{{ photoMsg }}</p>
          <ul v-if="photoCount > 0" class="wm-photos" aria-label="첨부 사진">
            <li v-for="(p, i) in keptQueued" :key="p.photo_id">
              <span class="wm-hint">{{ p.name }} (전송 전)</span>
              <button type="button" class="wm-btn wm-btn--outline" :aria-label="`사진 ${i + 1} 행 제거`" @click="removeQueued(p.photo_id)">행 제거</button>
            </li>
            <li v-for="(p, i) in newPhotos" :key="p.id">
              <img :src="p.url" :alt="`첨부 사진 ${keptQueued.length + i + 1}`" />
              <button type="button" class="wm-btn wm-btn--outline" :aria-label="`사진 ${keptQueued.length + i + 1} 행 제거`" @click="removeNew(p.id)">행 제거</button>
            </li>
          </ul>
          <label class="wm-btn wm-btn--outline">
            사진 촬영·선택
            <input type="file" class="wm-file" accept="image/jpeg,image/png,image/heic,image/heif" capture="environment" multiple :disabled="storage.blocked" @change="addFiles(($event.target as HTMLInputElement).files, $event.target as HTMLInputElement)" />
          </label>
          <label class="wm-btn wm-btn--outline">
            앨범에서 선택
            <input type="file" class="wm-file" accept="image/jpeg,image/png,image/heic,image/heif" multiple :disabled="storage.blocked" @change="addFiles(($event.target as HTMLInputElement).files, $event.target as HTMLInputElement)" />
          </label>
        </div>
      </details>
    </form>

    <section v-if="recent.length > 0" class="wm-section" aria-label="최근 기록">
      <h2>최근 기록</h2>
      <ul class="wm-list">
        <li v-for="l in recent" :key="l.client_temp_id" class="wm-card">
          <div class="wm-card__top">
            <h3>{{ l.display.work_name || '작업' }}</h3>
            <span class="wm-badge" :class="`wm-badge--${badgeOf(l).tone}`">{{ badgeOf(l).text }}</span>
          </div>
          <p class="wm-meta">{{ l.payload.log_date }} · {{ l.display.cycle }}</p>
          <p v-for="t in photoLines(photosOf(l.client_temp_id))" :key="t" class="wm-meta">{{ t }}</p>
        </li>
      </ul>
    </section>

    <div v-if="!result" class="wm-bar">
      <div>
        <button type="submit" form="wm-form" class="wm-btn wm-btn--primary wm-btn--wide" :disabled="saving || loading" :aria-busy="saving ? 'true' : undefined">{{ outbox.online ? '저장' : '임시저장' }}</button>
      </div>
    </div>
  </div>
</template>
