<script setup lang="ts">
// @trace FR-QUAL-04 FR-QUAL-05 FR-QUAL-06 FR-AUTH-06
// SCR-QUAL-02 품질등급 변경 요청·승인 (PC, /quality/grade-changes). Spec: screen design Extended v1.15 + API Extended v1.10 section 4. Left: 승인 대기 목록 (GET /quality-grade-changes?status=PENDING),
// right: detail panel with 승인 (Primary) / 반려 (reason) and the change history of the test. 승인·반려 are approval endpoints (API 0.5.3): ONE Idempotency-Key per user intent (intent.ts: a retry
// after a lost answer reuses it, a new press after a clear answer gets a new one), the button is disabled while a request is in flight (a double click sends one request), the requester cannot
// decide his own request (disabled with the reason, the server's 403 stays the judge), a preparation account is disabled up front. An approval never changes the price of a sale that is already
// registered (ADR-0105, affects_existing_sales:false): said on the screen, always. The change request form opens with ?test=<quality_test_id> (from SCR-QUAL-01 '등급 변경 요청').
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import BaseButton from '@/components/BaseButton.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { useAccessStore } from '@/shell/access'
import { approveChange, getTest, historyOf, listPending, loadGradeCodes, rejectChange, requestChange } from '../api'
import { describeError } from '../errors'
import { createIntent } from '../intent'
import { GRADE_TYPE_LABEL, STATUS_LABEL, UNCONFIRMED, approveState, formatDateTime, gradeOptions, monthOf, rejectState, requestState, type CodeLike } from '../rules'
import type { GradeChange, GradeType, QualityTest } from '../types'
import '../quality.css'

const access = useAccessStore()
const route = useRoute()
const farm = computed(() => access.activeFarmId ?? '')
const me = computed(() => access.me?.user.app_user_id ?? null)
const perms = computed(() => ({ approve: access.can('QUALITY_APPROVE') }))
const canCreate = computed(() => access.can('QUALITY_CREATE'))
const prep = computed(() => access.isPrepAccount)
const testId = typeof route.query.test === 'string' ? route.query.test : ''

const items = ref<GradeChange[]>([])
const loaded = ref(false)
const codes = ref<CodeLike[]>([])
const banner = ref('')
const bannerNetworkRead = ref(false)
const closedMonth = ref('')
const status = ref('')
const decidedCycle = ref('')
const selectedId = ref('')
const detailHistory = ref<GradeChange[]>([])
const mode = ref<'none' | 'reject'>('none')
const busy = ref(false)
const reason = ref('')
const reasonError = ref('')
const intent = createIntent()

const target = ref<QualityTest | null>(null)
const targetHistory = ref<GradeChange[]>([])
const targetMissing = ref(false)
const reqType = ref<GradeType>('OFFICIAL')
const reqGrade = ref('')
const reqReason = ref('')
const reqSubmitted = ref(false)
const reqServer = ref<Record<string, string>>({})
const reqBusy = ref(false)

const selected = computed(() => items.value.find((c) => c.history_id === selectedId.value) ?? null)
const approve = computed(() => (selected.value ? approveState(selected.value, perms.value, { me: me.value, prep: prep.value }) : null))
const reject = computed(() => (selected.value ? rejectState(selected.value, perms.value, { me: me.value, prep: prep.value }) : null))
const reasonLines = computed(() => {
  const a = approve.value
  const r = reject.value
  if (!a || !r) return []
  if (a.reason && a.reason === r.reason) return [`승인·반려: ${a.reason}`]
  return [a.reason && `승인: ${a.reason}`, r.reason && `반려: ${r.reason}`].filter(Boolean) as string[]
})
const reqOptions = computed(() => gradeOptions(codes.value, reqType.value))
const reqState = computed(() => (target.value ? requestState(targetHistory.value, reqType.value, target.value) : null))
const currentOf = (t: QualityTest, type: GradeType) => (type === 'OFFICIAL' ? t.official_grade : t.buyer_grade)
const reqErrors = computed(() => {
  const out: Record<string, string> = {}
  if (reqSubmitted.value) {
    if (!reqGrade.value) out.new_grade_detail_id = '새 등급을 선택해 주세요.'
    else if (target.value && currentOf(target.value, reqType.value)?.detail_id === reqGrade.value) out.new_grade_detail_id = '현재 등급과 같은 등급으로는 요청할 수 없습니다.'
    if (!reqReason.value.trim()) out.reason = '사유를 입력해 주세요.'
  }
  for (const [k, v] of Object.entries(reqServer.value)) if (!out[k]) out[k] = v
  return out
})

