<script setup lang="ts">
// @trace FR-GROW-01 FR-GROW-03 FR-GROW-04 FR-AUTH-04 FR-AUTH-25
// SCR-GROW-01 생육조사 현황·정정 (PC, /growth). Spec: screen design Extended v1.15 + API Extended v1.10 section 1. Filter (crop cycle, period, stage), list (oldest first = a time series)
// left, detail panel right. Reading = GROWTH_VIEW; correcting, cancelling and adding photos = GROWTH_CREATE; without it the controls are not there. No create button (input is the
// mobile screen SCR-GROW-M-01). Correction (changed fields + reason) and '생육조사 취소' (reason; never delete) are disabled with the reason for a cancelled record or a closed month
// (GET close-status, ADR-0177 #2; the server's 409 CLOSED_PERIOD stays the final judge -> reopen-request guidance). After a correction the one-value rule (ADR-0056) holds; the stage
// table of required items is provisional (ADR-0078) and judged by the server: its 422 is shown beside the field. A cancelled row stays grey and marked until the next read.
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'
import BaseButton from '@/components/BaseButton.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { useAccessStore } from '@/shell/access'
import { cancelObservation, getObservation, isMonthClosed, listCycles, listObservations, listStages, patchObservation } from '../api'
import GrowthFields from '../components/GrowthFields.vue'
import GrowthPhotoModal from '../components/GrowthPhotoModal.vue'
import { describeError, type ErrorKind } from '../errors'
import { FIELDS, MEASUREMENT_NEEDED_TEXT, PROVISIONAL_NOTE, RIPENING_LABEL, authorLabel, blankForm, correctionAccess, formFromRecord, formatNum, hasMeasurement, lodgingLabel, requiredFieldsOf, toPatchBody, todayKst, validateForm, type FormValues } from '../rules'
import type { CycleOption, GrowthObservation, GrowthPhoto, ObservationList, StageOption } from '../types'
import '../growth.css'

const LIMIT = 100
const access = useAccessStore()
const today = todayKst()

const cycles = ref<CycleOption[]>([])
const stages = ref<StageOption[]>([])
const filter = reactive({ cycle: '', stage: '', from: '', to: '' })
const list = ref<ObservationList | null>(null)
const offset = ref(0)
const loading = ref(false)
const status = ref('')
const banner = ref('')
const bannerKind = ref<ErrorKind>('other')
const selectedId = ref('')
const detail = ref<GrowthObservation | null>(null)
const closed = ref(false)
const mode = ref<'none' | 'edit' | 'cancel'>('none')
const form = reactive<FormValues>(blankForm(today))
const reason = ref('')
const reasonError = ref('')
const touched = reactive(new Set<string>())
const submitted = ref(false)
const serverErrors = ref<Record<string, string>>({})
const busy = ref(false)
const photoOpen = ref(false)

const meId = computed(() => access.me?.user.app_user_id ?? null)
const canCreate = computed(() => access.can('GROWTH_CREATE'))
const rows = computed<GrowthObservation[]>(() => (list.value?.items ?? []).filter((r) => !filter.stage || r.growth_stage_detail_id === filter.stage))
const access2 = computed(() =>
  detail.value ? correctionAccess({ canCreate: canCreate.value, roles: access.activeRoles, createdBy: detail.value.created_by, meId: meId.value, cancelled: detail.value.cancelled, closed: closed.value }) : { visible: false, enabled: false, reason: '' },
)
const closeMonth = computed(() => (detail.value ? detail.value.observed_date.slice(0, 7) : undefined))
const required = computed(() => requiredFieldsOf(stages.value, form.growth_stage_detail_id))
const summaryLink = computed(() => (detail.value ? { path: '/growth/summary', query: { crop_cycle_id: detail.value.crop_cycle_id } } : '/growth/summary'))
const shown = computed<Record<string, string>>(() => {
  const out: Record<string, string> = {}
  const c = validateForm(form, today) as Record<string, string>
  for (const k of Object.keys(c)) if (submitted.value || touched.has(k)) out[k] = c[k]
  for (const [k, v] of Object.entries(serverErrors.value)) if (!out[k]) out[k] = v
  return out
})
const needValue = computed(() => mode.value === 'edit' && !hasMeasurement(form))

