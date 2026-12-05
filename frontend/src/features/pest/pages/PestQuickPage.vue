<script setup lang="ts">
// @trace FR-PEST-01 FR-PEST-02 FR-PEST-03 FR-PEST-04 FR-AUTH-04
// SCR-PEST-M-01 병해충 발생 입력·AI 조언 (mobile, /m/pest/new[?crop_cycle_id=]). Spec: screen design Extended v1.15 + API Extended v1.10 section 2. One column, targets >= 44px.
// Required: crop cycle, pest (PEST_TYPE detail), date (default today), severity (3 big buttons); area and action are optional. After the save the screen stays on the
// saved record: photos (camera first, channel MOBILE, 5 at most, a new Idempotency-Key per photo) and 'AI 조언 받기' appear only then. ONLINE ONLY (ADR-0065): offline the
// Save and AI buttons are disabled with the reason, the typed input stays (memory + sessionStorage), nothing is queued; after a dead network or a lost answer the user
// retries and, before sending again, the screen looks whether the record already exists (no duplicate). The AI request has no body: only the record id is used by the
// server. The advice is shown by AiAdviceCard (NFR-PEST-01); a failure (503 stub mode, 429, 409, network) is a notice, the saved record is untouched.
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { newIdempotencyKey } from '@/api'
import BaseBanner from '@/components/BaseBanner.vue'
import { useAccessStore } from '@/shell/access'
import { createPest, listCycles, listPestTypes, listPestsOfCycle, postPhoto, requestAdvice, sendFeedback } from '../api'
import AiAdviceCard from '../components/AiAdviceCard.vue'
import PestFields from '../components/PestFields.vue'
import { describeError, type ErrorKind } from '../errors'
import { FIELDS, MAX_PHOTOS, blankForm, clearDraft, loadDraft, parseArea, photoLimits, saveDraft, toCreateBody, todayKst, validateForm, validatePhotoFile, type FormValues } from '../rules'
import type { AiView, CycleOption, PestPhoto, PestRecord, PestTypeGroup } from '../types'
import '../pest.css'

const access = useAccessStore()
const route = useRoute()
const today = todayKst()
const store = typeof sessionStorage === 'undefined' ? null : sessionStorage
const userKey = computed(() => `${access.me?.user.app_user_id ?? 'anon'}:${access.activeFarmId ?? ''}`)
const lastKey = (): string => `pest-last-cycle:${userKey.value}`

const cycles = ref<CycleOption[]>([])
const groups = ref<PestTypeGroup[]>([])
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

const record = ref<PestRecord | null>(null)
const photos = ref<PestPhoto[]>([])
const photoStatus = ref('')
const photoError = ref('')
const photoBusy = ref(false)
let pendingPhoto: { file: File; key: string } | null = null
const photoRetry = ref(false)
const photoInput = ref(0)

const advice = ref<AiView | null>(null)
const adviceBusy = ref(false)
const adviceError = ref('')
const adviceKind = ref<ErrorKind>('other')
const adviceReused = ref(false)
const feedbackDone = ref(false)
const feedbackBusy = ref(false)
const feedbackError = ref('')

const farmName = computed(() => access.activeFarm?.farm_name ?? '')
const clientErrors = computed(() => validateForm(form, today))
const shown = computed<Record<string, string>>(() => {
  const out: Record<string, string> = {}
  const c = clientErrors.value as Record<string, string>
  for (const k of Object.keys(c)) if (submitted.value || touched.has(k)) out[k] = c[k]
  for (const [k, v] of Object.entries(serverErrors.value)) if (!out[k]) out[k] = v
  return out
})
const cycleError = computed(() => (submitted.value && !cycleId.value ? '작형을 선택해 주세요.' : ''))
const offlineReason = '연결이 없어 저장할 수 없습니다. 입력한 내용은 그대로 유지됩니다. 연결되면 다시 저장해 주세요.'
const limits = computed(() => photoLimits(photos.value, 'MOBILE'))
const canOpenReviewScreen = computed(() => access.can('PEST_DISEASE_VIEW') && !(access.activeRoles.length > 0 && access.activeRoles.every((r) => r === 'FIELD_WORKER')))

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
  if (!cycleId.value || !access.can('PEST_DISEASE_VIEW')) return
  try {
    knownIds.value = new Set((await listPestsOfCycle(cycleId.value)).items.map((r) => r.pest_log_id))
  } catch {
    knownIds.value = null
  }
}

