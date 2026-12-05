<script setup lang="ts">
// @trace FR-GROW-01 FR-GROW-03 FR-GROW-04 FR-AUTH-04
// SCR-GROW-M-01 생육조사 입력 (mobile, /m/growth/new[?crop_cycle_id=]). Spec: screen design Extended v1.15 + API Extended v1.10 section 1. One column, targets >= 44px.
// Required: crop cycle, date (default today), stage; ONE measured value at least (else Save is disabled with the reason, ADR-0056). The items a stage requires come from
// GET /growth-stages and are marked 'provisional' (ADR-0078): the server judges them and its 422 is shown beside the field. After the save the screen stays on the saved record:
// photos (camera first, channel MOBILE, 5 at most, a new Idempotency-Key per photo, the same key for the retry). ONLINE ONLY (ADR-0065): offline the Save button is disabled
// with the reason, the typed input stays (memory + sessionStorage), nothing is queued; after a dead network or a lost answer the retry first looks whether the record exists.
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { newIdempotencyKey } from '@/api'
import BaseBanner from '@/components/BaseBanner.vue'
import { useAccessStore } from '@/shell/access'
import { createObservation, listCycles, listObservationsOfCycle, listStages, postPhoto } from '../api'
import GrowthFields from '../components/GrowthFields.vue'
import { describeError, type ErrorKind } from '../errors'
import { FIELDS, MAX_PHOTOS, MEASUREMENT_NEEDED_TEXT, PROVISIONAL_NOTE, blankForm, clearDraft, hasMeasurement, loadDraft, photoLimits, requiredFieldsOf, saveDraft, toCreateBody, todayKst, validateForm, validatePhotoFile, type FormValues } from '../rules'
import type { CycleOption, GrowthObservation, GrowthPhoto, StageOption } from '../types'
import '../growth.css'

const access = useAccessStore()
const route = useRoute()
const today = todayKst()
const store = typeof sessionStorage === 'undefined' ? null : sessionStorage
const userKey = computed(() => `${access.me?.user.app_user_id ?? 'anon'}:${access.activeFarmId ?? ''}`)
const lastKey = (): string => `growth-last-cycle:${userKey.value}`
const FORM_FIELDS = ['growth_stage_detail_id', 'observed_date', 'plant_height_cm', 'tiller_count', 'leaf_color', 'heading_date', 'heading_rate_pct', 'ripening_status', 'lodging_yn', 'measure_method'] as const

const cycles = ref<CycleOption[]>([])
const stages = ref<StageOption[]>([])
const cycleId = ref(typeof route.query.crop_cycle_id === 'string' ? route.query.crop_cycle_id : '')
const form = reactive<FormValues>(blankForm(today))
const touched = reactive(new Set<string>())
const submitted = ref(false)
const serverErrors = ref<Record<string, string>>({})
const banner = ref('')
const bannerKind = ref<ErrorKind>('other')
const saving = ref(false)
const online = ref(typeof navigator === 'undefined' ? true : navigator.onLine)
const knownIds = ref<Set<string> | null>(null)
let attemptSent = false

const record = ref<GrowthObservation | null>(null)
const photos = ref<GrowthPhoto[]>([])
const photoStatus = ref('')
const photoError = ref('')
const photoBusy = ref(false)
let pendingPhoto: { file: File; key: string } | null = null
const photoRetry = ref(false)
const photoInput = ref(0)

const farmName = computed(() => access.activeFarm?.farm_name ?? '')
const clientErrors = computed(() => validateForm(form, today))
const shown = computed<Record<string, string>>(() => {
  const out: Record<string, string> = {}
  const c = clientErrors.value as Record<string, string>
  for (const k of Object.keys(c)) if (submitted.value || touched.has(k)) out[k] = c[k]
  for (const [k, v] of Object.entries(serverErrors.value)) if (!out[k]) out[k] = v
  return out
})
const required = computed(() => requiredFieldsOf(stages.value, form.growth_stage_detail_id))
const cycleError = computed(() => (submitted.value && !cycleId.value ? '작형을 선택해 주세요.' : ''))
const offlineReason = '연결이 없어 저장할 수 없습니다. 입력한 내용은 그대로 유지됩니다. 연결되면 다시 저장해 주세요.'
const needValue = computed(() => !hasMeasurement(form))
const limits = computed(() => photoLimits(photos.value, 'MOBILE'))

function touch(f: string) {
  touched.add(f)
  const next = { ...serverErrors.value }
  delete next[f]
  serverErrors.value = next
}
const setOnline = () => (online.value = true)
const setOffline = () => (online.value = false)