async function load() {
  loading.value = true
  banner.value = ''
  try {
    const fresh = await listObservations({ farmBusinessId: access.activeFarmId, cropCycleId: filter.cycle, from: filter.from, to: filter.to, limit: LIMIT, offset: offset.value })
    const kept = (list.value?.items ?? []).filter((r) => r.cancelled && !fresh.items.some((x) => x.observation_id === r.observation_id) && selectedId.value === r.observation_id)
    list.value = { ...fresh, items: [...fresh.items, ...kept] }
    if (selectedId.value && !list.value.items.some((r) => r.observation_id === selectedId.value)) closePanel(true)
  } catch (e) {
    const v = describeError(e, [], '조회')
    banner.value = v.banner
    bannerKind.value = v.kind
  } finally {
    loading.value = false
  }
}
async function query() {
  status.value = ''
  offset.value = 0
  closePanel(true)
  await load()
}
function page(delta: number) {
  offset.value = Math.max(0, offset.value + delta * LIMIT)
  closePanel(true)
  void load()
}

async function loadDetail(id: string) {
  try {
    const rec = await getObservation(id)
    detail.value = rec
    closed.value = false
    if (canCreate.value && access.activeFarmId) closed.value = await isMonthClosed(access.activeFarmId, rec.observed_date.slice(0, 7), rec.crop_cycle_id)
  } catch (e) {
    const v = describeError(e, [], '조회')
    banner.value = v.banner
    bannerKind.value = v.kind
  }
}
function closePanel(clearSelection = false) {
  mode.value = 'none'
  submitted.value = false
  touched.clear()
  serverErrors.value = {}
  reason.value = ''
  reasonError.value = ''
  if (clearSelection) {
    selectedId.value = ''
    detail.value = null
    closed.value = false
  }
}
async function open(r: GrowthObservation) {
  closePanel()
  banner.value = ''
  selectedId.value = r.observation_id
  detail.value = r
  closed.value = false
  await loadDetail(r.observation_id)
  const row = list.value?.items.find((x) => x.observation_id === r.observation_id)
  if (row?.cancelled && detail.value) detail.value.cancelled = true
}
function startEdit() {
  if (!detail.value || !access2.value.enabled) return
  closePanel()
  Object.assign(form, formFromRecord(detail.value))
  mode.value = 'edit'
}
function startCancel() {
  if (!access2.value.enabled) return
  closePanel()
  mode.value = 'cancel'
}
function touch(f: string) {
  touched.add(f)
  const next = { ...serverErrors.value }
  delete next[f]
  serverErrors.value = next
}
function fail(e: unknown, verb: string) {
  const v = describeError(e, [...FIELDS], verb)
  const { reason: r, ...rest } = v.fields
  serverErrors.value = rest
  if (r) reasonError.value = r
  banner.value = v.banner
  bannerKind.value = v.kind
}
async function reloadAll() {
  banner.value = ''
  await load()
  if (selectedId.value) await loadDetail(selectedId.value)
}

