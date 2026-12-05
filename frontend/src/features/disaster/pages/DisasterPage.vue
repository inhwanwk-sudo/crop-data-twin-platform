<script setup lang="ts">
// @trace FR-DISASTER-01 FR-DISASTER-02 FR-DISASTER-04 FR-DISASTER-05 FR-AUTH-04 FR-AUTH-25
// SCR-DISASTER-01 재해 현황·정정·손실 (PC, /disaster). Spec: screen design Extended v1.15 + API Extended v1.10 section 3. Filter (cycle, cause, period, in progress, loss not entered)
// + the loss total card of a chosen cycle (server total, 추정치 badge, 손실 요인(참고): never deducted from net profit again, ADR-0055) + list left / detail panel right.
// There is NO create button (spec: the input is the mobile screen SCR-DISASTER-M-01). Actions of the panel: 손실액 입력 (first estimate, no reason; FARM_OWNER / FARM_MANAGER),
// 정정 (reason), 재해 종료 (end date + reason, a separate action), 재해 기록 취소 (reason; never a delete), 사진 보기/추가 (modal, PC channel). FIELD_WORKER: no loss column, card,
// filter or button, none of it requested or sent; corrects only their own records. Online only (ADR-0065). A closed month answers 409 and the screen guides to the reopen request.
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'
import BaseButton from '@/components/BaseButton.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { useAccessStore } from '@/shell/access'
import { cancelLog, getLoss, listCycles, listLogs, loadCodes, patchLog } from '../api'
import EvidenceModal from '../components/EvidenceModal.vue'
import { describeError } from '../errors'
import { MAX_PC_PHOTOS, MAX_PHOTOS, fixFormFromLog, formatNumber, optionsOf, todayKst, toPatchBody, validateAmount, validateFix, type FixForm } from '../rules'
import type { CycleOption, DisasterLog, Loss } from '../types'
import '../disaster.css'

const access = useAccessStore()
const today = todayKst()

const showMoney = computed(() => access.activeRoles.some((r) => r === 'FARM_OWNER' || r === 'FARM_MANAGER'))
const canWrite = computed(() => access.can('DISASTER_CREATE'))
const meId = computed(() => access.me?.user.app_user_id ?? null)

const cycles = ref<CycleOption[]>([])
const codes = ref(optionsOf([]))
const filter = reactive({ cycle: '', cause: '', from: '', to: '', ongoing: false, lossMissing: false })
const appliedCycle = ref('')
const items = ref<DisasterLog[]>([])
const total = ref(0)
const loaded = ref(false)
const loading = ref(false)
const loss = ref<Loss | null>(null)
const lossBanner = ref('')
const status = ref('')
const banner = ref('')
const bannerNetworkRead = ref(false)
const closedMonth = ref('')
const selectedId = ref('')
const mode = ref<'none' | 'loss' | 'fix' | 'end' | 'cancel'>('none')
const busy = ref(false)
const photosOpen = ref(false)
const reason = ref('')
const reasonError = ref('')
const fix = reactive<FixForm>({ disaster_detail_id: '', symptom_detail_id: '', start_date: '', damaged_area_m2: '', estimated_loss_amount: '' })
const fixSubmitted = ref(false)
const serverErrors = ref<Record<string, string>>({})
const lossText = ref('')
const lossError = ref('')
const endDate = ref('')
const endError = ref('')
const openerRef = ref<HTMLElement | null>(null)

const selected = computed(() => items.value.find((r) => r.disaster_log_id === selectedId.value) ?? null)
const fixErrors = computed(() => {
  const out: Record<string, string> = {}
  if (fixSubmitted.value) Object.assign(out, validateFix(fix, today, showMoney.value))
  for (const [k, v] of Object.entries(serverErrors.value)) if (!out[k]) out[k] = v
  return out
})
const causeChoices = computed(() => {
  const list = [...codes.value.causes]
  const cur = selected.value
  if (cur && !list.some((c) => c.id === cur.disaster_detail_id)) list.push({ id: cur.disaster_detail_id, code: '', name: cur.disaster_detail_name, group_code: '' })
  return list
})

