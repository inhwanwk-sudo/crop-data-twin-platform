<script setup lang="ts">
// @trace FR-STORE-01 FR-STORE-03 FR-AUTH-04 FR-AUTH-25
// SCR-STORE-01 저장 로트 목록·입고·손실 현황 (PC, /storage[?cycle=]). Spec: screen design Extended v1.15 + API Extended v1.10 section 5. The cycle is required (HG-07): without it nothing
// is read and the entry form waits. List: 로트코드 / 위치 / 입고일 / 입고량 / 잔량 / 승인 대기 폐기량 — the balance is the SERVER's sum of events, the pending disposal quantity its own
// column (never added up here, ADR-0003); filter 잔량 있는 로트만 (HG-09). Entry form: 로트코드 blank = the server assigns one; the first lot of a cycle asks for a confirmation (sales switch to
// lot allocation, ADR-0055); over the entry limit = the server's 409 sentence next to 입고량. Row actions: 상세 (SCR-STORE-02), 정정 (lot_code and location + reason only: the quantity is
// corrected by an ADJUSTMENT on SCR-STORE-02, ADR-0054), 저장 로트 취소 (reason; never a delete). Loss card: 손실수량 = 감모 + 승인 폐기, 승인 대기 폐기량 apart, 손실액 and kg당 생산원가
// from the server for PROFIT_VIEW holders only (a FIELD_WORKER neither sees nor requests an amount). ONLINE ONLY (ADR-0065): offline the save is blocked with the reason and the input stays;
// after a dead network or a lost answer the retry first looks for the lot the unanswered attempt may have stored.
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import BaseButton from '@/components/BaseButton.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { useAccessStore } from '@/shell/access'
import { cancelLot, createLot, getLoss, listCycles, listLots, patchLot } from '../api'
import { describeError } from '../errors'
import { blankLotForm, formatMoney, formatQty, lotCreateBody, lotFixFormOf, lotPatchBody, parseQty, todayKst, validateLotForm, validateReason, LOT_FIELDS, type LotFixForm, type LotForm } from '../rules'
import type { CycleOption, Loss, Lot } from '../types'
import '../storage.css'

const access = useAccessStore()
const route = useRoute()
const today = todayKst()

const canWrite = computed(() => access.can('STORAGE_CREATE'))
const canApprove = computed(() => access.can('STORAGE_APPROVE'))
const showMoney = computed(() => access.can('PROFIT_VIEW')) // loss amount and cost per kg: PROFIT_VIEW holders only (FIELD_WORKER never)
const workerOnly = computed(() => access.activeRoles.length > 0 && access.activeRoles.every((r) => r === 'FIELD_WORKER'))
const meId = computed(() => access.me?.user.app_user_id ?? null)

const cycles = ref<CycleOption[]>([])
const cycle = ref(typeof route.query.cycle === 'string' ? route.query.cycle : '')
const onlyBalance = ref(false)
const lots = ref<Lot[]>([])
const loss = ref<Loss | null>(null)
const loaded = ref(false)
const loading = ref(false)
const status = ref('')
const banner = ref('')
const bannerRead = ref(false)
const bannerNetwork = ref(false)
const closedMonth = ref('')

// entry form
const form = reactive<LotForm>(blankLotForm(today))
const submitted = ref(false)
const touched = reactive(new Set<string>())
const serverErrors = ref<Record<string, string>>({})
const saving = ref(false)
const online = ref(typeof navigator === 'undefined' ? true : navigator.onLine)
const confirmOpen = ref(false)
const firstConfirmed = ref(false)
const knownIds = ref<Set<string> | null>(null)
let attemptSent = false
const confirmRef = ref<HTMLButtonElement | null>(null)

// correction / cancel of one lot
const selectedId = ref('')
const mode = ref<'none' | 'fix' | 'cancel'>('none')
const fix = reactive<LotFixForm>({ lot_code: '', location: '' })
const reason = ref('')
const reasonError = ref('')
const fixErrors = ref<Record<string, string>>({})
const busy = ref(false)

