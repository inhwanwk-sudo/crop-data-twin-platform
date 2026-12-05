<script setup lang="ts">
// @trace FR-HARV-01 FR-HARV-03 FR-HARV-04 FR-AUTH-04
// SCR-HARV-M-01 수확 기록 입력 (mobile, /m/harvest/new[?crop_cycle_id=]). Spec: screen design Core v1.33 + API Core v1.26 section 11. One column, targets >= 48px.
// Required: date (default today), raw quantity (> 0, error as soon as it is typed), moisture (0..100; the API requires it); the four stage quantities are a folded,
// optional section sent in the same request. ONLINE ONLY (ADR-0065): offline the Save button is disabled with the reason and the input stays; the typed values are
// also kept in sessionStorage. After a dead network or a lost answer the user retries; before sending again the screen looks whether the record already exists.
// No price, amount or cost field exists for any role.
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import { useAccessStore } from '@/shell/access'
import { createHarvest, listCycles, listHarvests } from '../api'
import HarvestFields from '../components/HarvestFields.vue'
import { describeError } from '../errors'
import { FIELDS, STAGE_FIELDS, blankForm, clearDraft, harvestableCycle, loadDraft, saveDraft, toCreateBody, todayKst, validateForm, type FormValues } from '../rules'
import type { CycleOption, HarvestRecord } from '../types'
import '../harvest.css'

const access = useAccessStore()
const route = useRoute()
const router = useRouter()
const today = todayKst()
const store = typeof sessionStorage === 'undefined' ? null : sessionStorage
const userKey = computed(() => `${access.me?.user.app_user_id ?? 'anon'}:${access.activeFarmId ?? ''}`)
const lastKey = (): string => `harvest-last-cycle:${userKey.value}`

const cycles = ref<CycleOption[]>([])
const cycleId = ref(typeof route.query.crop_cycle_id === 'string' ? route.query.crop_cycle_id : '')
const form = reactive<FormValues>(blankForm(today))
const touched = reactive(new Set<string>())
const submitted = ref(false)
const serverErrors = ref<Record<string, string>>({})
const banner = ref('')
const networkFailed = ref(false)
const saving = ref(false)
const stagesOpen = ref(false)
const online = ref(typeof navigator === 'undefined' ? true : navigator.onLine)
const done = ref('')
/** Ids of the cycle's live records when the form opened; a record of the same values that is not among them is the one a lost answer stored. */
const knownIds = ref<Set<string> | null>(null)
let attemptSent = false

const farmName = computed(() => access.activeFarm?.farm_name ?? '')
const clientErrors = computed(() => validateForm(form, today))
const shown = computed<Record<string, string>>(() => {
  const out: Record<string, string> = {}
  const c = clientErrors.value
  for (const k of Object.keys(c)) if (submitted.value || touched.has(k)) out[k] = c[k]
  for (const [k, v] of Object.entries(serverErrors.value)) if (!out[k]) out[k] = v
  return out
})
const cycleError = computed(() => (submitted.value && !cycleId.value ? '작형을 선택해 주세요.' : ''))
const offlineReason = '연결이 없어 저장할 수 없습니다. 입력한 내용은 그대로 유지됩니다. 연결되면 다시 저장해 주세요.'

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
  if (!cycleId.value || !access.can('HARVEST_VIEW')) return
  try {
    knownIds.value = new Set((await listHarvests(cycleId.value)).items.map((r) => r.harvest_log_id))
  } catch {
    knownIds.value = null
  }
}

onMounted(async () => {
  window.addEventListener('online', setOnline)
  window.addEventListener('offline', setOffline)
  const d = loadDraft(store, userKey.value)
  if (d) {
    for (const k of FIELDS) form[k] = d.form[k]
    if (!cycleId.value) cycleId.value = d.crop_cycle_id
    stagesOpen.value = STAGE_FIELDS.some((k) => d.form[k] !== '')
  }
  if (!cycleId.value) cycleId.value = store?.getItem(lastKey()) ?? ''
  try {
    if (access.activeFarmId) cycles.value = (await listCycles(access.activeFarmId)).filter((c) => harvestableCycle(c.status))
  } catch {
    banner.value = '작형 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 열어 주세요.'
  }
  if (cycleId.value && !cycles.value.some((c) => c.crop_cycle_id === cycleId.value)) cycleId.value = ''
  await takeSnapshot()
})
onBeforeUnmount(() => {
  window.removeEventListener('online', setOnline)
  window.removeEventListener('offline', setOffline)
})
watch([form, cycleId], () => saveDraft(store, userKey.value, { crop_cycle_id: cycleId.value, form: { ...form } }), { deep: true })
watch(cycleId, () => {
  attemptSent = false
  void takeSnapshot()
})