/** Why an action of the panel is unavailable (shown as the title of the disabled button); '' = available. */
function blocked(r: DisasterLog, kind: 'edit' | 'end' | 'loss'): string {
  if (r.cancelled) return '취소된 기록은 처리할 수 없습니다.'
  if (!showMoney.value && r.created_by !== meId.value) return '본인이 작성한 기록만 처리할 수 있습니다.'
  if (kind === 'end' && !r.is_ongoing) return '이미 종료된 재해입니다.'
  if (kind === 'loss' && r.estimated_loss_amount != null) return '이미 입력된 손실액입니다. 변경은 정정으로 처리하세요.'
  return ''
}
const photoBlockedReason = (r: DisasterLog): string => (r.cancelled ? '취소된 기록에는 사진을 추가할 수 없습니다.' : !showMoney.value && r.created_by !== meId.value ? '본인이 작성한 기록만 사진을 추가할 수 있습니다.' : '')

const authorOf = (r: DisasterLog) => (r.created_by !== null && r.created_by === meId.value ? '본인' : '다른 사용자')
const statusOf = (r: DisasterLog) => (r.cancelled ? '취소됨' : r.is_ongoing ? '진행 중' : '종료')
const period = (r: DisasterLog) => `${r.start_date} ~ ${r.end_date ?? '진행 중'}`
const money = (n: number | null | undefined) => (n == null ? '미입력' : `${formatNumber(n)}원`)

async function loadLossCard() {
  lossBanner.value = ''
  loss.value = null
  if (!showMoney.value || !appliedCycle.value) return
  try {
    loss.value = await getLoss(appliedCycle.value)
  } catch (e) {
    lossBanner.value = describeError(e, [], '조회').banner
  }
}

async function load(keepCancelled = true) {
  if (!access.activeFarmId) return
  loading.value = true
  banner.value = ''
  closedMonth.value = ''
  bannerNetworkRead.value = false
  try {
    const fresh = await listLogs(
      access.activeFarmId,
      { cropCycleId: filter.cycle, ongoing: filter.ongoing, lossMissing: filter.lossMissing, disasterDetailId: filter.cause, dateFrom: filter.from, dateTo: filter.to },
      showMoney.value,
    )
    const kept = keepCancelled && appliedCycle.value === filter.cycle ? items.value.filter((r) => r.cancelled && !fresh.items.some((x) => x.disaster_log_id === r.disaster_log_id)) : []
    items.value = [...fresh.items, ...kept]
    total.value = fresh.total
    appliedCycle.value = filter.cycle
    loaded.value = true
    if (!items.value.some((r) => r.disaster_log_id === selectedId.value)) closePanel(true)
  } catch (e) {
    const v = describeError(e, [], '조회')
    banner.value = v.banner
    bannerNetworkRead.value = v.network
  } finally {
    loading.value = false
  }
}
async function query() {
  status.value = ''
  closePanel(true)
  await load(false)
  await loadLossCard()
}

function closePanel(clearSelection = false) {
  mode.value = 'none'
  reason.value = ''
  reasonError.value = ''
  fixSubmitted.value = false
  serverErrors.value = {}
  lossText.value = ''
  lossError.value = ''
  endError.value = ''
  if (clearSelection) selectedId.value = ''
}
function open(r: DisasterLog) {
  closePanel()
  selectedId.value = r.disaster_log_id
  banner.value = ''
  closedMonth.value = ''
}
function start(m: 'loss' | 'fix' | 'end' | 'cancel') {
  const r = selected.value
  if (!r) return
  closePanel()
  if (m === 'fix') Object.assign(fix, fixFormFromLog(r, showMoney.value))
  if (m === 'end') endDate.value = today < r.start_date ? r.start_date : today
  mode.value = m
}
function replace(next: DisasterLog) {
  const i = items.value.findIndex((r) => r.disaster_log_id === next.disaster_log_id)
  if (i >= 0) items.value[i] = next
}
function fail(e: unknown, verb: string, known: string[]) {
  const v = describeError(e, [...known, 'reason'], verb)
  const { reason: r, ...rest } = v.fields
  serverErrors.value = rest
  if (r) reasonError.value = r
  banner.value = v.banner
  bannerNetworkRead.value = false
  closedMonth.value = v.closed && selected.value ? selected.value.start_date.slice(0, 7) : ''
}
function begin() {
  status.value = ''
  banner.value = ''
  closedMonth.value = ''
  reasonError.value = ''
}

