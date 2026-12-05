<script setup lang="ts">
// @trace FR-DISASTER-01 FR-DISASTER-04 FR-DISASTER-05 FR-AUTH-04
// SCR-DISASTER-M-01 재해 발생 입력 (mobile, /m/disaster/new[?crop_cycle_id=]). Spec: screen design Extended v1.15 + API Extended v1.10 section 3. One column, targets >= 48px.
// Required: cycle, cause (재해유형, one of the DISASTER_TYPE details, grouped under its 대분류), start date (default today), damaged area (>= 0) and 1..5 evidence photos
// (camera first). Optional: symptom (피해증상, GROWTH_DAMAGE codes only) and end date (empty = in progress). NO money field exists here for any role (the manager enters the
// loss on SCR-DISASTER-01). ONLINE ONLY (ADR-0065): offline the Save button is disabled with the reason and everything typed, photos included, stays. After a dead network or
// a lost answer the user retries; before sending again the screen looks whether the record already exists (the POST is not an Idempotency-Key API). Saved -> toast, back to
// SCR-HOME-M-01.
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { useAccessStore } from '@/shell/access'
import { createLog, listCycleLogs, listCycles, loadCodes } from '../api'
import { describeError } from '../errors'
import { CREATE_FIELDS, MAX_PHOTOS, blankCreateForm, optionsOf, parseNumber, todayKst, toCreateFormData, validateCreate, validatePhotoFile, type CreateForm } from '../rules'
import type { CycleOption, DisasterLog } from '../types'
import '../disaster.css'

const access = useAccessStore()
const route = useRoute()
const router = useRouter()
const today = todayKst()

interface Picked {
  file: File
  url: string
}
const cycles = ref<CycleOption[]>([])
const codes = ref(optionsOf([]))
const form = reactive<CreateForm>({ ...blankCreateForm(today), crop_cycle_id: typeof route.query.crop_cycle_id === 'string' ? route.query.crop_cycle_id : '' })
const picked = ref<Picked[]>([])
const photoNotice = ref('')
const touched = reactive(new Set<string>())
const submitted = ref(false)
const serverErrors = ref<Record<string, string>>({})
const banner = ref('')
const closedMonth = ref('')
const networkFailed = ref(false)
const saving = ref(false)
const online = ref(typeof navigator === 'undefined' ? true : navigator.onLine)
const done = ref('')
const knownIds = ref<Set<string> | null>(null)
let attemptSent = false
let timer: ReturnType<typeof setTimeout> | undefined

const showMoney = computed(() => access.activeRoles.some((r) => r === 'FARM_OWNER' || r === 'FARM_MANAGER'))
const farmName = computed(() => access.activeFarm?.farm_name ?? '')
const clientErrors = computed(() => validateCreate(form, picked.value.length, today))
const shown = computed<Record<string, string>>(() => {
  const out: Record<string, string> = {}
  for (const [k, v] of Object.entries(clientErrors.value)) if (submitted.value || touched.has(k)) out[k] = v
  for (const [k, v] of Object.entries(serverErrors.value)) if (!out[k]) out[k] = v
  return out
})
const offlineReason = '연결이 없어 저장할 수 없습니다. 입력한 내용은 그대로 유지됩니다. 연결되면 다시 저장해 주세요.'

function touch(f: string) {
  touched.add(f)
  const next = { ...serverErrors.value }
  delete next[f]
  serverErrors.value = next
}
const setOnline = () => (online.value = true)
const setOffline = () => (online.value = false)

function addFiles(list: FileList | null, input: HTMLInputElement) {
  photoNotice.value = ''
  for (const file of Array.from(list ?? [])) {
    const bad = validatePhotoFile(file)
    if (bad) {
      photoNotice.value = bad
      continue
    }
    if (picked.value.length >= MAX_PHOTOS) {
      photoNotice.value = `증빙사진은 최대 ${MAX_PHOTOS}장까지 첨부할 수 있습니다.`
      continue
    }
    picked.value.push({ file, url: URL.createObjectURL(file) })
  }
  touch('evidence_photos')
  input.value = ''
}
function removePhoto(i: number) {
  const [gone] = picked.value.splice(i, 1)
  if (gone) URL.revokeObjectURL(gone.url)
  photoNotice.value = ''
}

async function takeSnapshot() {
  knownIds.value = null
  if (!form.crop_cycle_id || !access.activeFarmId || !access.can('DISASTER_VIEW')) return
  try {
    knownIds.value = new Set((await listCycleLogs(form.crop_cycle_id, access.activeFarmId, showMoney.value)).items.map((r) => r.disaster_log_id))
  } catch {
    knownIds.value = null
  }
}