const selected = computed(() => lots.value.find((l) => l.storage_lot_id === selectedId.value) ?? null)
const shownLots = computed(() => (onlyBalance.value ? lots.value.filter((l) => l.balance_qty > 0) : lots.value))
const clientErrors = computed(() => validateLotForm(form, today))
const shown = computed<Record<string, string>>(() => {
  const out: Record<string, string> = {}
  for (const [k, v] of Object.entries(clientErrors.value)) if (submitted.value || touched.has(k)) out[k] = v
  for (const [k, v] of Object.entries(serverErrors.value)) if (!out[k]) out[k] = v
  return out
})
const offlineReason = '연결이 없어 저장할 수 없습니다. 입력한 내용은 그대로 유지됩니다. 연결되면 다시 저장해 주세요.'
const formBlocked = computed(() => (!cycle.value ? '작형을 먼저 선택해 주세요.' : ''))

function touch(k: string) {
  touched.add(k)
  const next = { ...serverErrors.value }
  delete next[k]
  serverErrors.value = next
}
const setOnline = () => (online.value = true)
const setOffline = () => (online.value = false)

/** Why 정정 / 저장 로트 취소 is unavailable for a lot ('' = available). A field worker corrects only the lots they registered (server rule, 403 otherwise). */
function rowBlock(l: Lot): string {
  if (workerOnly.value && l.created_by !== meId.value) return '정정·취소는 본인이 등록한 로트만 처리할 수 있습니다.'
  return ''
}

async function load() {
  if (!access.activeFarmId || !cycle.value) return
  loading.value = true
  banner.value = ''
  closedMonth.value = ''
  bannerRead.value = false
  bannerNetwork.value = false
  const farm = access.activeFarmId
  const [a, b] = await Promise.allSettled([listLots(farm, cycle.value), getLoss(cycle.value, showMoney.value)])
  let failure: unknown = null
  if (a.status === 'fulfilled') {
    lots.value = a.value.items
    loaded.value = true
    if (selectedId.value && !a.value.items.some((l) => l.storage_lot_id === selectedId.value)) closePanel(true)
  } else failure = a.reason
  if (b.status === 'fulfilled') loss.value = b.value
  else failure = failure ?? b.reason
  if (failure) {
    const v = describeError(failure, [], '조회')
    banner.value = v.banner
    bannerRead.value = true
    bannerNetwork.value = v.network
  }
  loading.value = false
}

async function pickCycle() {
  status.value = ''
  closePanel(true)
  lots.value = []
  loss.value = null
  loaded.value = false
  attemptSent = false
  knownIds.value = null
  firstConfirmed.value = false
  if (!cycle.value) {
    banner.value = ''
    return
  }
  await load()
  knownIds.value = new Set(lots.value.map((l) => l.storage_lot_id))
}

function closePanel(clear = false) {
  mode.value = 'none'
  reason.value = ''
  reasonError.value = ''
  fixErrors.value = {}
  if (clear) selectedId.value = ''
}
function start(l: Lot, m: 'fix' | 'cancel') {
  closePanel()
  selectedId.value = l.storage_lot_id
  banner.value = ''
  closedMonth.value = ''
  status.value = ''
  if (m === 'fix') Object.assign(fix, lotFixFormOf(l))
  mode.value = m
}

// ---- entry ----------------------------------------------------------------------------------------------------------
function same(l: Lot): boolean {
  return (
    !!knownIds.value &&
    !knownIds.value.has(l.storage_lot_id) &&
    l.created_by === meId.value &&
    l.crop_cycle_id === cycle.value &&
    l.initial_qty === parseQty(form.initial_qty) &&
    l.stored_at === form.stored_at &&
    (form.lot_code.trim() === '' || l.lot_code === form.lot_code.trim()) &&
    (form.location.trim() === '' || l.location === form.location.trim())
  )
}
function finishEntry() {
  status.value = '저장 로트를 입고했습니다.'
  Object.assign(form, blankLotForm(today))
  touched.clear()
  submitted.value = false
  serverErrors.value = {}
  attemptSent = false
}