/** Did an earlier, unanswered attempt store this very record? (same values) */
function same(r: HarvestRecord, body: Record<string, unknown>): boolean {
  const eq = (a: number | null, k: string) => (a ?? null) === ((body[k] as number | undefined) ?? null)
  return (
    r.harvest_date === body.harvest_date &&
    eq(r.raw_harvest_qty, 'raw_harvest_qty') &&
    eq(r.moisture_percent, 'moisture_percent') &&
    eq(r.dried_qty, 'dried_qty') &&
    eq(r.processed_qty, 'processed_qty') &&
    eq(r.marketable_qty, 'marketable_qty') &&
    eq(r.non_marketable_qty, 'non_marketable_qty')
  )
}

async function finish() {
  clearDraft(store, userKey.value)
  store?.setItem(lastKey(), cycleId.value)
  const cycle = cycleId.value
  if (access.can('HARVEST_VIEW')) {
    await router.push({ path: '/harvest', query: { crop_cycle_id: cycle, saved: '1' } })
    return
  }
  done.value = '수확 기록을 저장했습니다.'
  Object.assign(form, blankForm(today))
  touched.clear()
  submitted.value = false
  attemptSent = false
}

async function submit() {
  if (saving.value || !online.value) return
  submitted.value = true
  banner.value = ''
  networkFailed.value = false
  done.value = ''
  const errs = Object.keys(clientErrors.value)
  if (!cycleId.value || errs.length > 0) {
    if (errs.some((k) => (STAGE_FIELDS as readonly string[]).includes(k))) stagesOpen.value = true
    return
  }
  saving.value = true
  const body = toCreateBody(cycleId.value, form)
  try {
    if (attemptSent && knownIds.value) {
      const list = await listHarvests(cycleId.value)
      if (list.items.some((r) => !knownIds.value!.has(r.harvest_log_id) && same(r, body))) {
        await finish()
        return
      }
    }
    attemptSent = true
    await createHarvest(body)
    await finish()
  } catch (e) {
    const v = describeError(e, FIELDS, '저장')
    serverErrors.value = v.fields
    banner.value = v.banner
    networkFailed.value = v.network
    if (!v.network) attemptSent = false
    if (Object.keys(v.fields).some((k) => (STAGE_FIELDS as readonly string[]).includes(k))) stagesOpen.value = true
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="hv-mobile">
    <h1>수확 기록 입력</h1>
    <p class="hv-lead">수확일마다 원물수확량을 기록합니다. 단계별 수량은 필요할 때만 펼쳐 입력하세요.</p>
    <p v-if="done" class="hv-status" role="status">{{ done }}</p>
    <BaseBanner v-if="banner" tone="danger">
      {{ banner }}
      <button v-if="networkFailed" type="button" class="btn btn--outline btn--neutral btn--md" :disabled="saving || !online" @click="submit">다시 시도</button>
    </BaseBanner>
    <div class="hv-ctx">
      <strong>{{ farmName }}</strong>
      <span>{{ cycleId || '작형을 선택해 주세요' }}</span>
    </div>

    <form id="hv-form" class="hv-mobile" novalidate @submit.prevent="submit">
      <div class="form-field">
        <label class="form-label form-label--required" for="hv-cycle">작형</label>
        <select id="hv-cycle" v-model="cycleId" class="form-control" :class="{ 'is-error': !!cycleError }" :aria-invalid="cycleError ? 'true' : undefined" :aria-describedby="cycleError ? 'hv-cycle-error' : undefined">
          <option value="">작형 선택</option>
          <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
        <p v-if="cycleError" id="hv-cycle-error" class="form-error-msg">{{ cycleError }}</p>
      </div>
      <HarvestFields part="main" id-prefix="hv" :form="form" :errors="shown" :max-date="today" @touch="touch" />
      <button type="button" class="btn btn--outline btn--neutral btn--md hv-stage-toggle" :aria-expanded="stagesOpen ? 'true' : 'false'" aria-controls="hv-stages" @click="stagesOpen = !stagesOpen">
        단계별 수량 <span aria-hidden="true">{{ stagesOpen ? '접기' : '펼치기' }}</span>
      </button>
      <div v-show="stagesOpen" id="hv-stages">
        <HarvestFields part="stages" id-prefix="hv" :form="form" :errors="shown" @touch="touch" />
        <p class="hv-hint">원물수확량 ≥ 건조후 ≥ 가공후 ≥ 판매가능 + 비상품 순서로 입력합니다.</p>
      </div>
    </form>

    <div class="hv-savebar">
      <p v-if="!online" id="hv-offline" class="hv-hint" role="status">{{ offlineReason }}</p>
      <button type="submit" form="hv-form" class="btn btn--filled btn--neutral btn--lg" :disabled="saving || !online" :aria-busy="saving ? 'true' : undefined" :aria-describedby="!online ? 'hv-offline' : undefined">저장</button>
    </div>
  </div>
</template>