async function saveEdit() {
  const rec = detail.value
  if (!rec || busy.value) return
  submitted.value = true
  status.value = ''
  banner.value = ''
  reasonError.value = ''
  if (Object.keys(validateForm(form, today)).length > 0) return
  if (!hasMeasurement(form)) return
  if (!reason.value.trim()) {
    reasonError.value = '정정 사유를 입력해 주세요.'
    return
  }
  const body = toPatchBody(rec, form, reason.value)
  if (!body) {
    banner.value = '바뀐 내용이 없습니다. 수정한 뒤 저장해 주세요.'
    bannerKind.value = 'other'
    return
  }
  busy.value = true
  try {
    await patchObservation(rec.observation_id, body)
    status.value = '생육조사를 정정했습니다.'
    closePanel()
    await load()
    await loadDetail(rec.observation_id)
  } catch (e) {
    fail(e, '저장')
  } finally {
    busy.value = false
  }
}
async function confirmCancel() {
  const rec = detail.value
  if (!rec || busy.value) return
  status.value = ''
  banner.value = ''
  reasonError.value = ''
  if (!reason.value.trim()) {
    reasonError.value = '취소 사유를 입력해 주세요.'
    return
  }
  busy.value = true
  try {
    await cancelObservation(rec.observation_id, reason.value.trim())
    rec.cancelled = true
    const row = list.value?.items.find((r) => r.observation_id === rec.observation_id)
    if (row) row.cancelled = true
    status.value = '생육조사를 취소했습니다.'
    closePanel()
  } catch (e) {
    fail(e, '취소')
  } finally {
    busy.value = false
  }
}
function onPhotoAdded(p: GrowthPhoto) {
  if (detail.value) {
    detail.value.photos = [...detail.value.photos, p]
    detail.value.photo_count = detail.value.photos.length
    const row = list.value?.items.find((r) => r.observation_id === detail.value!.observation_id)
    if (row) row.photo_count = detail.value.photo_count
  }
}

onMounted(async () => {
  const [c, s] = await Promise.allSettled([access.activeFarmId ? listCycles(access.activeFarmId) : Promise.resolve([] as CycleOption[]), listStages(access.activeFarmId)])
  if (c.status === 'fulfilled') cycles.value = c.value
  if (s.status === 'fulfilled') stages.value = s.value.items
  await load()
})
</script>