const who = (id: string | null) => (id === null ? '-' : id === me.value ? '본인' : '다른 사용자')
const codeById = (id: string | null) => (id ? codes.value.find((c) => c.detail_id === id) : undefined)
const nameOf = (id: string | null, code: string | null) => codeById(id)?.detail_name ?? code ?? '-'
const unconfirmed = (id: string | null) => {
  const c = codeById(id)
  return !!c && c.review_status !== 'APPROVED'
}
const step = (c: GradeChange) => `${nameOf(c.previous_grade_detail_id, c.previous_grade_code)} → ${nameOf(c.new_grade_detail_id, c.new_grade_code)}`

function resetMessages() {
  status.value = ''
  decidedCycle.value = ''
  banner.value = ''
  closedMonth.value = ''
  bannerNetworkRead.value = false
}
function closePanel(clearSelection = false) {
  mode.value = 'none'
  reason.value = ''
  reasonError.value = ''
  if (clearSelection) {
    selectedId.value = ''
    detailHistory.value = []
  }
}
async function loadList() {
  try {
    items.value = (await listPending(farm.value)).items
    loaded.value = true
    if (selectedId.value && !items.value.some((c) => c.history_id === selectedId.value)) closePanel(true)
  } catch (e) {
    const v = describeError(e, [], '조회')
    banner.value = v.banner
    bannerNetworkRead.value = v.network
  }
}
async function loadTarget() {
  if (!testId) return
  try {
    const [t, h] = await Promise.all([getTest(testId, farm.value), historyOf(testId, farm.value)])
    target.value = t
    targetHistory.value = h.items
    targetMissing.value = false
  } catch {
    target.value = null
    targetHistory.value = []
    targetMissing.value = true
  }
}
async function open(c: GradeChange) {
  closePanel()
  resetMessages()
  selectedId.value = c.history_id
  try {
    detailHistory.value = (await historyOf(c.quality_test_id, farm.value)).items
  } catch {
    detailHistory.value = []
  }
}

function failDecide(e: unknown, verb: string) {
  intent.settle(intent.outcomeOf(e as { status?: number }))
  const v = describeError(e, ['reason'], verb)
  banner.value = v.banner
  bannerNetworkRead.value = false
  if (v.fields.reason) reasonError.value = v.fields.reason
  closedMonth.value = v.closed && selected.value ? monthOf(selected.value.test_date) : ''
  if (v.refresh) void loadList()
}
async function doApprove() {
  const c = selected.value
  if (!c || busy.value || !approve.value?.enabled) return
  resetMessages()
  busy.value = true
  try {
    const out = await approveChange(c.history_id, intent.keyFor(`${c.history_id}|approve`), farm.value)
    intent.settle('ok')
    status.value = out.affects_existing_sales ? '승인했습니다. 등급이 바뀌었습니다.' : '승인했습니다. 등급이 바뀌었고 기존 판매 단가는 바뀌지 않습니다(신규 판매부터 적용).'
    decidedCycle.value = c.crop_cycle_id ?? ''
    closePanel(true)
    await loadList()
    await loadTarget()
  } catch (e) {
    failDecide(e, '승인')
  } finally {
    busy.value = false
  }
}
function startReject() {
  closePanel()
  mode.value = 'reject'
}
async function doReject() {
  const c = selected.value
  if (!c || busy.value || !reject.value?.enabled) return
  resetMessages()
  reasonError.value = ''
  if (!reason.value.trim()) {
    reasonError.value = '반려 사유를 입력해 주세요.'
    return
  }
  busy.value = true
  const text = reason.value.trim()
  try {
    await rejectChange(c.history_id, text, intent.keyFor(`${c.history_id}|reject:${text}`), farm.value)
    intent.settle('ok')
    status.value = '반려했습니다. 등급은 그대로입니다.'
    closePanel(true)
    await loadList()
    await loadTarget()
  } catch (e) {
    failDecide(e, '반려')
  } finally {
    busy.value = false
  }
}

