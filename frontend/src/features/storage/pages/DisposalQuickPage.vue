<script setup lang="ts">
// @trace FR-STORE-04 FR-AUTH-04
// SCR-STORE-M-01 폐기 등록(증빙 촬영) (mobile, /m/storage/disposal/new[?lot=]). Spec: screen design Extended v1.15 + API Extended v1.10 section 5 (POST /storage-lots/{id}/disposals).
// One column, targets >= 48px, the request button fixed at the bottom. Required: a lot that still has stock (a lot with balance 0 is not offered), the quantity (> 0 and not above the
// balance, the server judges again), the date (default today), the reason and 1..5 evidence photos (camera first; ADR-0106: the 1-photo rule is gone). The request creates a PENDING
// disposal: the stock does NOT drop before an approver (FARM_OWNER / FARM_MANAGER, never the requester) approves it on SCR-STORE-03. NO money field exists here for any role. ONLINE ONLY
// (ADR-0065): offline the button is disabled with the reason and everything typed, photos included, stays. After a dead network or a lost answer the user retries; before sending again
// the screen looks whether the disposal the unanswered attempt may have stored already exists (the POST is not an Idempotency-Key API). Saved -> "승인 대기" notice, back to SCR-HOME-M-01.
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { useAccessStore } from '@/shell/access'
import { createDisposal, listLots, listTransactions } from '../api'
import { describeError } from '../errors'
import { DISPOSAL_FIELDS, MAX_PHOTOS, blankDisposalForm, formatQty, parseQty, todayKst, toDisposalFormData, validateDisposal, validatePhotoFile, type DisposalForm } from '../rules'
import type { Lot, Txn } from '../types'
import '../storage.css'

const access = useAccessStore()
const route = useRoute()
const router = useRouter()
const today = todayKst()
const meId = computed(() => access.me?.user.app_user_id ?? null)

interface Picked {
  file: File
  url: string
}
const lots = ref<Lot[]>([])
const form = reactive<DisposalForm>({ ...blankDisposalForm(today), storage_lot_id: typeof route.query.lot === 'string' ? route.query.lot : '' })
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

const farmName = computed(() => access.activeFarm?.farm_name ?? '')
const options = computed(() => lots.value.filter((l) => !l.cancelled && l.balance_qty > 0))
const chosen = computed(() => lots.value.find((l) => l.storage_lot_id === form.storage_lot_id) ?? null)
const clientErrors = computed(() => validateDisposal(form, chosen.value ? chosen.value.balance_qty : null, picked.value.length, today))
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

async function readLots(): Promise<void> {
  if (!access.activeFarmId) return
  lots.value = (await listLots(access.activeFarmId)).items
}
async function takeSnapshot() {
  knownIds.value = null
  if (!form.storage_lot_id) return
  try {
    knownIds.value = new Set((await listTransactions(form.storage_lot_id)).items.map((t) => t.inventory_txn_id))
  } catch {
    knownIds.value = null
  }
}

onMounted(async () => {
  window.addEventListener('online', setOnline)
  window.addEventListener('offline', setOffline)
  try {
    await readLots()
  } catch {
    banner.value = '로트 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 열어 주세요.'
  }
  if (form.storage_lot_id && !options.value.some((l) => l.storage_lot_id === form.storage_lot_id)) form.storage_lot_id = ''
  await takeSnapshot()
})
onBeforeUnmount(() => {
  window.removeEventListener('online', setOnline)
  window.removeEventListener('offline', setOffline)
  if (timer) clearTimeout(timer)
  for (const p of picked.value) URL.revokeObjectURL(p.url)
})
watch(
  () => form.storage_lot_id,
  () => {
    attemptSent = false
    void takeSnapshot()
  },
)

/** Did an earlier, unanswered attempt store this very disposal? (a PENDING DISPOSAL of mine with the same values, not known when the lot was chosen) */
function same(t: Txn): boolean {
  return (
    !!knownIds.value &&
    !knownIds.value.has(t.inventory_txn_id) &&
    t.txn_type === 'DISPOSAL' &&
    t.approval_status === 'PENDING' &&
    t.created_by === meId.value &&
    t.txn_qty === parseQty(form.txn_qty) &&
    t.txn_date === form.txn_date &&
    t.reason === form.reason.trim()
  )
}

function finish() {
  done.value = '폐기 승인을 요청했습니다. 승인 대기 중이며 승인 전에는 재고가 줄지 않습니다.'
  const goHome = access.can('WORK_PLAN_VIEW')
  Object.assign(form, blankDisposalForm(today))
  for (const p of picked.value) URL.revokeObjectURL(p.url)
  picked.value = []
  touched.clear()
  submitted.value = false
  serverErrors.value = {}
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
    if (attemptSent && knownIds.value) {
      const fresh = await listTransactions(form.storage_lot_id)
      if (fresh.items.some(same)) {
        finish()
        return
      }
    }
    attemptSent = true
    await createDisposal(form.storage_lot_id, toDisposalFormData(form, picked.value.map((p) => p.file), 'MOBILE'))
    finish()
  } catch (e) {
    const v = describeError(e, [...DISPOSAL_FIELDS, 'evidence_photos', 'channel'], '저장')
    serverErrors.value = v.fields
    banner.value = v.banner
    if (v.closed) closedMonth.value = form.txn_date.slice(0, 7)
    networkFailed.value = v.network
    if (!v.network) {
      attemptSent = false
      if (e && typeof e === 'object' && 'status' in e && (e as { status: number }).status === 409) void readLots().catch(() => undefined) // the stock moved: show the new balance
    }
  } finally {
    saving.value = false
  }
}
const describedBy = (k: string, id: string) => (shown.value[k] ? id : undefined)
</script>