onMounted(async () => {
  window.addEventListener('online', setOnline)
  window.addEventListener('offline', setOffline)
  const d = loadDraft(store, userKey.value)
  if (d) {
    for (const k of FIELDS) (form as Record<string, string>)[k] = d.form[k]
    if (!cycleId.value) cycleId.value = d.crop_cycle_id
  }
  if (!cycleId.value) cycleId.value = store?.getItem(lastKey()) ?? ''
  const [c, g] = await Promise.allSettled([access.activeFarmId ? listCycles(access.activeFarmId) : Promise.resolve([] as CycleOption[]), listPestTypes()])
  if (c.status === 'fulfilled') cycles.value = c.value.filter((x) => x.status !== 'CANCELLED' && x.status !== 'CLOSED')
  else banner.value = '작형 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 열어 주세요.'
  if (g.status === 'fulfilled') groups.value = g.value
  else banner.value = '병해충 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 열어 주세요.'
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
function same(r: PestRecord, body: Record<string, unknown>): boolean {
  const area = (body.damaged_area_m2 as number | undefined) ?? null
  return r.occurred_date === body.occurred_date && r.pest_detail_id === body.pest_detail_id && r.severity_level === body.severity_level && r.damaged_area_m2 === area && (r.action_taken ?? '') === ((body.action_taken as string | undefined) ?? '')
}

function finish(r: PestRecord) {
  clearDraft(store, userKey.value)
  store?.setItem(lastKey(), cycleId.value)
  record.value = r
  photos.value = r.photos
  banner.value = ''
  attemptSent = false
}

async function submit() {
  if (saving.value || !online.value) return
  submitted.value = true
  banner.value = ''
  const errs = Object.keys(clientErrors.value)
  if (!cycleId.value || errs.length > 0) return
  saving.value = true
  const body = toCreateBody(cycleId.value, form)
  try {
    if (attemptSent && knownIds.value) {
      const list = await listPestsOfCycle(cycleId.value)
      const found = list.items.find((r) => !knownIds.value!.has(r.pest_log_id) && same(r, body))
      if (found) {
        finish(found)
        return
      }
    }
    attemptSent = true
    finish(await createPest(body))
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
    const p = await postPhoto(record.value!.pest_log_id, file, 'MOBILE', '', key)
    photos.value = [...photos.value, p]
    photoStatus.value = '사진을 올렸습니다.'
    pendingPhoto = null
    photoRetry.value = false
    photoInput.value += 1
  } catch (e) {
    const v = describeError(e, ['file', 'channel'], '사진 올리기')
    photoError.value = v.banner || Object.values(v.fields).join(' ')
    if (v.kind === 'network') photoRetry.value = true
    else {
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

async function askAdvice() {
  if (!record.value || adviceBusy.value || !online.value) return
  adviceBusy.value = true
  adviceError.value = ''
  adviceReused.value = false
  try {
    const a = await requestAdvice(record.value.pest_log_id)
    advice.value = a
    adviceReused.value = a.reused
    feedbackDone.value = false
    feedbackError.value = ''
  } catch (e) {
    const v = describeError(e, [], 'AI 조언')
    adviceError.value = v.banner
    adviceKind.value = v.kind
  } finally {
    adviceBusy.value = false
  }
}
async function feedback(rating: 'HELPFUL' | 'NOT_HELPFUL') {
  if (!advice.value || feedbackBusy.value || feedbackDone.value || !online.value) return
  feedbackBusy.value = true
  feedbackError.value = ''
  try {
    await sendFeedback(advice.value.response_id, rating, '')
    feedbackDone.value = true
  } catch (e) {
    feedbackError.value = describeError(e, [], '의견 보내기').banner
  } finally {
    feedbackBusy.value = false
  }
}

function again() {
  record.value = null
  photos.value = []
  advice.value = null
  adviceError.value = ''
  photoStatus.value = ''
  photoError.value = ''
  Object.assign(form, blankForm(today))
  touched.clear()
  submitted.value = false
  void takeSnapshot()
}
const adviceReason = '연결이 없어 AI 조언을 요청할 수 없습니다. 연결되면 다시 눌러 주세요.'
const maxCount = MAX_PHOTOS
void parseArea
</script>

<template>
  <div class="pest-mobile">
    <h1>병해충 발생 입력</h1>
    <p class="pest-lead">발생한 병해충을 사진과 함께 기록합니다. AI 조언은 저장한 뒤에 참고용으로 받을 수 있습니다.</p>
    <BaseBanner v-if="banner" tone="danger">
      {{ banner }}
      <button v-if="bannerKind === 'network'" type="button" class="btn btn--outline btn--neutral btn--md" :disabled="saving || !online" @click="submit">다시 시도</button>
    </BaseBanner>
    <div class="pest-ctx">
      <strong>{{ farmName }}</strong>
      <span>{{ cycleId || '작형을 선택해 주세요' }}</span>
    </div>

    <template v-if="!record">
      <form id="pest-form" class="pest-mobile pest-mobile--form" novalidate @submit.prevent="submit">
        <div class="form-field">
          <label class="form-label form-label--required" for="pest-cycle">작형</label>
          <select id="pest-cycle" v-model="cycleId" class="form-control" :class="{ 'is-error': !!cycleError }" :aria-invalid="cycleError ? 'true' : undefined" :aria-describedby="cycleError ? 'pest-cycle-error' : undefined">
            <option value="">작형 선택</option>
            <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
          </select>
          <p v-if="cycleError" id="pest-cycle-error" class="form-error-msg">{{ cycleError }}</p>
        </div>
        <PestFields id-prefix="pest" :form="form" :errors="shown" :groups="groups" :max-date="today" @touch="touch" />
      </form>
      <div class="pest-savebar">
        <p v-if="!online" id="pest-offline" class="pest-hint" role="status">{{ offlineReason }}</p>
        <button type="submit" form="pest-form" class="btn btn--filled btn--neutral btn--lg" :disabled="saving || !online" :aria-busy="saving ? 'true' : undefined" :aria-describedby="!online ? 'pest-offline' : undefined">저장</button>
      </div>
    </template>

    <template v-else>
      <p class="pest-status" role="status">병해충 기록을 저장했습니다.</p>
      <section class="pest-section" aria-label="저장한 병해충 기록">
        <dl class="pest-dl">
          <dt>병해충</dt><dd>{{ record.pest_detail_name }}</dd>
          <dt>발생일</dt><dd>{{ record.occurred_date }}</dd>
        </dl>
      </section>

      <section class="pest-section" aria-label="사진">
        <h2>사진</h2>
        <p class="pest-hint">{{ photos.length }}/{{ maxCount }}장 · 카메라로 바로 찍어 올립니다.</p>
        <p v-if="photoStatus" class="pest-status" role="status">{{ photoStatus }}</p>
        <p v-if="photoError" class="form-error-msg" role="alert">{{ photoError }} <button v-if="photoRetry" type="button" class="btn btn--outline btn--neutral btn--md" :disabled="photoBusy" @click="retryPhoto">사진 다시 보내기</button></p>
        <div class="form-field">
          <label class="form-label" for="pest-photo">사진 추가(카메라)</label>
          <input :key="photoInput" id="pest-photo" class="form-control" type="file" accept="image/*" capture="environment" :disabled="!limits.canAdd || photoBusy || !online" @change="onPhoto" />
        </div>
        <p v-if="!limits.canAdd" class="pest-hint">{{ limits.reason }}</p>
      </section>

      <section class="pest-section" aria-label="AI 조언 결과">
        <h2>AI 조언</h2>
        <p class="pest-hint">참고용입니다. 확정 진단이나 방제 지시가 아니며, 농약·비료 수치는 검토 전에는 확정값이 아닙니다.</p>
        <button type="button" class="btn btn--filled btn--neutral btn--lg" :disabled="adviceBusy || !online" :aria-busy="adviceBusy ? 'true' : undefined" @click="askAdvice">{{ advice ? '조언 다시 받기' : 'AI 조언 받기' }}</button>
        <p v-if="!online" class="pest-hint" role="status">{{ adviceReason }}</p>
        <p v-if="adviceBusy" class="pest-hint" role="status">AI 조언을 만드는 중입니다. 잠시만 기다려 주세요.</p>
        <BaseBanner v-if="adviceError" tone="danger">
          {{ adviceError }}
          <button v-if="adviceKind !== 'closed'" type="button" class="btn btn--outline btn--neutral btn--md" :disabled="adviceBusy || !online" @click="askAdvice">다시 시도</button>
        </BaseBanner>
        <p v-if="adviceReused" class="pest-hint" role="status">방금 받은 조언을 다시 보여 드립니다.</p>
        <AiAdviceCard v-if="advice" :advice="advice">
          <div class="pest-feedback">
            <button type="button" class="btn btn--outline btn--neutral btn--md" :disabled="feedbackDone || feedbackBusy || !online" @click="feedback('HELPFUL')">도움됨</button>
            <button type="button" class="btn btn--outline btn--neutral btn--md" :disabled="feedbackDone || feedbackBusy || !online" @click="feedback('NOT_HELPFUL')">도움 안 됨</button>
          </div>
          <p v-if="!online" class="pest-hint" role="status">연결이 없어 의견을 보낼 수 없습니다. 연결되면 다시 눌러 주세요.</p>
          <p v-if="feedbackDone" class="pest-status" role="status">의견을 보냈습니다. 고맙습니다.</p>
          <p v-if="feedbackError" class="form-error-msg" role="alert">{{ feedbackError }}</p>
        </AiAdviceCard>
        <RouterLink v-if="advice && canOpenReviewScreen" class="btn btn--outline btn--neutral btn--md" :to="{ path: '/pest/ai-reviews', query: { response_id: advice.response_id } }">검토 화면에서 확인</RouterLink>
      </section>

      <div class="pest-actions">
        <RouterLink class="btn btn--outline btn--neutral btn--lg" to="/m/home">홈으로</RouterLink>
        <button type="button" class="btn btn--outline btn--neutral btn--lg" @click="again">새 기록 입력</button>
      </div>
    </template>
  </div>
</template>