async function saveLoss() {
  const r = selected.value
  if (!r || busy.value) return
  begin()
  lossError.value = validateAmount(lossText.value)
  if (lossError.value) return
  const body = toPatchBody(r, { ...fixFormFromLog(r, true), estimated_loss_amount: lossText.value }, '', true)
  if (!body) {
    lossError.value = '입력한 값이 현재 값과 같습니다.'
    return
  }
  busy.value = true
  try {
    replace(await patchLog(r.disaster_log_id, { estimated_loss_amount: body.estimated_loss_amount }, showMoney.value))
    status.value = '손실액을 입력했습니다.'
    closePanel()
    await loadLossCard()
  } catch (e) {
    fail(e, '저장', ['estimated_loss_amount'])
    if (serverErrors.value.estimated_loss_amount) lossError.value = serverErrors.value.estimated_loss_amount
  } finally {
    busy.value = false
  }
}

async function saveFix() {
  const r = selected.value
  if (!r || busy.value) return
  begin()
  fixSubmitted.value = true
  if (Object.keys(validateFix(fix, today, showMoney.value)).length > 0) return
  const body = toPatchBody(r, fix, reason.value, showMoney.value)
  if (!body) {
    banner.value = '바뀐 내용이 없습니다. 수정한 뒤 저장해 주세요.'
    return
  }
  const firstEstimateOnly = Object.keys(body).filter((k) => k !== 'reason').join() === 'estimated_loss_amount' && r.estimated_loss_amount == null
  if (!reason.value.trim() && !firstEstimateOnly) {
    reasonError.value = '정정 사유를 입력해 주세요.'
    return
  }
  busy.value = true
  try {
    replace(await patchLog(r.disaster_log_id, body, showMoney.value))
    status.value = '재해 기록을 정정했습니다.'
    closePanel()
    await loadLossCard()
  } catch (e) {
    fail(e, '저장', ['disaster_detail_id', 'symptom_detail_id', 'start_date', 'damaged_area_m2', 'estimated_loss_amount'])
  } finally {
    busy.value = false
  }
}

async function confirmEnd() {
  const r = selected.value
  if (!r || busy.value) return
  begin()
  endError.value = ''
  if (!endDate.value) endError.value = '종료일을 입력해 주세요.'
  else if (endDate.value < r.start_date) endError.value = '종료일은 시작일 이후여야 합니다.'
  if (!reason.value.trim()) reasonError.value = '종료 사유를 입력해 주세요.'
  if (endError.value || reasonError.value) return
  busy.value = true
  try {
    replace(await patchLog(r.disaster_log_id, { end_date: endDate.value, reason: reason.value.trim() }, showMoney.value))
    status.value = '재해를 종료했습니다.'
    closePanel()
  } catch (e) {
    fail(e, '저장', ['end_date'])
    if (serverErrors.value.end_date) endError.value = serverErrors.value.end_date
  } finally {
    busy.value = false
  }
}

async function confirmCancel() {
  const r = selected.value
  if (!r || busy.value) return
  begin()
  if (!reason.value.trim()) {
    reasonError.value = '취소 사유를 입력해 주세요.'
    return
  }
  busy.value = true
  try {
    replace(await cancelLog(r.disaster_log_id, reason.value.trim(), showMoney.value))
    status.value = '재해 기록을 취소했습니다.'
    closePanel()
    await loadLossCard()
  } catch (e) {
    fail(e, '취소', [])
  } finally {
    busy.value = false
  }
}

function onPhotosChanged(count: number) {
  const r = selected.value
  if (r) r.evidence_photo_count = count
}
function openPhotos(ev: Event) {
  openerRef.value = ev.currentTarget as HTMLElement
  photosOpen.value = true
}
function closePhotos() {
  photosOpen.value = false
  openerRef.value?.focus()
}

onMounted(async () => {
  try {
    const [c, d] = await Promise.all([access.activeFarmId ? listCycles(access.activeFarmId) : Promise.resolve([]), loadCodes()])
    cycles.value = c
    codes.value = optionsOf(d)
  } catch {
    banner.value = '작형·재해 유형 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 열어 주세요.'
  }
  await load(false)
})
</script>