async function takeSnapshot() {
  knownIds.value = null
  if (!cycleId.value || !access.can('GROWTH_VIEW')) return
  try {
    knownIds.value = new Set((await listObservationsOfCycle(cycleId.value)).items.map((r) => r.observation_id))
  } catch {
    knownIds.value = null
  }
}

onMounted(async () => {
  window.addEventListener('online', setOnline)
  window.addEventListener('offline', setOffline)
  const d = loadDraft(store, userKey.value)
  if (d) {
    for (const k of FORM_FIELDS) (form as unknown as Record<string, string>)[k] = d.form[k]
    if (!cycleId.value) cycleId.value = d.crop_cycle_id
  }
  if (!cycleId.value) cycleId.value = store?.getItem(lastKey()) ?? ''
  const [c, s] = await Promise.allSettled([access.activeFarmId ? listCycles(access.activeFarmId) : Promise.resolve([] as CycleOption[]), listStages(access.activeFarmId)])
  if (c.status === 'fulfilled') cycles.value = c.value.filter((x) => x.status !== 'CANCELLED' && x.status !== 'CLOSED')
  else banner.value = '작형 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 열어 주세요.'
  if (s.status === 'fulfilled') stages.value = s.value.items
  else banner.value = '생육단계 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 열어 주세요.'
  if (cycleId.value && !cycles.value.some((x) => x.crop_cycle_id === cycleId.value)) cycleId.value = ''
  await takeSnapshot()
})
onBeforeUnmount(() => {
  window.removeEventListener('online', setOnline)
  window.removeEventListener('offline', setOffline)
})
watch([form, cycleId], () => {
  if (!record.value) saveDraft(store, userKey.value, { crop_cycle_id: cycleId.value, form: { ...form } })
}, { deep: true })
watch(cycleId, () => {
  attemptSent = false
  void takeSnapshot()
})

/** Did an earlier, unanswered attempt store this very record? (same values) */
function same(r: GrowthObservation, body: Record<string, unknown>): boolean {
  const n = (k: string) => (body[k] as number | undefined) ?? null
  const s = (k: string) => (body[k] as string | undefined) ?? null
  return (
    r.observed_date === body.observed_date &&
    r.growth_stage_detail_id === body.growth_stage_detail_id &&
    r.plant_height_cm === n('plant_height_cm') &&
    r.tiller_count === n('tiller_count') &&
    r.leaf_color === s('leaf_color') &&
    r.heading_date === s('heading_date') &&
    r.heading_rate_pct === n('heading_rate_pct') &&
    r.ripening_status === s('ripening_status') &&
    r.lodging_yn === ((body.lodging_yn as boolean | undefined) ?? null)
  )
}

function finish(r: GrowthObservation) {
  clearDraft(store, userKey.value)
  store?.setItem(lastKey(), cycleId.value)
  record.value = r
  photos.value = r.photos
  banner.value = ''
  attemptSent = false
}

async function submit() {
  if (saving.value || !online.value || needValue.value) return
  submitted.value = true
  banner.value = ''
  const errs = Object.keys(clientErrors.value)
  if (!cycleId.value || errs.length > 0) return
  saving.value = true
  const body = toCreateBody(cycleId.value, form)
  try {
    if (attemptSent && knownIds.value) {
      const list = await listObservationsOfCycle(cycleId.value)
      const found = list.items.find((r) => !knownIds.value!.has(r.observation_id) && same(r, body))
      if (found) {
        finish(found)
        return
      }
    }
    attemptSent = true
    finish(await createObservation(body))
  } catch (e) {
    const v = describeError(e, FIELDS, '저장')
    serverErrors.value = v.fields
    banner.value = v.banner
    bannerKind.value = v.kind
    if (v.kind !== 'network') attemptSent = false
  } finally {
    saving.value = false
  }
}

async function sendPhoto(file: File, key: string) {
  photoBusy.value = true
  photoError.value = ''
  photoStatus.value = ''
  try {
    const p = await postPhoto(record.value!.observation_id, file, 'MOBILE', '', key)
    photos.value = [...photos.value, p]
    photoStatus.value = '사진을 올렸습니다.'
    pendingPhoto = null
    photoRetry.value = false
    photoInput.value += 1
  } catch (e) {
    const v = describeError(e, ['file', 'channel', 'description'], '사진 올리기')
    photoError.value = v.banner || Object.values(v.fields).join(' ')
    if (v.kind === 'network') {
      photoRetry.value = true
      photoError.value = `${photoError.value} 같은 사진을 다시 보내려면 '사진 다시 보내기'를 눌러 주세요.`
    } else {
      pendingPhoto = null
      photoRetry.value = false
    }
  } finally {
    photoBusy.value = false
  }
}
async function onPhoto(ev: Event) {
  const f = (ev.target as HTMLInputElement).files?.[0]
  if (!f || !record.value || photoBusy.value) return
  const bad = validatePhotoFile(f)
  if (bad) {
    photoError.value = bad
    return
  }
  pendingPhoto = { file: f, key: newIdempotencyKey() }
  await sendPhoto(f, pendingPhoto.key)
}
const retryPhoto = () => (pendingPhoto ? sendPhoto(pendingPhoto.file, pendingPhoto.key) : undefined)

