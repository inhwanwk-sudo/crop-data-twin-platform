<script setup lang="ts">
// @trace FR-PEST-01 FR-PEST-02 FR-PEST-03 FR-AUTH-04 FR-AUTH-25
// SCR-PEST-01 병해충 발생 현황·정정 (PC, /pest). Spec: screen design Extended v1.15 + API Extended v1.10 section 2. Filter (crop cycle, pest, severity, period), list
// (newest first) left, detail panel right. Reading = PEST_DISEASE_VIEW; correcting, cancelling and adding photos = PEST_DISEASE_CREATE; without it the controls are not
// there. No create button on the list (input is the mobile screen SCR-PEST-M-01). Correction and '병해충 기록 취소' need a reason (never delete); a cancelled record stays
// in the list, grey and marked, until the next read. A closed month is only known to the server: 409 -> the reopen-request guidance. The AI advice of a record is shown
// as the same AiAdviceCard as everywhere (NFR-PEST-01); the list only says whether an advice exists (no AI call per row).
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'
import BaseButton from '@/components/BaseButton.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { useAccessStore } from '@/shell/access'
import { cancelPest, getAdvice, getPest, listCycles, listFieldNames, listPestTypes, listPests, patchPest } from '../api'
import AiAdviceCard from '../components/AiAdviceCard.vue'
import PestFields from '../components/PestFields.vue'
import PestPhotoModal from '../components/PestPhotoModal.vue'
import { describeError, type ErrorKind } from '../errors'
import { FIELDS, SEVERITIES, SEVERITY_LABEL, authorLabel, blankForm, formFromRecord, formatArea, toPatchBody, todayKst, validateForm, type FormValues } from '../rules'
import type { CycleOption, PestList, PestPhoto, PestRecord, PestTypeGroup } from '../types'
import '../pest.css'

const LIMIT = 100
const access = useAccessStore()
const today = todayKst()

const cycles = ref<CycleOption[]>([])
const groups = ref<PestTypeGroup[]>([])
const fieldNames = ref<Record<string, string>>({})
const filter = reactive({ cycle: '', pest: '', severity: '', from: '', to: '' })
const list = ref<PestList | null>(null)
const offset = ref(0)
const loading = ref(false)
const status = ref('')
const banner = ref('')
const bannerKind = ref<ErrorKind>('other')
const selectedId = ref('')
const detail = ref<PestRecord | null>(null)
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
const canCreate = computed(() => access.can('PEST_DISEASE_CREATE'))
const rows = computed<PestRecord[]>(() => {
  const items = list.value?.items ?? []
  return items.filter((r) => (!filter.severity || r.severity_level === filter.severity) && (!filter.from || r.occurred_date >= filter.from) && (!filter.to || r.occurred_date <= filter.to))
})
const selectedRow = computed(() => rows.value.find((r) => r.pest_log_id === selectedId.value) ?? null)
const nameOfPest = (r: PestRecord) => r.pest_detail_name || '-'
const shown = computed<Record<string, string>>(() => {
  const out: Record<string, string> = {}
  const c = validateForm(form, today) as Record<string, string>
  for (const k of Object.keys(c)) if (submitted.value || touched.has(k)) out[k] = c[k]
  for (const [k, v] of Object.entries(serverErrors.value)) if (!out[k]) out[k] = v
  return out
})
const cancelledReason = '취소된 기록은 정정·취소할 수 없습니다.'
const closeMonth = computed(() => (detail.value ? detail.value.occurred_date.slice(0, 7) : undefined))