<template>
  <div class="dz-page">
    <h1>재해 관리</h1>
    <p class="dz-lead">재해 기록을 조회하고 정정하며 종료·취소합니다. 재해 기록 입력은 모바일 화면에서 합니다.</p>
    <RouterLink v-if="canWrite" class="btn btn--outline btn--neutral btn--md" to="/m/disaster/new">모바일 입력 화면 열기</RouterLink>
    <p v-if="status" class="dz-status" role="status">{{ status }}</p>
    <ClosedAwareBanner v-if="banner" :text="banner" :month="closedMonth || undefined" :crop-cycle-id="closedMonth && selected ? selected.crop_cycle_id : undefined">
      <BaseButton v-if="bannerNetworkRead" weight="outline" @click="load()">다시 조회</BaseButton>
    </ClosedAwareBanner>

    <form class="dz-filter" aria-label="재해 조회 조건" @submit.prevent="query">
      <div class="form-field">
        <label class="form-label" for="dz-f-cycle">작형</label>
        <select id="dz-f-cycle" v-model="filter.cycle" class="form-control">
          <option value="">전체 작형</option>
          <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="dz-f-cause">재해유형</label>
        <select id="dz-f-cause" v-model="filter.cause" class="form-control">
          <option value="">전체</option>
          <option v-for="c in codes.causes" :key="c.id" :value="c.id">{{ c.name }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="dz-f-from">기간 시작</label>
        <input id="dz-f-from" v-model="filter.from" type="date" class="form-control" />
      </div>
      <div class="form-field">
        <label class="form-label" for="dz-f-to">기간 끝</label>
        <input id="dz-f-to" v-model="filter.to" type="date" class="form-control" />
      </div>
      <label class="dz-check"><input v-model="filter.ongoing" type="checkbox" />진행 중만 보기</label>
      <label v-if="showMoney" class="dz-check"><input v-model="filter.lossMissing" type="checkbox" />손실액 미입력만 보기</label>
      <div class="dz-actions"><BaseButton type="submit">조회</BaseButton></div>
    </form>

    <section v-if="showMoney" class="dz-section" aria-label="재해 손실 요약">
      <h2>재해 손실 합계</h2>
      <p v-if="!appliedCycle" class="dz-hint">작형을 선택하면 재해 손실 합계를 볼 수 있습니다.</p>
      <p v-else-if="lossBanner" class="dz-hint" role="alert">{{ lossBanner }}</p>
      <template v-else-if="loss">
        <p class="dz-hint">작형: {{ appliedCycle }}</p>
        <p class="dz-total">{{ formatNumber(loss.total) }}원 <span v-if="loss.is_estimate" class="dz-badge">추정치</span></p>
        <p class="dz-hint">손실 요인(참고)입니다. 순이익에서 다시 차감하지 않습니다.</p>
        <p v-if="loss.unestimated_count > 0" class="dz-hint">손실액 미입력 {{ loss.unestimated_count }}건 (합계에 포함되지 않습니다)</p>
        <div class="dz-scroll" tabindex="0" role="group" aria-label="재해유형별 손실 합계 표(가로 스크롤)">
          <table class="dz-table">
            <thead>
              <tr>
                <th scope="col">재해유형</th>
                <th scope="col" class="num">기록</th>
                <th scope="col" class="num">손실추정액 합계</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="t in loss.by_type" :key="t.disaster_detail_id">
                <th scope="row">{{ t.name }}</th>
                <td class="num">{{ t.record_count }}건</td>
                <td class="num">{{ formatNumber(t.amount) }}원</td>
              </tr>
            </tbody>
          </table>
        </div>
        <RouterLink class="btn btn--outline btn--neutral btn--md" :to="{ path: '/profit', query: { crop_cycle_id: appliedCycle } }">손익 화면에서 손실 요인 보기</RouterLink>
      </template>
    </section>

    <p v-if="loading && !loaded" class="dz-empty" aria-busy="true">불러오는 중입니다.</p>
    <div v-if="loaded" class="dz-split">
      <section class="dz-section" aria-label="재해 기록">
        <h2>재해 기록</h2>
        <p v-if="items.length === 0" class="dz-empty">조건에 맞는 재해 기록이 없습니다.</p>
        <div v-else class="dz-scroll" tabindex="0" role="group" aria-label="재해 기록 표(가로 스크롤)">
          <table class="dz-table">
            <thead>
              <tr>
                <th scope="col">시작일</th>
                <th scope="col">재해유형</th>
                <th scope="col">피해증상</th>
                <th scope="col">기간</th>
                <th scope="col" class="num">피해면적(㎡)</th>
                <th v-if="showMoney" scope="col" class="num">손실추정액</th>
                <th scope="col" class="num">사진</th>
                <th scope="col">작성자</th>
                <th scope="col">상태</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in items" :key="r.disaster_log_id" :class="{ 'is-cancelled': r.cancelled, 'is-selected': r.disaster_log_id === selectedId }">
                <td><button type="button" class="dz-rowbtn" :aria-pressed="r.disaster_log_id === selectedId ? 'true' : 'false'" @click="open(r)">{{ r.start_date }}</button></td>
                <td>{{ r.disaster_detail_name }}</td>
                <td>{{ r.symptom_detail_name ?? '-' }}</td>
                <td>{{ period(r) }}</td>
                <td class="num">{{ formatNumber(r.damaged_area_m2) }}</td>
                <td v-if="showMoney" class="num">{{ money(r.estimated_loss_amount) }}</td>
                <td class="num">{{ r.evidence_photo_count }}장</td>
                <td>{{ authorOf(r) }}</td>
                <td><span class="dz-badge">{{ statusOf(r) }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section v-if="selected" class="dz-section" aria-label="재해 기록 상세">
        <h2>{{ selected.disaster_detail_name }} · {{ selected.start_date }}</h2>
        <dl class="dz-dl">
          <dt>재해유형</dt>
          <dd>{{ selected.disaster_detail_name }}</dd>
          <dt>피해증상</dt>
          <dd>{{ selected.symptom_detail_name ?? '선택 안 함' }}</dd>
          <dt>기간</dt>
          <dd>{{ period(selected) }}</dd>
          <dt>피해면적</dt>
          <dd>{{ formatNumber(selected.damaged_area_m2) }}㎡</dd>
          <template v-if="showMoney">
            <dt>손실추정액</dt>
            <dd>{{ money(selected.estimated_loss_amount) }} <span class="dz-badge">추정치</span></dd>
          </template>
          <dt>증빙사진</dt>
          <dd>증빙사진 {{ selected.evidence_photo_count }}/{{ MAX_PHOTOS }}장</dd>
          <dt>상태</dt>
          <dd>{{ statusOf(selected) }}<template v-if="selected.cancelled && selected.cancel_reason"> ({{ selected.cancel_reason }})</template></dd>
          <dt>작성자</dt>
          <dd>{{ authorOf(selected) }}</dd>
        </dl>
        <p class="dz-hint">증빙사진은 전체 {{ MAX_PHOTOS }}장, PC에서는 {{ MAX_PC_PHOTOS }}장까지 추가할 수 있습니다.</p>

        <div class="dz-actions">
          <BaseButton v-if="canWrite && showMoney" :disabled="!!blocked(selected, 'loss') || mode === 'loss'" :title="blocked(selected, 'loss') || undefined" @click="start('loss')">손실액 입력</BaseButton>
          <BaseButton v-if="canWrite" weight="outline" :disabled="!!blocked(selected, 'edit') || mode === 'fix'" :title="blocked(selected, 'edit') || undefined" @click="start('fix')">정정</BaseButton>
          <BaseButton v-if="canWrite" weight="outline" :disabled="!!blocked(selected, 'end') || mode === 'end'" :title="blocked(selected, 'end') || undefined" @click="start('end')">재해 종료</BaseButton>
          <BaseButton v-if="canWrite" weight="outline" :disabled="!!blocked(selected, 'edit') || mode === 'cancel'" :title="blocked(selected, 'edit') || undefined" @click="start('cancel')">재해 기록 취소</BaseButton>
          <BaseButton weight="outline" @click="openPhotos">사진 보기</BaseButton>
        </div>

        <form v-if="mode === 'loss'" class="dz-form" aria-label="손실액 입력" novalidate @submit.prevent="saveLoss">
          <p class="dz-hint">처음 입력하는 손실추정액은 사유 없이 저장됩니다. 이미 입력된 값을 바꿀 때는 정정을 사용합니다. 합계는 추정치입니다.</p>
          <div class="form-field">
            <label class="form-label form-label--required" for="dz-loss">손실추정액(원)</label>
            <input id="dz-loss" v-model="lossText" type="text" inputmode="numeric" autocomplete="off" class="form-control" :class="{ 'is-error': !!lossError }" aria-required="true" :aria-invalid="lossError ? 'true' : undefined" :aria-describedby="lossError ? 'dz-loss-error' : undefined" @input="lossError = ''" />
            <p v-if="lossError" id="dz-loss-error" class="form-error-msg">{{ lossError }}</p>
          </div>
          <div class="dz-actions dz-actions--end">
            <BaseButton weight="outline" @click="closePanel()">닫기</BaseButton>
            <BaseButton type="submit" :disabled="busy">손실액 저장</BaseButton>
          </div>
        </form>

        <form v-if="mode === 'fix'" class="dz-form" aria-label="재해 정정" novalidate @submit.prevent="saveFix">
          <p class="dz-hint">마감 전 기록만 정정할 수 있습니다. 정정 사유는 이력에 남습니다. 재해 종료는 별도 동작입니다.</p>
          <div class="dz-fields">
            <div class="form-field">
              <label class="form-label form-label--required" for="dzf-cause">재해유형</label>
              <select id="dzf-cause" v-model="fix.disaster_detail_id" class="form-control" :aria-invalid="fixErrors.disaster_detail_id ? 'true' : undefined" :aria-describedby="fixErrors.disaster_detail_id ? 'dzf-cause-error' : undefined">
                <option v-for="c in causeChoices" :key="c.id" :value="c.id">{{ c.name }}</option>
              </select>
              <p v-if="fixErrors.disaster_detail_id" id="dzf-cause-error" class="form-error-msg">{{ fixErrors.disaster_detail_id }}</p>
            </div>
            <div class="form-field">
              <label class="form-label" for="dzf-symptom">피해증상</label>
              <select id="dzf-symptom" v-model="fix.symptom_detail_id" class="form-control" :aria-invalid="fixErrors.symptom_detail_id ? 'true' : undefined" :aria-describedby="fixErrors.symptom_detail_id ? 'dzf-symptom-error' : undefined">
                <option value="">선택 안 함</option>
                <option v-for="s in codes.symptoms" :key="s.id" :value="s.id">{{ s.name }}</option>
              </select>
              <p v-if="fixErrors.symptom_detail_id" id="dzf-symptom-error" class="form-error-msg">{{ fixErrors.symptom_detail_id }}</p>
            </div>
            <div class="form-field">
              <label class="form-label form-label--required" for="dzf-start">시작일</label>
              <input id="dzf-start" v-model="fix.start_date" type="date" :max="today" class="form-control" :aria-invalid="fixErrors.start_date ? 'true' : undefined" :aria-describedby="fixErrors.start_date ? 'dzf-start-error' : undefined" />
              <p v-if="fixErrors.start_date" id="dzf-start-error" class="form-error-msg">{{ fixErrors.start_date }}</p>
            </div>
            <div class="form-field">
              <label class="form-label form-label--required" for="dzf-area">피해면적(㎡)</label>
              <input id="dzf-area" v-model="fix.damaged_area_m2" type="text" inputmode="decimal" autocomplete="off" class="form-control" :aria-invalid="fixErrors.damaged_area_m2 ? 'true' : undefined" :aria-describedby="fixErrors.damaged_area_m2 ? 'dzf-area-error' : undefined" />
              <p v-if="fixErrors.damaged_area_m2" id="dzf-area-error" class="form-error-msg">{{ fixErrors.damaged_area_m2 }}</p>
            </div>
            <div v-if="showMoney" class="form-field">
              <label class="form-label" for="dzf-loss">손실추정액(원)</label>
              <input id="dzf-loss" v-model="fix.estimated_loss_amount" type="text" inputmode="numeric" autocomplete="off" class="form-control" :aria-invalid="fixErrors.estimated_loss_amount ? 'true' : undefined" :aria-describedby="fixErrors.estimated_loss_amount ? 'dzf-loss-error' : undefined" />
              <p v-if="fixErrors.estimated_loss_amount" id="dzf-loss-error" class="form-error-msg">{{ fixErrors.estimated_loss_amount }}</p>
            </div>
          </div>
          <div class="form-field">
            <label class="form-label form-label--required" for="dzf-reason">정정 사유</label>
            <textarea id="dzf-reason" v-model="reason" class="form-control" :class="{ 'is-error': !!reasonError }" rows="2" aria-required="true" :aria-invalid="reasonError ? 'true' : undefined" :aria-describedby="reasonError ? 'dzf-reason-error' : undefined" @input="reasonError = ''" />
            <p v-if="reasonError" id="dzf-reason-error" class="form-error-msg">{{ reasonError }}</p>
          </div>
          <div class="dz-actions dz-actions--end">
            <BaseButton weight="outline" @click="closePanel()">닫기</BaseButton>
            <BaseButton type="submit" :disabled="busy">정정 저장</BaseButton>
          </div>
        </form>

        <form v-if="mode === 'end'" class="dz-form" aria-label="재해 종료" novalidate @submit.prevent="confirmEnd">
          <p class="dz-hint">진행 중인 재해에 종료일을 입력합니다. 종료 사유는 이력에 남습니다.</p>
          <div class="form-field">
            <label class="form-label form-label--required" for="dze-end">종료일</label>
            <input id="dze-end" v-model="endDate" type="date" :min="selected.start_date" class="form-control" aria-required="true" :aria-invalid="endError ? 'true' : undefined" :aria-describedby="endError ? 'dze-end-error' : undefined" @input="endError = ''" />
            <p v-if="endError" id="dze-end-error" class="form-error-msg">{{ endError }}</p>
          </div>
          <div class="form-field">
            <label class="form-label form-label--required" for="dze-reason">종료 사유</label>
            <textarea id="dze-reason" v-model="reason" class="form-control" :class="{ 'is-error': !!reasonError }" rows="2" aria-required="true" :aria-invalid="reasonError ? 'true' : undefined" :aria-describedby="reasonError ? 'dze-reason-error' : undefined" @input="reasonError = ''" />
            <p v-if="reasonError" id="dze-reason-error" class="form-error-msg">{{ reasonError }}</p>
          </div>
          <div class="dz-actions dz-actions--end">
            <BaseButton weight="outline" @click="closePanel()">닫기</BaseButton>
            <BaseButton type="submit" :disabled="busy">종료 확정</BaseButton>
          </div>
        </form>

        <form v-if="mode === 'cancel'" class="dz-form" aria-label="재해 기록 취소" novalidate @submit.prevent="confirmCancel">
          <p class="dz-hint">취소한 기록은 목록에 취소됨으로 남고 모든 손실 합계에서 빠집니다. 취소는 되돌릴 수 없습니다.</p>
          <div class="form-field">
            <label class="form-label form-label--required" for="dzc-reason">취소 사유</label>
            <textarea id="dzc-reason" v-model="reason" class="form-control" :class="{ 'is-error': !!reasonError }" rows="2" aria-required="true" :aria-invalid="reasonError ? 'true' : undefined" :aria-describedby="reasonError ? 'dzc-reason-error' : undefined" @input="reasonError = ''" />
            <p v-if="reasonError" id="dzc-reason-error" class="form-error-msg">{{ reasonError }}</p>
          </div>
          <div class="dz-actions dz-actions--end">
            <BaseButton weight="outline" @click="closePanel()">닫기</BaseButton>
            <BaseButton type="submit" :disabled="busy">취소 확정</BaseButton>
          </div>
        </form>
      </section>
    </div>

    <EvidenceModal
      v-if="photosOpen && selected"
      :log-id="selected.disaster_log_id"
      :can-edit="canWrite"
      :blocked-reason="photoBlockedReason(selected)"
      :start-month="selected.start_date.slice(0, 7)"
      @close="closePhotos"
      @changed="onPhotosChanged"
    />
  </div>
</template>