function submit() {
  if (saving.value || !online.value || !cycle.value) return
  submitted.value = true
  banner.value = ''
  closedMonth.value = ''
  bannerRead.value = false
  bannerNetwork.value = false
  status.value = ''
  if (Object.keys(clientErrors.value).length > 0) return
  if (loaded.value && lots.value.length === 0 && !firstConfirmed.value && !attemptSent) {
    confirmOpen.value = true
    setTimeout(() => confirmRef.value?.focus(), 0)
    return
  }
  void doCreate()
}
function confirmFirst() {
  confirmOpen.value = false
  firstConfirmed.value = true
  void doCreate()
}
async function doCreate() {
  if (saving.value) return
  saving.value = true
  try {
    if (attemptSent && knownIds.value && access.activeFarmId) {
      const fresh = await listLots(access.activeFarmId, cycle.value)
      if (fresh.items.some(same)) {
        finishEntry()
        await load()
        knownIds.value = new Set(lots.value.map((l) => l.storage_lot_id))
        return
      }
    }
    attemptSent = true
    await createLot(lotCreateBody(cycle.value, form))
    finishEntry()
    await load()
    knownIds.value = new Set(lots.value.map((l) => l.storage_lot_id))
  } catch (e) {
    const v = describeError(e, [...LOT_FIELDS, 'crop_cycle_id'], '저장')
    serverErrors.value = v.fields
    banner.value = v.banner
    if (v.closed) closedMonth.value = form.stored_at.slice(0, 7)
    bannerNetwork.value = v.network
    bannerRead.value = false
    if (!v.network) attemptSent = false
  } finally {
    saving.value = false
  }
}

// ---- correction / cancel ---------------------------------------------------------------------------------------------
function failRow(e: unknown, verb: '저장' | '취소', known: string[]) {
  const v = describeError(e, [...known, 'reason'], verb)
  const { reason: r, ...rest } = v.fields
  fixErrors.value = rest
  if (r) reasonError.value = r
  banner.value = v.banner
  bannerNetwork.value = false
  bannerRead.value = false
  closedMonth.value = v.closed && selected.value ? selected.value.stored_at.slice(0, 7) : ''
}
async function saveFix() {
  const l = selected.value
  if (!l || busy.value) return
  banner.value = ''
  closedMonth.value = ''
  status.value = ''
  reasonError.value = ''
  fixErrors.value = {}
  const body = lotPatchBody(l, fix, reason.value)
  if (!body) {
    banner.value = '바뀐 내용이 없습니다. 로트코드나 위치를 수정한 뒤 저장해 주세요.'
    return
  }
  if (fix.lot_code.trim() === '') {
    fixErrors.value = { lot_code: '로트코드는 비워 둘 수 없습니다.' }
    return
  }
  const r = validateReason(reason.value, '정정 사유')
  if (r) {
    reasonError.value = r
    return
  }
  busy.value = true
  try {
    await patchLot(l.storage_lot_id, body)
    status.value = '저장 로트를 정정했습니다.'
    closePanel()
    await load()
  } catch (e) {
    failRow(e, '저장', ['lot_code', 'location'])
  } finally {
    busy.value = false
  }
}
async function confirmCancel() {
  const l = selected.value
  if (!l || busy.value) return
  banner.value = ''
  closedMonth.value = ''
  status.value = ''
  const r = validateReason(reason.value, '취소 사유')
  if (r) {
    reasonError.value = r
    return
  }
  busy.value = true
  try {
    await cancelLot(l.storage_lot_id, reason.value.trim())
    status.value = '저장 로트를 취소했습니다.'
    closePanel(true)
    await load()
  } catch (e) {
    failRow(e, '취소', [])
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  window.addEventListener('online', setOnline)
  window.addEventListener('offline', setOffline)
  try {
    cycles.value = access.activeFarmId ? await listCycles(access.activeFarmId) : []
  } catch {
    banner.value = '작형 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 열어 주세요.'
  }
  if (cycle.value && !cycles.value.some((c) => c.crop_cycle_id === cycle.value)) cycle.value = ''
  if (cycle.value) await pickCycle()
})
onBeforeUnmount(() => {
  window.removeEventListener('online', setOnline)
  window.removeEventListener('offline', setOffline)
})
const qty = (n: number | null | undefined) => (n == null ? '-' : `${formatQty(n)}kg`)
const describedBy = (k: string, id: string) => (shown.value[k] ? id : undefined)
</script>