onMounted(async () => {
  window.addEventListener('online', setOnline)
  window.addEventListener('offline', setOffline)
  try {
    const [c, d] = await Promise.all([access.activeFarmId ? listCycles(access.activeFarmId) : Promise.resolve([]), loadCodes()])
    cycles.value = c
    codes.value = optionsOf(d)
  } catch {
    banner.value = '작형·재해 유형 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 열어 주세요.'
  }
  if (form.crop_cycle_id && !cycles.value.some((c) => c.crop_cycle_id === form.crop_cycle_id)) form.crop_cycle_id = ''
  await takeSnapshot()
})
onBeforeUnmount(() => {
  window.removeEventListener('online', setOnline)
  window.removeEventListener('offline', setOffline)
  if (timer) clearTimeout(timer)
  for (const p of picked.value) URL.revokeObjectURL(p.url)
})
watch(
  () => form.crop_cycle_id,
  () => {
    attemptSent = false
    void takeSnapshot()
  },
)

/** Did an earlier, unanswered attempt store this very record? (same values, written by me, not known when the form opened) */
function same(r: DisasterLog): boolean {
  return (
    r.crop_cycle_id === form.crop_cycle_id &&
    r.disaster_detail_id === form.disaster_detail_id &&
    r.start_date === form.start_date &&
    r.damaged_area_m2 === parseNumber(form.damaged_area_m2) &&
    (r.symptom_detail_id ?? '') === form.symptom_detail_id &&
    (r.end_date ?? '') === form.end_date &&
    r.created_by === (access.me?.user.app_user_id ?? null)
  )
}

function finish() {
  done.value = '재해 기록을 저장했습니다.'
  const goHome = access.can('WORK_PLAN_VIEW')
  Object.assign(form, blankCreateForm(today))
  for (const p of picked.value) URL.revokeObjectURL(p.url)
  picked.value = []
  touched.clear()
  submitted.value = false
  attemptSent = false
  if (goHome) timer = setTimeout(() => void router.push('/m/home'), 1200)
}

async function submit() {
  if (saving.value || !online.value) return
  submitted.value = true
  banner.value = ''
  closedMonth.value = ''
  networkFailed.value = false
  done.value = ''
  if (Object.keys(clientErrors.value).length > 0) return
  saving.value = true
  try {
    if (attemptSent && knownIds.value && access.activeFarmId) {
      const list = await listCycleLogs(form.crop_cycle_id, access.activeFarmId, showMoney.value)
      if (list.items.some((r) => !knownIds.value!.has(r.disaster_log_id) && same(r))) {
        finish()
        return
      }
    }
    attemptSent = true
    await createLog(toCreateFormData(form, picked.value.map((p) => p.file), 'MOBILE'), showMoney.value)
    finish()
  } catch (e) {
    const v = describeError(e, [...CREATE_FIELDS, 'evidence_photos', 'channel'], '저장')
    serverErrors.value = v.fields
    banner.value = v.banner
    if (v.closed) closedMonth.value = form.start_date.slice(0, 7)
    networkFailed.value = v.network
    if (!v.network) attemptSent = false
  } finally {
    saving.value = false
  }
}
const describedBy = (k: string, id: string) => (shown.value[k] ? id : undefined)
</script>