<template>
  <div class="st-mobile">
    <h1>폐기 등록</h1>
    <p class="st-lead">폐기할 수량·사유를 증빙 사진과 함께 기록해 승인을 요청합니다. 승인 전에는 재고가 줄지 않습니다. 금액은 이 화면에서 다루지 않습니다.</p>
    <p v-if="done" class="st-status" role="status">{{ done }}</p>
    <ClosedAwareBanner v-if="banner" :text="banner" :month="closedMonth || undefined" :crop-cycle-id="closedMonth && chosen ? chosen.crop_cycle_id : undefined">
      <button v-if="networkFailed" type="button" class="btn btn--outline btn--neutral btn--md" :disabled="saving || !online" @click="submit">다시 시도</button>
    </ClosedAwareBanner>
    <div class="st-ctx">
      <strong>{{ farmName }}</strong>
      <span>{{ chosen ? `작형 ${chosen.crop_cycle_id} · 잔량 ${formatQty(chosen.balance_qty)}kg` : '로트를 선택해 주세요' }}</span>
    </div>

    <form id="st-form" class="st-mobile" novalidate @submit.prevent="submit">
      <div class="form-field">
        <label class="form-label form-label--required" for="st-lot">로트</label>
        <select id="st-lot" v-model="form.storage_lot_id" class="form-control" :class="{ 'is-error': !!shown.storage_lot_id }" aria-required="true" :aria-invalid="shown.storage_lot_id ? 'true' : undefined" :aria-describedby="describedBy('storage_lot_id', 'st-lot-error')" @change="touch('storage_lot_id')">
          <option value="">로트 선택</option>
          <option v-for="l in options" :key="l.storage_lot_id" :value="l.storage_lot_id">{{ l.lot_code }} · {{ l.crop_cycle_id }} · 잔량 {{ formatQty(l.balance_qty) }}kg</option>
        </select>
        <p v-if="shown.storage_lot_id" id="st-lot-error" class="form-error-msg">{{ shown.storage_lot_id }}</p>
      </div>

      <div class="form-field">
        <label class="form-label form-label--required" for="st-qty">폐기수량(kg)</label>
        <input id="st-qty" v-model="form.txn_qty" type="text" inputmode="decimal" autocomplete="off" class="form-control" :class="{ 'is-error': !!shown.txn_qty }" aria-required="true" :aria-invalid="shown.txn_qty ? 'true' : undefined" :aria-describedby="describedBy('txn_qty', 'st-qty-error')" @blur="touch('txn_qty')" />
        <p v-if="shown.txn_qty" id="st-qty-error" class="form-error-msg">{{ shown.txn_qty }}</p>
      </div>

      <div class="form-field">
        <label class="form-label form-label--required" for="st-date">폐기일</label>
        <input id="st-date" v-model="form.txn_date" type="date" :max="today" class="form-control" :class="{ 'is-error': !!shown.txn_date }" aria-required="true" :aria-invalid="shown.txn_date ? 'true' : undefined" :aria-describedby="describedBy('txn_date', 'st-date-error')" @blur="touch('txn_date')" />
        <p v-if="shown.txn_date" id="st-date-error" class="form-error-msg">{{ shown.txn_date }}</p>
      </div>

      <div class="form-field">
        <label class="form-label form-label--required" for="st-reason">폐기사유</label>
        <textarea id="st-reason" v-model="form.reason" rows="3" class="form-control" :class="{ 'is-error': !!shown.reason }" aria-required="true" :aria-invalid="shown.reason ? 'true' : undefined" :aria-describedby="describedBy('reason', 'st-reason-error')" @blur="touch('reason')" />
        <p v-if="shown.reason" id="st-reason-error" class="form-error-msg">{{ shown.reason }}</p>
      </div>

      <div class="form-field">
        <span id="st-photo-label" class="form-label form-label--required">증빙사진</span>
        <p class="st-hint" aria-live="polite">증빙사진 {{ picked.length }}/{{ MAX_PHOTOS }}장</p>
        <div class="st-actions">
          <label class="btn btn--filled btn--neutral btn--md st-pick">
            <input type="file" accept="image/jpeg,image/png,image/heic,image/heif" capture="environment" @change="addFiles(($event.target as HTMLInputElement).files, $event.target as HTMLInputElement)" />
            사진 촬영
          </label>
          <label class="btn btn--outline btn--neutral btn--md st-pick">
            <input type="file" accept="image/jpeg,image/png,image/heic,image/heif" multiple @change="addFiles(($event.target as HTMLInputElement).files, $event.target as HTMLInputElement)" />
            앨범에서 선택
          </label>
        </div>
        <ul v-if="picked.length > 0" class="st-photos" aria-label="선택한 증빙사진">
          <li v-for="(p, i) in picked" :key="p.url">
            <img :src="p.url" :alt="`증빙사진 ${i + 1}`" />
            <button type="button" class="btn btn--outline btn--neutral btn--md" @click="removePhoto(i)">사진 {{ i + 1 }} 제외</button>
          </li>
        </ul>
        <p v-if="photoNotice" class="form-error-msg">{{ photoNotice }}</p>
        <p v-if="shown.evidence_photos && !photoNotice" id="st-photo-error" class="form-error-msg">{{ shown.evidence_photos }}</p>
      </div>
    </form>

    <div class="st-savebar">
      <p v-if="!online" id="st-offline" class="st-hint" role="status">{{ offlineReason }}</p>
      <button type="submit" form="st-form" class="btn btn--filled btn--neutral btn--lg" :disabled="saving || !online" :aria-busy="saving ? 'true' : undefined" :aria-describedby="!online ? 'st-offline' : undefined">폐기 승인 요청</button>
    </div>
  </div>
</template>