function pickType(t: GradeType) {
  reqType.value = t
  reqGrade.value = ''
  reqServer.value = {}
}
async function submitRequest() {
  const t = target.value
  if (!t || reqBusy.value || !reqState.value?.enabled) return
  resetMessages()
  reqSubmitted.value = true
  reqServer.value = {}
  if (Object.keys(reqErrors.value).length > 0) return
  reqBusy.value = true
  try {
    await requestChange(t.quality_test_id, { grade_type: reqType.value, new_grade_detail_id: reqGrade.value, reason: reqReason.value.trim() }, farm.value)
    status.value = '등급 변경을 요청했습니다. 승인권자가 승인하면 등급이 바뀝니다.'
    reqGrade.value = ''
    reqReason.value = ''
    reqSubmitted.value = false
    await Promise.all([loadList(), loadTarget()])
  } catch (e) {
    const v = describeError(e, ['new_grade_detail_id', 'reason', 'grade_type'], '요청')
    reqServer.value = v.fields
    banner.value = v.banner
    closedMonth.value = v.closed ? monthOf(t.test_date) : ''
  } finally {
    reqBusy.value = false
  }
}

onMounted(async () => {
  try {
    codes.value = await loadGradeCodes()
  } catch {
    codes.value = [] // names fall back to the codes of the history rows
  }
  await Promise.all([loadList(), loadTarget()])
})
</script>