<template>
  <div class="growth-page">
    <h1>생육조사 현황</h1>
    <p class="growth-lead">작형별 생육조사 기록을 날짜순으로 보고, 마감 전 기록은 사유와 함께 정정하거나 취소합니다. 입력은 모바일 화면(생육조사 입력)에서 합니다.</p>
    <p v-if="status" class="growth-status" role="status">{{ status }}</p>
    <ClosedAwareBanner v-if="banner" :text="banner" :month="closeMonth" :crop-cycle-id="detail?.crop_cycle_id">
      <BaseButton v-if="bannerKind === 'network'" weight="outline" @click="load()">다시 조회</BaseButton>
      <BaseButton v-if="bannerKind === 'concurrent'" weight="outline" @click="reloadAll()">새로 불러오기</BaseButton>
    </ClosedAwareBanner>

    <form class="growth-filter" aria-label="생육조사 조회 조건" @submit.prevent="query">
      <div class="form-field">
        <label class="form-label" for="growth-f-cycle">작형</label>
        <select id="growth-f-cycle" v-model="filter.cycle" class="form-control">
          <option value="">전체 작형</option>
          <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="growth-f-stage">생육단계</label>
        <select id="growth-f-stage" v-model="filter.stage" class="form-control">
          <option value="">전체</option>
          <option v-for="s in stages" :key="s.growth_stage_detail_id" :value="s.growth_stage_detail_id">{{ s.name }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="growth-f-from">기간 시작</label>
        <input id="growth-f-from" v-model="filter.from" type="date" class="form-control" />
      </div>
      <div class="form-field">
        <label class="form-label" for="growth-f-to">기간 끝</label>
        <input id="growth-f-to" v-model="filter.to" type="date" class="form-control" />
      </div>
      <div class="growth-actions"><BaseButton type="submit" :loading="loading">조회</BaseButton></div>
    </form>
    <p class="growth-hint">작형·기간은 서버에서 조회하고, 생육단계는 불러온 목록에서 거릅니다.</p>

    <div class="growth-split">
      <section class="growth-section" aria-label="생육조사 기록">
        <h2>생육조사 기록</h2>
        <p v-if="loading && !list" class="growth-empty" aria-busy="true">불러오는 중입니다.</p>
        <p v-else-if="list && rows.length === 0" class="growth-empty">생육조사 기록이 없습니다.</p>
        <div v-else-if="list" class="growth-scroll" tabindex="0" role="group" aria-label="생육조사 기록 표(가로 스크롤)">
          <table class="growth-table">
            <thead>
              <tr>
                <th scope="col">조사일</th>
                <th scope="col">생육단계</th>
                <th scope="col" class="num">초장(cm)</th>
                <th scope="col" class="num">분얼수</th>
                <th scope="col">엽색</th>
                <th scope="col">출수일</th>
                <th scope="col" class="num">출수율(%)</th>
                <th scope="col">등숙상태</th>
                <th scope="col">도복여부</th>
                <th scope="col" class="num">사진 수</th>
                <th scope="col">작성자</th>
                <th scope="col">상태</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in rows" :key="r.observation_id" :class="{ 'is-cancelled': r.cancelled, 'is-selected': r.observation_id === selectedId }">
                <td><button type="button" class="growth-rowbtn" :aria-pressed="r.observation_id === selectedId ? 'true' : 'false'" @click="open(r)">{{ r.observed_date }}</button></td>
                <td>{{ r.growth_stage_name || '-' }}</td>
                <td class="num">{{ formatNum(r.plant_height_cm) }}</td>
                <td class="num">{{ formatNum(r.tiller_count) }}</td>
                <td>{{ r.leaf_color ?? '-' }}</td>
                <td>{{ r.heading_date ?? '-' }}</td>
                <td class="num">{{ formatNum(r.heading_rate_pct) }}</td>
                <td>{{ r.ripening_status ? RIPENING_LABEL[r.ripening_status] : '-' }}</td>
                <td>{{ lodgingLabel(r.lodging_yn) }}</td>
                <td class="num">{{ r.photo_count }}</td>
                <td>{{ authorLabel(r.created_by, meId) }}</td>
                <td>{{ r.cancelled ? '취소됨' : '정상' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-if="list && list.total > LIMIT" class="growth-pager">
          {{ list.offset + 1 }}–{{ Math.min(list.offset + LIMIT, list.total) }} / {{ list.total }}건
          <BaseButton weight="outline" :disabled="list.offset === 0" @click="page(-1)">이전</BaseButton>
          <BaseButton weight="outline" :disabled="list.offset + LIMIT >= list.total" @click="page(1)">다음</BaseButton>
        </p>
      </section>

      <section v-if="detail" class="growth-section" aria-label="생육조사 상세">
        <h2>{{ detail.observed_date }} {{ detail.growth_stage_name }}</h2>
        <dl class="growth-dl">
          <dt>작형</dt><dd>{{ detail.crop_cycle_id }}</dd>
          <dt>초장(cm)</dt><dd>{{ formatNum(detail.plant_height_cm) }}</dd>
          <dt>분얼수</dt><dd>{{ formatNum(detail.tiller_count) }}</dd>
          <dt>엽색</dt><dd>{{ detail.leaf_color ?? '-' }}</dd>
          <dt>출수일</dt><dd>{{ detail.heading_date ?? '-' }}</dd>
          <dt>출수율(%)</dt><dd>{{ formatNum(detail.heading_rate_pct) }}</dd>
          <dt>등숙상태</dt><dd>{{ detail.ripening_status ? RIPENING_LABEL[detail.ripening_status] : '-' }}</dd>
          <dt>도복여부</dt><dd>{{ lodgingLabel(detail.lodging_yn) }}</dd>
          <dt>측정 방법</dt><dd>{{ detail.measure_method ?? '-' }}</dd>
          <dt>사진</dt><dd>{{ detail.photo_count }}장</dd>
          <dt>상태</dt><dd>{{ detail.cancelled ? '취소됨' : '정상' }}</dd>
        </dl>

        <ClosedAwareBanner v-if="closed && !detail.cancelled && access2.visible" :text="access2.reason" :month="closeMonth" :crop-cycle-id="detail.crop_cycle_id" />
        <p v-else-if="access2.visible && !access2.enabled" class="growth-hint">{{ access2.reason }}</p>
        <div class="growth-actions">
          <BaseButton v-if="access2.visible" :disabled="!access2.enabled || mode === 'edit'" :title="!access2.enabled ? access2.reason : undefined" @click="startEdit">정정</BaseButton>
          <BaseButton v-if="access2.visible" weight="outline" :disabled="!access2.enabled || mode === 'cancel'" :title="!access2.enabled ? access2.reason : undefined" @click="startCancel">생육조사 취소</BaseButton>
          <BaseButton weight="outline" @click="photoOpen = true">사진 보기·추가</BaseButton>
          <RouterLink class="btn btn--outline btn--neutral btn--md" :to="summaryLink">작형 요약 보기</RouterLink>
        </div>

        <form v-if="mode === 'edit'" class="growth-form" aria-label="생육조사 정정" novalidate @submit.prevent="saveEdit">
          <p class="growth-hint">마감 전 기록만 정정할 수 있습니다. 정정 사유와 바뀐 값은 이력에 남습니다. 정정한 뒤에도 측정값은 1개 이상 있어야 합니다.</p>
          <p class="growth-hint" role="note">{{ PROVISIONAL_NOTE }}</p>
          <GrowthFields id-prefix="ge" :form="form" :errors="shown" :stages="stages" :required="required" :max-date="today" @touch="touch" />
          <p v-if="needValue" class="form-error-msg">{{ MEASUREMENT_NEEDED_TEXT }}</p>
          <div class="form-field">
            <label class="form-label form-label--required" for="ge-reason">정정 사유</label>
            <textarea id="ge-reason" v-model="reason" class="form-control" :class="{ 'is-error': !!reasonError }" rows="2" aria-required="true" :aria-invalid="reasonError ? 'true' : undefined" :aria-describedby="reasonError ? 'ge-reason-error' : undefined" @input="reasonError = ''" />
            <p v-if="reasonError" id="ge-reason-error" class="form-error-msg">{{ reasonError }}</p>
          </div>
          <div class="growth-actions growth-actions--end">
            <BaseButton weight="outline" @click="closePanel()">닫기</BaseButton>
            <BaseButton type="submit" :disabled="busy">정정 저장</BaseButton>
          </div>
        </form>

        <form v-if="mode === 'cancel'" class="growth-form" aria-label="생육조사 취소" novalidate @submit.prevent="confirmCancel">
          <p class="growth-hint">취소한 기록은 목록에 취소됨으로 남고 요약·집계에서 빠집니다. 되돌릴 수 없습니다.</p>
          <div class="form-field">
            <label class="form-label form-label--required" for="gc-reason">취소 사유</label>
            <textarea id="gc-reason" v-model="reason" class="form-control" :class="{ 'is-error': !!reasonError }" rows="2" aria-required="true" :aria-invalid="reasonError ? 'true' : undefined" :aria-describedby="reasonError ? 'gc-reason-error' : undefined" @input="reasonError = ''" />
            <p v-if="reasonError" id="gc-reason-error" class="form-error-msg">{{ reasonError }}</p>
          </div>
          <div class="growth-actions growth-actions--end">
            <BaseButton weight="outline" @click="closePanel()">닫기</BaseButton>
            <BaseButton type="submit" :disabled="busy">취소 확정</BaseButton>
          </div>
        </form>
      </section>
    </div>

    <GrowthPhotoModal
      v-if="photoOpen && detail"
      :observation-id="detail.observation_id"
      :photos="detail.photos"
      :can-edit="canCreate"
      :blocked="detail.cancelled ? '취소된 생육조사에는 사진을 추가할 수 없습니다.' : ''"
      @close="photoOpen = false"
      @added="onPhotoAdded"
    />
  </div>
</template>