async function load() {
  loading.value = true
  banner.value = ''
  try {
    const fresh = await listPests({ farmBusinessId: access.activeFarmId, cropCycleId: filter.cycle, pestDetailId: filter.pest, limit: LIMIT, offset: offset.value })
    const kept = (list.value?.items ?? []).filter((r) => r.cancelled && !fresh.items.some((x) => x.pest_log_id === r.pest_log_id) && selectedId.value === r.pest_log_id)
    list.value = { ...fresh, items: [...fresh.items, ...kept] }
    if (selectedId.value && !list.value.items.some((r) => r.pest_log_id === selectedId.value)) closePanel(true)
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
    const rec = await getPest(id)
    // The detail only carries a summary (no per-value marks, no review source): the full advice is read once so every value is marked and a REVIEWED advice shows its source.
    if (rec.ai_advice) {
      try {
        rec.ai_advice = await getAdvice(rec.ai_advice.response_id)
      } catch {
        /* the summary is shown; it carries the same fixed marks */
      }
    }
    detail.value = rec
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
  }
}
async function open(r: PestRecord) {
  closePanel()
  banner.value = ''
  selectedId.value = r.pest_log_id
  detail.value = r
  await loadDetail(r.pest_log_id)
  if (selectedRow.value?.cancelled && detail.value) detail.value.cancelled = true
}
function startEdit() {
  if (!detail.value) return
  closePanel()
  Object.assign(form, formFromRecord(detail.value))
  mode.value = 'edit'
}
function startCancel() {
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
  const v = describeError(e, [...FIELDS, 'reason'], verb)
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
    await patchPest(rec.pest_log_id, body)
    status.value = '병해충 기록을 정정했습니다.'
    closePanel()
    await load()
    await loadDetail(rec.pest_log_id)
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
    await cancelPest(rec.pest_log_id, reason.value.trim())
    rec.cancelled = true
    const row = list.value?.items.find((r) => r.pest_log_id === rec.pest_log_id)
    if (row) row.cancelled = true
    status.value = '병해충 기록을 취소했습니다.'
    closePanel()
  } catch (e) {
    fail(e, '취소')
  } finally {
    busy.value = false
  }
}
function onPhotoAdded(p: PestPhoto) {
  if (detail.value) {
    detail.value.photos = [...detail.value.photos, p]
    detail.value.photo_count = detail.value.photos.length
  }
}

onMounted(async () => {
  const [c, g, f] = await Promise.allSettled([access.activeFarmId ? listCycles(access.activeFarmId) : Promise.resolve([] as CycleOption[]), listPestTypes(), access.activeFarmId ? listFieldNames(access.activeFarmId) : Promise.resolve({})])
  if (c.status === 'fulfilled') cycles.value = c.value
  if (g.status === 'fulfilled') groups.value = g.value
  if (f.status === 'fulfilled') fieldNames.value = f.value
  await load()
})
</script>