function again() {
  record.value = null
  photos.value = []
  photoStatus.value = ''
  photoError.value = ''
  Object.assign(form, blankForm(today))
  touched.clear()
  submitted.value = false
  serverErrors.value = {}
  void takeSnapshot()
}
const maxCount = MAX_PHOTOS
</script>

<template>
  <div class="growth-mobile">
    <h1>생육조사 입력</h1>
    <p class="growth-lead">생육단계별 측정값을 사진과 함께 기록합니다. 사진은 저장한 뒤에 올릴 수 있습니다.</p>
    <BaseBanner v-if="banner" tone="danger">
      {{ banner }}
      <button v-if="bannerKind === 'network'" type="button" class="btn btn--outline btn--neutral btn--md" :disabled="saving || !online" @click="submit">다시 시도</button>
    </BaseBanner>
    <div class="growth-ctx">
      <strong>{{ farmName }}</strong>
      <span>{{ cycleId || '작형을 선택해 주세요' }}</span>
    </div>

    <template v-if="!record">
      <form id="growth-form" class="growth-mobile growth-mobile--form" novalidate @submit.prevent="submit">
        <div class="gr-field">
          <label class="form-label form-label--required" for="growth-cycle">작형</label>
          <select id="growth-cycle" v-model="cycleId" class="form-control" :class="{ 'is-error': !!cycleError }" :aria-invalid="cycleError ? 'true' : undefined" :aria-describedby="cycleError ? 'growth-cycle-error' : undefined">
            <option value="">작형 선택</option>
            <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
          </select>
          <p v-if="cycleError" id="growth-cycle-error" class="form-error-msg">{{ cycleError }}</p>
        </div>
        <p class="growth-hint" role="note">{{ PROVISIONAL_NOTE }}</p>
        <GrowthFields id-prefix="growth" :form="form" :errors="shown" :stages="stages" :required="required" :max-date="today" @touch="touch" />
      </form>
      <div class="growth-savebar">
        <p v-if="!online" id="growth-offline" class="growth-hint" role="status">{{ offlineReason }}</p>
        <p v-else-if="needValue" id="growth-need" class="growth-hint" role="status">{{ MEASUREMENT_NEEDED_TEXT }}</p>
        <button type="submit" form="growth-form" class="btn btn--filled btn--neutral btn--lg" :disabled="saving || !online || needValue" :aria-busy="saving ? 'true' : undefined" :aria-describedby="!online ? 'growth-offline' : needValue ? 'growth-need' : undefined">저장</button>
      </div>
    </template>

    <template v-else>
      <p class="growth-status" role="status">생육조사를 저장했습니다.</p>
      <section class="growth-section" aria-label="저장한 생육조사">
        <dl class="growth-dl">
          <dt>생육단계</dt><dd>{{ record.growth_stage_name }}</dd>
          <dt>조사일</dt><dd>{{ record.observed_date }}</dd>
        </dl>
      </section>

      <section class="growth-section" aria-label="사진">
        <h2>사진</h2>
        <p class="growth-hint">{{ photos.length }}/{{ maxCount }}장 · 카메라로 바로 찍어 올립니다.</p>
        <p v-if="photoStatus" class="growth-status" role="status">{{ photoStatus }}</p>
        <p v-if="photoError" class="form-error-msg" role="alert">{{ photoError }} <button v-if="photoRetry" type="button" class="btn btn--outline btn--neutral btn--md" :disabled="photoBusy" @click="retryPhoto">사진 다시 보내기</button></p>
        <div class="form-field">
          <label class="form-label" for="growth-photo">사진 추가(카메라)</label>
          <input :key="photoInput" id="growth-photo" class="form-control" type="file" accept="image/*" capture="environment" :disabled="!limits.canAdd || photoBusy || !online" @change="onPhoto" />
        </div>
        <p v-if="!limits.canAdd" class="growth-hint">{{ limits.reason }}</p>
      </section>

      <div class="growth-actions">
        <RouterLink class="btn btn--outline btn--neutral btn--lg" to="/m/home">홈으로</RouterLink>
        <button type="button" class="btn btn--outline btn--neutral btn--lg" @click="again">새 기록 입력</button>
      </div>
    </template>
  </div>
</template>