<template>
  <div class="dz-mobile">
    <h1>재해 기록 입력</h1>
    <p class="dz-lead">재해 유형·기간·피해면적을 증빙사진과 함께 기록합니다. 금액은 이 화면에서 입력하지 않습니다(관리자가 PC 화면에서 입력).</p>
    <p v-if="done" class="dz-status" role="status">{{ done }}</p>
    <ClosedAwareBanner v-if="banner" :text="banner" :month="closedMonth || undefined" :crop-cycle-id="closedMonth ? form.crop_cycle_id : undefined">
      <button v-if="networkFailed" type="button" class="btn btn--outline btn--neutral btn--md" :disabled="saving || !online" @click="submit">다시 시도</button>
    </ClosedAwareBanner>
    <div class="dz-ctx">
      <strong>{{ farmName }}</strong>
      <span>{{ form.crop_cycle_id || '작형을 선택해 주세요' }}</span>
    </div>

    <form id="dz-form" class="dz-mobile" novalidate @submit.prevent="submit">
      <div class="form-field">
        <label class="form-label form-label--required" for="dz-cycle">작형</label>
        <select id="dz-cycle" v-model="form.crop_cycle_id" class="form-control" :class="{ 'is-error': !!shown.crop_cycle_id }" :aria-invalid="shown.crop_cycle_id ? 'true' : undefined" :aria-describedby="describedBy('crop_cycle_id', 'dz-cycle-error')" @change="touch('crop_cycle_id')">
          <option value="">작형 선택</option>
          <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
        <p v-if="shown.crop_cycle_id" id="dz-cycle-error" class="form-error-msg">{{ shown.crop_cycle_id }}</p>
      </div>

      <div class="form-field">
        <span id="dz-cause-label" class="form-label form-label--required">재해유형</span>
        <div role="radiogroup" aria-labelledby="dz-cause-label" class="dz-radios" :aria-invalid="shown.disaster_detail_id ? 'true' : undefined" :aria-describedby="describedBy('disaster_detail_id', 'dz-cause-error')">
          <template v-for="g in codes.groups" :key="g.id">
            <p class="dz-group">{{ g.name }}</p>
            <label v-for="c in g.causes" :key="c.id" class="dz-radio">
              <input v-model="form.disaster_detail_id" type="radio" name="dz-cause" :value="c.id" @change="touch('disaster_detail_id')" />
              {{ c.name }}
            </label>
          </template>
        </div>
        <p v-if="shown.disaster_detail_id" id="dz-cause-error" class="form-error-msg">{{ shown.disaster_detail_id }}</p>
      </div>

      <div class="form-field">
        <label class="form-label" for="dz-symptom">피해증상</label>
        <select id="dz-symptom" v-model="form.symptom_detail_id" class="form-control" :class="{ 'is-error': !!shown.symptom_detail_id }" :aria-invalid="shown.symptom_detail_id ? 'true' : undefined" :aria-describedby="shown.symptom_detail_id ? 'dz-symptom-error' : 'dz-symptom-hint'" @change="touch('symptom_detail_id')">
          <option value="">선택 안 함</option>
          <option v-for="s in codes.symptoms" :key="s.id" :value="s.id">{{ s.name }}</option>
        </select>
        <p v-if="shown.symptom_detail_id" id="dz-symptom-error" class="form-error-msg">{{ shown.symptom_detail_id }}</p>
        <p v-else id="dz-symptom-hint" class="dz-hint">선택 사항입니다. 원인(재해유형)과 따로 고릅니다(예: 태풍 + 도복).</p>
      </div>

      <div class="form-field">
        <label class="form-label form-label--required" for="dz-start">시작일</label>
        <input id="dz-start" v-model="form.start_date" type="date" :max="today" class="form-control" :class="{ 'is-error': !!shown.start_date }" aria-required="true" :aria-invalid="shown.start_date ? 'true' : undefined" :aria-describedby="describedBy('start_date', 'dz-start-error')" @blur="touch('start_date')" />
        <p v-if="shown.start_date" id="dz-start-error" class="form-error-msg">{{ shown.start_date }}</p>
      </div>
      <div class="form-field">
        <label class="form-label" for="dz-end">종료일</label>
        <input id="dz-end" v-model="form.end_date" type="date" :min="form.start_date || undefined" class="form-control" :class="{ 'is-error': !!shown.end_date }" :aria-invalid="shown.end_date ? 'true' : undefined" :aria-describedby="shown.end_date ? 'dz-end-error' : 'dz-end-hint'" @blur="touch('end_date')" />
        <p v-if="shown.end_date" id="dz-end-error" class="form-error-msg">{{ shown.end_date }}</p>
        <p v-else id="dz-end-hint" class="dz-hint">진행 중이면 비워 둡니다. 종료는 PC 화면에서 사유와 함께 기록합니다.</p>
      </div>

      <div class="form-field">
        <label class="form-label form-label--required" for="dz-area">피해면적(㎡)</label>
        <input id="dz-area" v-model="form.damaged_area_m2" type="text" inputmode="decimal" autocomplete="off" class="form-control" :class="{ 'is-error': !!shown.damaged_area_m2 }" aria-required="true" :aria-invalid="shown.damaged_area_m2 ? 'true' : undefined" :aria-describedby="describedBy('damaged_area_m2', 'dz-area-error')" @blur="touch('damaged_area_m2')" />
        <p v-if="shown.damaged_area_m2" id="dz-area-error" class="form-error-msg">{{ shown.damaged_area_m2 }}</p>
      </div>

      <div class="form-field">
        <span id="dz-photo-label" class="form-label form-label--required">증빙사진</span>
        <p class="dz-hint" aria-live="polite">증빙사진 {{ picked.length }}/{{ MAX_PHOTOS }}장</p>
        <div class="dz-actions">
          <label class="btn btn--filled btn--neutral btn--md dz-pick">
            <input type="file" accept="image/jpeg,image/png,image/heic,image/heif" capture="environment" @change="addFiles(($event.target as HTMLInputElement).files, $event.target as HTMLInputElement)" />
            사진 촬영
          </label>
          <label class="btn btn--outline btn--neutral btn--md dz-pick">
            <input type="file" accept="image/jpeg,image/png,image/heic,image/heif" multiple @change="addFiles(($event.target as HTMLInputElement).files, $event.target as HTMLInputElement)" />
            앨범에서 선택
          </label>
        </div>
        <ul v-if="picked.length > 0" class="dz-photos" aria-label="선택한 증빙사진">
          <li v-for="(p, i) in picked" :key="p.url">
            <img :src="p.url" :alt="`증빙사진 ${i + 1}`" />
            <button type="button" class="btn btn--outline btn--neutral btn--md" @click="removePhoto(i)">사진 {{ i + 1 }} 제외</button>
          </li>
        </ul>
        <p v-if="photoNotice" class="form-error-msg">{{ photoNotice }}</p>
        <p v-if="shown.evidence_photos && !photoNotice" id="dz-photo-error" class="form-error-msg">{{ shown.evidence_photos }}</p>
      </div>
    </form>

    <div class="dz-savebar">
      <p v-if="!online" id="dz-offline" class="dz-hint" role="status">{{ offlineReason }}</p>
      <button type="submit" form="dz-form" class="btn btn--filled btn--neutral btn--lg" :disabled="saving || !online" :aria-busy="saving ? 'true' : undefined" :aria-describedby="!online ? 'dz-offline' : undefined">저장</button>
    </div>
  </div>
</template>