<template>
  <div class="st-page">
    <h1>저장 관리</h1>
    <p class="st-lead">수확물을 저장 로트로 입고하고 로트별 잔량과 저장 손실을 확인합니다. 폐기는 승인 전에는 잔량에서 빠지지 않습니다.</p>
    <div class="st-actions">
      <RouterLink v-if="canApprove" class="btn btn--outline btn--neutral btn--md" to="/storage/disposals">폐기 승인</RouterLink>
      <RouterLink v-if="canWrite" class="btn btn--outline btn--neutral btn--md" to="/m/storage/disposal/new">폐기 등록(모바일 화면)</RouterLink>
    </div>
    <p v-if="status" class="st-status" role="status">{{ status }}</p>
    <ClosedAwareBanner v-if="banner" :text="banner" :month="closedMonth || undefined" :crop-cycle-id="closedMonth ? cycle : undefined">
      <BaseButton v-if="bannerRead" weight="outline" @click="load()">다시 조회</BaseButton>
      <BaseButton v-else-if="bannerNetwork" weight="outline" :disabled="saving || !online" @click="submit()">다시 시도</BaseButton>
    </ClosedAwareBanner>

    <form class="st-filter" aria-label="저장 로트 조회 조건" @submit.prevent="load()">
      <div class="form-field">
        <label class="form-label form-label--required" for="st-cycle">작형</label>
        <select id="st-cycle" v-model="cycle" class="form-control" @change="pickCycle()">
          <option value="">작형 선택</option>
          <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
      </div>
      <label class="st-check"><input v-model="onlyBalance" type="checkbox" />잔량 있는 로트만 보기</label>
      <div class="st-actions"><BaseButton type="submit" :disabled="!cycle || loading">조회</BaseButton></div>
    </form>

    <p v-if="!cycle" class="st-empty">작형을 선택하면 저장 로트를 볼 수 있습니다.</p>

    <section v-if="cycle && loaded" class="st-section" aria-label="저장 손실 현황">
      <h2>저장 손실 현황</h2>
      <template v-if="loss">
        <dl class="st-dl">
          <dt>손실수량(감모+승인 폐기)</dt>
          <dd>
            <strong>{{ qty(loss.storage_loss_qty) }}</strong>
            <span class="st-sub">감모 {{ qty(loss.loss_qty) }} · 승인 폐기 {{ qty(loss.disposal_qty) }}</span>
          </dd>
          <dt>승인 대기 폐기량(손실에 포함되지 않음)</dt>
          <dd>{{ qty(loss.pending_disposal_qty) }}</dd>
          <dt>판매가능 수확량</dt>
          <dd>{{ qty(loss.marketable_qty_total) }}</dd>
          <template v-if="showMoney">
            <dt>손실액</dt>
            <dd>{{ loss.storage_loss_amount == null ? '-' : `${formatMoney(loss.storage_loss_amount)}원` }}</dd>
            <dt>kg당 생산원가</dt>
            <dd>{{ loss.unit_cost_per_kg == null ? '-' : `${formatMoney(loss.unit_cost_per_kg)}원` }}</dd>
          </template>
        </dl>
        <p class="st-hint">손실 요인(참고)입니다. 순이익에서 다시 차감하지 않습니다. 승인 전 폐기는 손실에 넣지 않습니다.</p>
        <RouterLink v-if="showMoney" class="btn btn--outline btn--neutral btn--md" :to="{ path: '/profit', query: { crop_cycle_id: cycle } }">손익 화면에서 손실 요인 보기</RouterLink>
      </template>
      <p v-else class="st-hint">손실 현황을 불러오는 중이거나 불러오지 못했습니다. 위의 다시 조회를 눌러 주세요.</p>
    </section>

    <section v-if="cycle && loaded" class="st-section" aria-label="저장 로트">
      <h2>저장 로트</h2>
      <p v-if="shownLots.length === 0" class="st-empty">{{ lots.length === 0 ? '선택한 작형에 등록된 저장 로트가 없습니다.' : '잔량이 있는 로트가 없습니다.' }}</p>
      <div v-else class="st-scroll" tabindex="0" role="group" aria-label="저장 로트 표(가로 스크롤)">
        <table class="st-table">
          <thead>
            <tr>
              <th scope="col">로트코드</th>
              <th scope="col">위치</th>
              <th scope="col">입고일</th>
              <th scope="col" class="num">입고량(kg)</th>
              <th scope="col" class="num">잔량(kg)</th>
              <th scope="col" class="num">승인 대기 폐기량(kg)</th>
              <th scope="col">작업</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="l in shownLots" :key="l.storage_lot_id" :class="{ 'is-selected': l.storage_lot_id === selectedId }">
              <td>{{ l.lot_code }}</td>
              <td>{{ l.location ?? '-' }}</td>
              <td>{{ l.stored_at }}</td>
              <td class="num">{{ formatQty(l.initial_qty) }}</td>
              <td class="num">{{ formatQty(l.balance_qty) }}</td>
              <td class="num">{{ formatQty(l.pending_disposal_qty) }}</td>
              <td>
                <div class="st-rowactions">
                  <RouterLink class="btn btn--outline btn--neutral btn--sm" :to="{ path: `/storage/lots/${l.storage_lot_id}`, query: { cycle: l.crop_cycle_id } }">상세</RouterLink>
                  <template v-if="canWrite">
                    <BaseButton weight="outline" size="sm" :disabled="!!rowBlock(l)" :title="rowBlock(l) || undefined" @click="start(l, 'fix')">정정</BaseButton>
                    <BaseButton weight="outline" size="sm" :disabled="!!rowBlock(l)" :title="rowBlock(l) || undefined" @click="start(l, 'cancel')">저장 로트 취소</BaseButton>
                  </template>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <form v-if="selected && mode === 'fix'" class="st-form" aria-label="저장 로트 정정" novalidate @submit.prevent="saveFix">
        <p class="st-hint">정정은 로트코드와 위치만 할 수 있습니다. 수량은 정정할 수 없습니다. 잔량이 맞지 않으면 로트 상세의 조정 사건(상쇄 조정)으로 바로잡습니다. 정정 사유는 이력에 남습니다.</p>
        <div class="st-fields">
          <div class="form-field">
            <label class="form-label form-label--required" for="stf-code">로트코드</label>
            <input id="stf-code" v-model="fix.lot_code" class="form-control" type="text" maxlength="60" :aria-invalid="fixErrors.lot_code ? 'true' : undefined" :aria-describedby="fixErrors.lot_code ? 'stf-code-error' : undefined" />
            <p v-if="fixErrors.lot_code" id="stf-code-error" class="form-error-msg">{{ fixErrors.lot_code }}</p>
          </div>
          <div class="form-field">
            <label class="form-label" for="stf-loc">위치</label>
            <input id="stf-loc" v-model="fix.location" class="form-control" type="text" maxlength="200" :aria-invalid="fixErrors.location ? 'true' : undefined" :aria-describedby="fixErrors.location ? 'stf-loc-error' : undefined" />
            <p v-if="fixErrors.location" id="stf-loc-error" class="form-error-msg">{{ fixErrors.location }}</p>
          </div>
          <div class="form-field">
            <label class="form-label" for="stf-qty">입고량(정정 불가)</label>
            <input id="stf-qty" class="form-control" type="text" :value="formatQty(selected.initial_qty)" disabled />
          </div>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="stf-reason">정정 사유</label>
          <textarea id="stf-reason" v-model="reason" class="form-control" :class="{ 'is-error': !!reasonError }" rows="2" aria-required="true" :aria-invalid="reasonError ? 'true' : undefined" :aria-describedby="reasonError ? 'stf-reason-error' : undefined" @input="reasonError = ''" />
          <p v-if="reasonError" id="stf-reason-error" class="form-error-msg">{{ reasonError }}</p>
        </div>
        <div class="st-actions st-actions--end">
          <BaseButton weight="outline" @click="closePanel(true)">닫기</BaseButton>
          <BaseButton type="submit" :disabled="busy">정정 저장</BaseButton>
        </div>
      </form>

      <form v-if="selected && mode === 'cancel'" class="st-form" aria-label="저장 로트 취소" novalidate @submit.prevent="confirmCancel">
        <p class="st-hint">{{ selected.lot_code }} 로트를 취소합니다. 입고 외 재고 사건이나 판매 배분이 있으면 서버가 취소를 거절합니다. 취소한 로트는 목록과 입고 한도·손실 계산에서 빠집니다.</p>
        <div class="form-field">
          <label class="form-label form-label--required" for="stc-reason">취소 사유</label>
          <textarea id="stc-reason" v-model="reason" class="form-control" :class="{ 'is-error': !!reasonError }" rows="2" aria-required="true" :aria-invalid="reasonError ? 'true' : undefined" :aria-describedby="reasonError ? 'stc-reason-error' : undefined" @input="reasonError = ''" />
          <p v-if="reasonError" id="stc-reason-error" class="form-error-msg">{{ reasonError }}</p>
        </div>
        <div class="st-actions st-actions--end">
          <BaseButton weight="outline" @click="closePanel(true)">닫기</BaseButton>
          <BaseButton type="submit" :disabled="busy">취소 확정</BaseButton>
        </div>
      </form>
    </section>

    <form v-if="canWrite" class="st-form" aria-label="저장 로트 입고 등록" novalidate @submit.prevent="submit">
      <h2>입고 등록</h2>
      <p class="st-hint">입고 작형: {{ cycle || '선택 안 됨' }}</p>
      <p class="st-hint">입고 가능 수량(판매가능 수확량 − 판매분 − 기존 입고)을 넘으면 저장되지 않으며, 그때 남은 입고 가능 수량을 안내합니다.</p>
      <div class="st-fields">
        <div class="form-field">
          <label class="form-label" for="st-code">로트코드</label>
          <input id="st-code" v-model="form.lot_code" class="form-control" type="text" maxlength="60" autocomplete="off" :disabled="!cycle" :aria-invalid="shown.lot_code ? 'true' : undefined" :aria-describedby="shown.lot_code ? 'st-code-error' : 'st-code-hint'" @input="touch('lot_code')" />
          <p v-if="shown.lot_code" id="st-code-error" class="form-error-msg">{{ shown.lot_code }}</p>
          <p v-else id="st-code-hint" class="st-hint">비우면 서버가 로트 코드를 자동으로 부여합니다.</p>
        </div>
        <div class="form-field">
          <label class="form-label" for="st-loc">위치</label>
          <input id="st-loc" v-model="form.location" class="form-control" type="text" maxlength="200" autocomplete="off" :disabled="!cycle" :aria-invalid="shown.location ? 'true' : undefined" :aria-describedby="shown.location ? 'st-loc-error' : undefined" @input="touch('location')" />
          <p v-if="shown.location" id="st-loc-error" class="form-error-msg">{{ shown.location }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="st-qty">입고량(kg)</label>
          <input id="st-qty" v-model="form.initial_qty" class="form-control" :class="{ 'is-error': !!shown.initial_qty }" type="text" inputmode="decimal" autocomplete="off" :disabled="!cycle" aria-required="true" :aria-invalid="shown.initial_qty ? 'true' : undefined" :aria-describedby="describedBy('initial_qty', 'st-qty-error')" @blur="touch('initial_qty')" />
          <p v-if="shown.initial_qty" id="st-qty-error" class="form-error-msg">{{ shown.initial_qty }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="st-unit">단위</label>
          <select id="st-unit" v-model="form.unit" class="form-control" :disabled="!cycle" :aria-invalid="shown.unit ? 'true' : undefined">
            <option value="kg">kg</option>
          </select>
          <p v-if="shown.unit" class="form-error-msg">{{ shown.unit }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="st-date">입고일</label>
          <input id="st-date" v-model="form.stored_at" class="form-control" type="date" :max="today" :disabled="!cycle" aria-required="true" :aria-invalid="shown.stored_at ? 'true' : undefined" :aria-describedby="describedBy('stored_at', 'st-date-error')" @blur="touch('stored_at')" />
          <p v-if="shown.stored_at" id="st-date-error" class="form-error-msg">{{ shown.stored_at }}</p>
        </div>
      </div>
      <p v-if="formBlocked" id="st-lot-blocked" class="st-hint">{{ formBlocked }}</p>
      <p v-if="!online" id="st-lot-offline" class="st-hint" role="status">{{ offlineReason }}</p>
      <div class="st-actions st-actions--end">
        <BaseButton type="submit" :disabled="!cycle || saving || !online" :loading="saving" :aria-describedby="!online ? 'st-lot-offline' : formBlocked ? 'st-lot-blocked' : undefined">입고 등록</BaseButton>
      </div>
    </form>

    <div v-if="confirmOpen" class="st-overlay">
      <div class="st-dialog" role="dialog" aria-modal="true" aria-label="첫 로트 입고 확인" @keydown.esc="confirmOpen = false">
        <h2>첫 로트 입고</h2>
        <p>이후 이 작형의 판매는 로트 배분 방식으로 바뀝니다(ADR-0055).</p>
        <div class="st-actions st-actions--end">
          <BaseButton weight="outline" @click="confirmOpen = false">돌아가기</BaseButton>
          <button ref="confirmRef" type="button" class="btn btn--filled btn--neutral btn--md" @click="confirmFirst">확인하고 입고</button>
        </div>
      </div>
    </div>
  </div>
</template>