<template>
  <div class="q-page">
    <h1>품질등급 변경 승인</h1>
    <p class="q-lead">품질등급 변경을 요청하고, 승인권자가 승인·반려합니다. 승인되어야 검사의 등급이 바뀝니다. 요청은 품질 관리 화면의 '등급 변경 요청'에서 시작합니다. 등급 체계(대분류·상세코드)는 기준정보 코드 관리에서 시스템관리자가 관리합니다.</p>
    <p class="q-notice" role="note">등급 변경은 신규 판매부터 적용됩니다. 이미 등록된 판매 건의 단가는 바뀌지 않습니다.</p>
    <p class="q-hint">등급별 정량 기준은 공식 기준서 확인 전까지 확정값이 아닙니다. 등급은 측정값으로 자동 판정하지 않고 사람이 선택합니다.</p>
    <p v-if="status" class="q-status" role="status">
      {{ status }}
      <RouterLink v-if="decidedCycle" :to="{ path: '/quality', query: { crop_cycle_id: decidedCycle } }">품질검사 보기</RouterLink>
    </p>
    <ClosedAwareBanner v-if="banner" :text="banner" :month="closedMonth || undefined" :crop-cycle-id="closedMonth && selected?.crop_cycle_id ? selected.crop_cycle_id : closedMonth && target ? target.crop_cycle_id : undefined">
      <BaseButton v-if="bannerNetworkRead" weight="outline" @click="loadList()">다시 조회</BaseButton>
    </ClosedAwareBanner>
    <p v-if="testId && targetMissing" class="q-hint" role="alert">품질검사를 찾을 수 없습니다.</p>

    <section v-if="target && canCreate" class="q-section" aria-label="등급 변경 요청">
      <h2>등급 변경 요청</h2>
      <p class="q-hint">대상 검사: {{ target.test_date }} · {{ target.crop_cycle_id }}</p>
      <p class="q-hint">현재 공식 등급: {{ target.official_grade ? target.official_grade.detail_name : '없음' }}</p>
      <p class="q-hint">현재 거래처 등급: {{ target.buyer_grade ? target.buyer_grade.detail_name : '없음' }}</p>
      <form class="q-form" novalidate @submit.prevent="submitRequest">
        <fieldset class="q-radios">
          <legend class="form-label">등급 구분</legend>
          <label><input type="radio" name="grade_type" value="OFFICIAL" :checked="reqType === 'OFFICIAL'" @change="pickType('OFFICIAL')" />{{ GRADE_TYPE_LABEL.OFFICIAL }}</label>
          <label><input type="radio" name="grade_type" value="BUYER" :checked="reqType === 'BUYER'" @change="pickType('BUYER')" />{{ GRADE_TYPE_LABEL.BUYER }}</label>
        </fieldset>
        <div class="form-field">
          <label class="form-label form-label--required" for="qr-grade">새 등급</label>
          <select id="qr-grade" v-model="reqGrade" class="form-control" :aria-invalid="reqErrors.new_grade_detail_id ? 'true' : undefined" :aria-describedby="reqErrors.new_grade_detail_id ? 'qr-grade-e' : undefined">
            <option value="">선택해 주세요</option>
            <option v-for="g in reqOptions" :key="g.id" :value="g.id">{{ g.label }}</option>
          </select>
          <p v-if="reqErrors.new_grade_detail_id" id="qr-grade-e" class="form-error-msg">{{ reqErrors.new_grade_detail_id }}</p>
        </div>
        <div class="form-field">
          <label class="form-label form-label--required" for="qr-reason">사유</label>
          <textarea id="qr-reason" v-model="reqReason" class="form-control" :class="{ 'is-error': !!reqErrors.reason }" rows="2" aria-required="true" :aria-invalid="reqErrors.reason ? 'true' : undefined" :aria-describedby="reqErrors.reason ? 'qr-reason-e' : undefined" />
          <p v-if="reqErrors.reason" id="qr-reason-e" class="form-error-msg">{{ reqErrors.reason }}</p>
        </div>
        <p v-if="reqState && reqState.reason" class="q-reason">{{ reqState.reason }}</p>
        <div class="q-actions q-actions--end"><BaseButton type="submit" :disabled="reqBusy || !reqState?.enabled">변경 요청</BaseButton></div>
      </form>
    </section>

    <section v-if="target" class="q-section" aria-label="변경 이력">
      <h2>변경 이력</h2>
      <p v-if="targetHistory.length === 0" class="q-hint">이 검사의 등급 변경 이력이 없습니다.</p>
      <ol v-else class="q-history">
        <li v-for="h in targetHistory" :key="h.history_id">{{ GRADE_TYPE_LABEL[h.grade_type] }} {{ step(h) }} · {{ STATUS_LABEL[h.approval_status] }} · 요청 {{ who(h.requested_by) }} · 처리 {{ who(h.approved_by) }}</li>
      </ol>
    </section>

    <p v-if="!loaded && !banner" class="q-empty" aria-busy="true">불러오는 중입니다.</p>
    <div v-if="loaded" class="q-split">
      <section class="q-section" aria-label="승인 대기 목록">
        <h2>승인 대기 목록</h2>
        <p v-if="items.length === 0" class="q-empty">승인 대기 중인 등급 변경 요청이 없습니다.</p>
        <div v-else class="q-scroll" tabindex="0" role="group" aria-label="승인 대기 표(가로 스크롤)">
          <table class="q-table">
            <thead>
              <tr>
                <th scope="col">검사일</th>
                <th scope="col">작형</th>
                <th scope="col">등급 구분</th>
                <th scope="col">변경 등급</th>
                <th scope="col">요청일시</th>
                <th scope="col">요청자</th>
                <th scope="col">상태</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="c in items" :key="c.history_id" :class="{ 'is-selected': c.history_id === selectedId }">
                <td><button type="button" class="q-rowbtn" :aria-pressed="c.history_id === selectedId ? 'true' : 'false'" @click="open(c)">{{ c.test_date ?? '-' }}</button></td>
                <td>{{ c.crop_cycle_id ?? '-' }}</td>
                <td>{{ GRADE_TYPE_LABEL[c.grade_type] }}</td>
                <td>{{ step(c) }}</td>
                <td>{{ formatDateTime(c.requested_at) }}</td>
                <td>{{ who(c.requested_by) }}</td>
                <td><span class="q-badge">{{ STATUS_LABEL[c.approval_status] }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section v-if="selected" class="q-section" aria-label="등급 변경 상세">
        <h2>{{ selected.test_date }} · {{ GRADE_TYPE_LABEL[selected.grade_type] }}</h2>
        <dl class="q-dl">
          <dt>작형</dt>
          <dd>{{ selected.crop_cycle_id ?? '-' }}</dd>
          <dt>검사일</dt>
          <dd>{{ selected.test_date ?? '-' }}</dd>
          <dt>등급 구분</dt>
          <dd>{{ GRADE_TYPE_LABEL[selected.grade_type] }}</dd>
          <dt>이전 등급</dt>
          <dd>{{ nameOf(selected.previous_grade_detail_id, selected.previous_grade_code) }}<span v-if="unconfirmed(selected.previous_grade_detail_id)" class="q-badge"> {{ UNCONFIRMED }}</span></dd>
          <dt>새 등급</dt>
          <dd>{{ nameOf(selected.new_grade_detail_id, selected.new_grade_code) }}<span v-if="unconfirmed(selected.new_grade_detail_id)" class="q-badge"> {{ UNCONFIRMED }}</span></dd>
          <dt>요청 사유</dt>
          <dd>{{ selected.reason || '-' }}</dd>
          <dt>요청자</dt>
          <dd>{{ who(selected.requested_by) }}</dd>
          <dt>요청일시</dt>
          <dd>{{ formatDateTime(selected.requested_at) }}</dd>
          <dt>상태</dt>
          <dd><span class="q-badge">{{ STATUS_LABEL[selected.approval_status] }}</span></dd>
        </dl>
        <div class="q-actions">
          <BaseButton v-if="approve?.show" :disabled="!approve.enabled || busy" :loading="busy && mode === 'none'" @click="doApprove">승인</BaseButton>
          <BaseButton v-if="reject?.show" weight="outline" :disabled="!reject.enabled || busy || mode === 'reject'" @click="startReject">반려</BaseButton>
          <BaseButton v-if="selected.crop_cycle_id" weight="outline" :to="`/quality?crop_cycle_id=${encodeURIComponent(selected.crop_cycle_id)}`">품질검사 보기</BaseButton>
        </div>
        <p v-for="line in reasonLines" :key="line" class="q-reason">{{ line }}</p>

        <section v-if="mode === 'reject'" aria-label="등급 변경 반려">
          <form class="q-form" novalidate @submit.prevent="doReject">
            <p class="q-hint">반려하면 검사의 등급은 그대로입니다. 반려 사유는 이력에 남습니다.</p>
            <div class="form-field">
              <label class="form-label form-label--required" for="qj-reason">반려 사유</label>
              <textarea id="qj-reason" v-model="reason" class="form-control" :class="{ 'is-error': !!reasonError }" rows="2" aria-required="true" :aria-invalid="reasonError ? 'true' : undefined" :aria-describedby="reasonError ? 'qj-reason-e' : undefined" @input="reasonError = ''" />
              <p v-if="reasonError" id="qj-reason-e" class="form-error-msg">{{ reasonError }}</p>
            </div>
            <div class="q-actions q-actions--end">
              <BaseButton weight="outline" @click="closePanel()">닫기</BaseButton>
              <BaseButton type="submit" :disabled="busy">반려 확정</BaseButton>
            </div>
          </form>
        </section>

        <section class="q-section" aria-label="이 검사의 변경 이력">
          <h2>변경 이력</h2>
          <ol class="q-history">
            <li v-for="h in detailHistory" :key="h.history_id">{{ GRADE_TYPE_LABEL[h.grade_type] }} {{ step(h) }} · {{ STATUS_LABEL[h.approval_status] }} · 요청 {{ who(h.requested_by) }} · 처리 {{ who(h.approved_by) }}</li>
          </ol>
        </section>
      </section>
    </div>
  </div>
</template>