<template>
  <div class="pest-page">
    <h1>병해충 발생 현황</h1>
    <p class="pest-lead">작형별 병해충 발생 기록을 보고 마감 전 기록은 사유와 함께 정정하거나 취소합니다. 입력은 모바일 화면(병해충 발생 입력)에서 합니다.</p>
    <p class="pest-actions"><RouterLink class="btn btn--outline btn--neutral btn--md" to="/pest/ai-reviews">AI 조언 검토</RouterLink></p>
    <p v-if="status" class="pest-status" role="status">{{ status }}</p>
    <ClosedAwareBanner v-if="banner" :text="banner" :month="closeMonth" :crop-cycle-id="detail?.crop_cycle_id">
      <BaseButton v-if="bannerKind === 'network'" weight="outline" @click="load()">다시 조회</BaseButton>
      <BaseButton v-if="bannerKind === 'concurrent'" weight="outline" @click="reloadAll()">새로 불러오기</BaseButton>
    </ClosedAwareBanner>

    <form class="pest-filter" aria-label="병해충 조회 조건" @submit.prevent="query">
      <div class="form-field">
        <label class="form-label" for="pest-f-cycle">작형</label>
        <select id="pest-f-cycle" v-model="filter.cycle" class="form-control">
          <option value="">전체 작형</option>
          <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="pest-f-pest">병해충</label>
        <select id="pest-f-pest" v-model="filter.pest" class="form-control">
          <option value="">전체</option>
          <optgroup v-for="g in groups" :key="g.group_id" :label="g.group_name">
            <option v-for="o in g.options" :key="o.detail_id" :value="o.detail_id">{{ o.detail_name }}</option>
          </optgroup>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="pest-f-sev">발생정도</label>
        <select id="pest-f-sev" v-model="filter.severity" class="form-control">
          <option value="">전체</option>
          <option v-for="s in SEVERITIES" :key="s" :value="s">{{ SEVERITY_LABEL[s] }}</option>
        </select>
      </div>
      <div class="form-field">
        <label class="form-label" for="pest-f-from">기간 시작</label>
        <input id="pest-f-from" v-model="filter.from" type="date" class="form-control" />
      </div>
      <div class="form-field">
        <label class="form-label" for="pest-f-to">기간 끝</label>
        <input id="pest-f-to" v-model="filter.to" type="date" class="form-control" />
      </div>
      <div class="pest-actions"><BaseButton type="submit" :loading="loading">조회</BaseButton></div>
    </form>
    <p class="pest-hint">작형·병해충은 서버에서 조회하고, 발생정도·기간은 불러온 목록에서 거릅니다.</p>

    <div class="pest-split">
      <section class="pest-section" aria-label="병해충 발생 기록">
        <h2>병해충 발생 기록</h2>
        <p v-if="loading && !list" class="pest-empty" aria-busy="true">불러오는 중입니다.</p>
        <p v-else-if="list && rows.length === 0" class="pest-empty">조건에 맞는 병해충 기록이 없습니다.</p>
        <div v-else-if="list" class="pest-scroll" tabindex="0" role="group" aria-label="병해충 기록 표(가로 스크롤)">
          <table class="pest-table">
            <thead>
              <tr>
                <th scope="col">발생일</th>
                <th scope="col">필지</th>
                <th scope="col">병해충</th>
                <th scope="col">발생정도</th>
                <th scope="col" class="num">피해면적(㎡)</th>
                <th scope="col">조치내용</th>
                <th scope="col">AI 조언</th>
                <th scope="col">작성자</th>
                <th scope="col">상태</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in rows" :key="r.pest_log_id" :class="{ 'is-cancelled': r.cancelled, 'is-selected': r.pest_log_id === selectedId }">
                <td><button type="button" class="pest-rowbtn" :aria-pressed="r.pest_log_id === selectedId ? 'true' : 'false'" @click="open(r)">{{ r.occurred_date }}</button></td>
                <td>{{ (r.field_id && fieldNames[r.field_id]) || '-' }}</td>
                <td>{{ nameOfPest(r) }}</td>
                <td>{{ SEVERITY_LABEL[r.severity_level] }}</td>
                <td class="num">{{ formatArea(r.damaged_area_m2) }}</td>
                <td class="pest-clip">{{ r.action_taken ?? '-' }}</td>
                <td>{{ r.has_ai ? 'AI 조언 있음(참고용)' : 'AI 조언 없음' }}</td>
                <td>{{ authorLabel(r.created_by, meId) }}</td>
                <td>{{ r.cancelled ? '취소됨' : '정상' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-if="list && list.total > LIMIT" class="pest-pager">
          {{ list.offset + 1 }}–{{ Math.min(list.offset + LIMIT, list.total) }} / {{ list.total }}건
          <BaseButton weight="outline" :disabled="list.offset === 0" @click="page(-1)">이전</BaseButton>
          <BaseButton weight="outline" :disabled="list.offset + LIMIT >= list.total" @click="page(1)">다음</BaseButton>
        </p>
      </section>

      <section v-if="detail" class="pest-section" aria-label="병해충 상세">
        <h2>{{ detail.occurred_date }} {{ nameOfPest(detail) }}</h2>
        <dl class="pest-dl">
          <dt>작형</dt><dd>{{ detail.crop_cycle_id }}</dd>
          <dt>필지</dt><dd>{{ (detail.field_id && fieldNames[detail.field_id]) || '-' }}</dd>
          <dt>발생정도</dt><dd>{{ SEVERITY_LABEL[detail.severity_level] }}</dd>
          <dt>피해면적(㎡)</dt><dd>{{ formatArea(detail.damaged_area_m2) }}</dd>
          <dt>조치내용</dt><dd>{{ detail.action_taken ?? '-' }}</dd>
          <dt>사진</dt><dd>{{ detail.photo_count }}장</dd>
          <dt>상태</dt><dd>{{ detail.cancelled ? '취소됨' : '정상' }}</dd>
        </dl>

        <div class="pest-actions">
          <BaseButton v-if="canCreate" :disabled="detail.cancelled || mode === 'edit'" :title="detail.cancelled ? cancelledReason : undefined" @click="startEdit">정정</BaseButton>
          <BaseButton v-if="canCreate" weight="outline" :disabled="detail.cancelled || mode === 'cancel'" :title="detail.cancelled ? cancelledReason : undefined" @click="startCancel">병해충 기록 취소</BaseButton>
          <BaseButton weight="outline" @click="photoOpen = true">사진 보기·추가</BaseButton>
          <RouterLink v-if="detail.ai_advice || detail.ai_response_id" class="btn btn--outline btn--neutral btn--md" :to="{ path: '/pest/ai-reviews', query: { response_id: detail.ai_advice?.response_id ?? detail.ai_response_id ?? '' } }">AI 조언 보기</RouterLink>
        </div>

        <AiAdviceCard v-if="detail.ai_advice" :advice="detail.ai_advice" />
        <p v-else class="pest-hint">아직 AI 조언이 없습니다. 조언은 모바일 입력 화면에서 요청합니다.</p>

        <form v-if="mode === 'edit'" class="pest-form" aria-label="병해충 정정" novalidate @submit.prevent="saveEdit">
          <p class="pest-hint">마감 전 기록만 정정할 수 있습니다. 정정 사유와 바뀐 값은 이력에 남습니다. 연결된 AI 조언은 유지됩니다.</p>
          <PestFields id-prefix="pe" :form="form" :errors="shown" :groups="groups" :max-date="today" @touch="touch" />
          <div class="form-field">
            <label class="form-label form-label--required" for="pe-reason">정정 사유</label>
            <textarea id="pe-reason" v-model="reason" class="form-control" :class="{ 'is-error': !!reasonError }" rows="2" aria-required="true" :aria-invalid="reasonError ? 'true' : undefined" :aria-describedby="reasonError ? 'pe-reason-error' : undefined" @input="reasonError = ''" />
            <p v-if="reasonError" id="pe-reason-error" class="form-error-msg">{{ reasonError }}</p>
          </div>
          <div class="pest-actions pest-actions--end">
            <BaseButton weight="outline" @click="closePanel()">닫기</BaseButton>
            <BaseButton type="submit" :disabled="busy">정정 저장</BaseButton>
          </div>
        </form>

        <form v-if="mode === 'cancel'" class="pest-form" aria-label="병해충 기록 취소" novalidate @submit.prevent="confirmCancel">
          <p class="pest-hint">취소한 기록은 목록에 취소됨으로 남고 집계에서 빠집니다. 연결된 AI 조언은 참조 이력으로 남습니다.</p>
          <div class="form-field">
            <label class="form-label form-label--required" for="pec-reason">취소 사유</label>
            <textarea id="pec-reason" v-model="reason" class="form-control" :class="{ 'is-error': !!reasonError }" rows="2" aria-required="true" :aria-invalid="reasonError ? 'true' : undefined" :aria-describedby="reasonError ? 'pec-reason-error' : undefined" @input="reasonError = ''" />
            <p v-if="reasonError" id="pec-reason-error" class="form-error-msg">{{ reasonError }}</p>
          </div>
          <div class="pest-actions pest-actions--end">
            <BaseButton weight="outline" @click="closePanel()">닫기</BaseButton>
            <BaseButton type="submit" :disabled="busy">취소 확정</BaseButton>
          </div>
        </form>
      </section>
    </div>

    <PestPhotoModal
      v-if="photoOpen && detail"
      :pest-log-id="detail.pest_log_id"
      :photos="detail.photos"
      :can-edit="canCreate"
      :blocked="detail.cancelled ? '취소된 병해충 기록에는 사진을 추가할 수 없습니다.' : ''"
      @close="photoOpen = false"
      @added="onPhotoAdded"
    />
  </div>
</template>
