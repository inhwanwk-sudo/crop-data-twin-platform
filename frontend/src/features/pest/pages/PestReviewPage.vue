<script setup lang="ts">
// @trace FR-PEST-02 FR-PEST-03 FR-AUTH-04
// SCR-PEST-02 AI 조언 검토 (PC, /pest/ai-reviews[?response_id=]). Spec: screen design Extended v1.15 + API Extended v1.10 section 2. Left: the advice waiting for review
// (GET /approvals/pending?type=PEST_DISEASE_APPROVE: not yet REVIEWED, other people's requests only); right: the advice (AiAdviceCard, NFR-PEST-01), the review form and
// the change history. Reading = PEST_DISEASE_VIEW; the review area exists only with PEST_DISEASE_APPROVE (FARM_OWNER, FARM_MANAGER) and not at all for others
// (CONSULTANT reads only). The requester sees the review button disabled with the reason (ADR-0103 #5; the server answers 403 anyway). REVIEWED needs the three
// source_ref parts and a reason; only then the agrochemical values are shown as confirmed, with the source. Closed month / same status / concurrent change are
// answered by the server (409) and explained here.
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import BaseButton from '@/components/BaseButton.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { useAccessStore } from '@/shell/access'
import { getAdvice, listPending, reviewAdvice, reviewHistory, sendFeedback } from '../api'
import AiAdviceCard from '../components/AiAdviceCard.vue'
import { describeError, type ErrorKind } from '../errors'
import { REVIEW_STATUS_LABEL, REVIEW_TARGETS, buildReviewBody, reviewAction, todayKst, validateReview, type ReviewValues } from '../rules'
import type { AiView, HistoryItem, PendingItem, ReviewStatus } from '../types'
import '../pest.css'

const access = useAccessStore()
const route = useRoute()
const today = todayKst()

const pending = ref<PendingItem[]>([])
const pendingLoaded = ref(false)
const advice = ref<AiView | null>(null)
const history = ref<HistoryItem[]>([])
const form = reactive<ReviewValues>({ target: 'OFFICIAL_SOURCE_REQUIRED', reason: '', institution: '', document_name: '', confirmed_date: '' })
const errors = ref<Record<string, string>>({})
const submitted = ref(false)
const busy = ref(false)
const status = ref('')
const banner = ref('')
const bannerKind = ref<ErrorKind>('other')
const comment = ref('')
const feedbackDone = ref(false)
const feedbackBusy = ref(false)

const meId = computed(() => access.me?.user.app_user_id ?? null)
const canApprove = computed(() => access.can('PEST_DISEASE_APPROVE'))
const action = computed(() => reviewAction({ canApprove: canApprove.value, requestedBy: advice.value?.requested_by ?? null, meId: meId.value, closed: false, status: advice.value?.review_status ?? '' }))
const targets = REVIEW_TARGETS
const label = (s: string | null) => (s && s in REVIEW_STATUS_LABEL ? REVIEW_STATUS_LABEL[s as ReviewStatus] : (s ?? '-'))
const day = (t: string | null) => (t ? t.slice(0, 10) : '-')

async function loadPending() {
  banner.value = ''
  try {
    pending.value = canApprove.value ? await listPending(access.activeFarmId) : []
  } catch (e) {
    const v = describeError(e, [], '조회')
    banner.value = v.banner
    bannerKind.value = v.kind
  } finally {
    pendingLoaded.value = true
  }
}
async function loadHistory(id: string) {
  try {
    history.value = await reviewHistory(id)
  } catch {
    history.value = []
  }
}
function resetForm(a: AiView) {
  form.target = REVIEW_TARGETS.find((t) => t !== a.review_status) ?? 'OFFICIAL_SOURCE_REQUIRED'
  form.reason = ''
  form.institution = ''
  form.document_name = ''
  form.confirmed_date = ''
  errors.value = {}
  submitted.value = false
}
async function open(id: string) {
  status.value = ''
  banner.value = ''
  feedbackDone.value = false
  comment.value = ''
  try {
    const a = await getAdvice(id)
    advice.value = a
    resetForm(a)
    await loadHistory(id)
  } catch (e) {
    const v = describeError(e, [], '조회')
    banner.value = v.banner
    bannerKind.value = v.kind
  }
}
async function submit() {
  const a = advice.value
  if (!a || busy.value || !action.value.enabled) return
  submitted.value = true
  status.value = ''
  banner.value = ''
  errors.value = validateReview(form, today)
  if (Object.keys(errors.value).length > 0) return
  busy.value = true
  try {
    advice.value = await reviewAdvice(a.response_id, buildReviewBody(form, a.updated_at))
    status.value = '검토상태를 변경했습니다.'
    resetForm(advice.value)
    submitted.value = false
    await Promise.all([loadHistory(a.response_id), loadPending()])
  } catch (e) {
    const v = describeError(e, ['reason', 'source_ref', 'review_status'], '저장')
    if (v.fields.reason) errors.value = { ...errors.value, reason: v.fields.reason }
    if (v.fields.source_ref) errors.value = { ...errors.value, institution: v.fields.source_ref }
    banner.value = v.banner
    bannerKind.value = v.kind
  } finally {
    busy.value = false
  }
}
async function feedback(rating: 'HELPFUL' | 'NOT_HELPFUL') {
  const a = advice.value
  if (!a || feedbackBusy.value || feedbackDone.value) return
  feedbackBusy.value = true
  try {
    await sendFeedback(a.response_id, rating, comment.value)
    feedbackDone.value = true
    status.value = '의견을 보냈습니다. 고맙습니다.'
  } catch (e) {
    const v = describeError(e, [], '의견 보내기')
    banner.value = v.banner
    bannerKind.value = v.kind
  } finally {
    feedbackBusy.value = false
  }
}
const sourceText = (s: HistoryItem['source_ref']) => (s ? `출처: ${s.institution} · ${s.document_name} · ${s.confirmed_date}` : '')

onMounted(async () => {
  await loadPending()
  const id = typeof route.query.response_id === 'string' ? route.query.response_id : ''
  if (id) await open(id)
})
</script>

<template>
  <div class="pest-page">
    <h1>AI 조언 검토</h1>
    <p class="pest-lead">AI 조언은 참고용입니다. 공식 자료 또는 농업기술센터 검토를 거쳐 '검토 완료'가 된 조언만 농약·비료 수치가 확정값으로 표시됩니다.</p>
    <p class="pest-actions"><BaseButton weight="outline" @click="loadPending">새로 고침</BaseButton></p>
    <p v-if="status" class="pest-status" role="status">{{ status }}</p>
    <ClosedAwareBanner v-if="banner" :text="banner">
      <BaseButton v-if="bannerKind === 'network'" weight="outline" @click="loadPending">다시 조회</BaseButton>
    </ClosedAwareBanner>

    <div class="pest-split">
      <section class="pest-section" aria-label="AI 조언 검토 대기">
        <h2>검토 대기</h2>
        <p v-if="pendingLoaded && pending.length === 0" class="pest-empty">검토 대기 중인 AI 조언이 없습니다.</p>
        <ul v-else class="pest-list">
          <li v-for="p in pending" :key="p.target_id">
            <button type="button" class="pest-rowbtn" :aria-pressed="advice?.response_id === p.target_id ? 'true' : 'false'" @click="open(p.target_id)">{{ day(p.requested_at) }} · {{ p.crop_cycle_id }}</button>
          </li>
        </ul>
      </section>

      <section v-if="advice" class="pest-section" aria-label="AI 조언 상세">
        <h2>AI 조언</h2>
        <AiAdviceCard :advice="advice" />

        <form v-if="action.visible" class="pest-form" aria-label="AI 조언 검토" novalidate @submit.prevent="submit">
          <div class="form-field">
            <label class="form-label form-label--required" for="rv-target">검토상태</label>
            <select id="rv-target" v-model="form.target" class="form-control">
              <option v-for="t in targets" :key="t" :value="t">{{ REVIEW_STATUS_LABEL[t] }}</option>
            </select>
          </div>
          <div class="form-field">
            <label class="form-label form-label--required" for="rv-reason">사유</label>
            <textarea id="rv-reason" v-model="form.reason" class="form-control" :class="{ 'is-error': !!errors.reason }" rows="2" aria-required="true" :aria-invalid="errors.reason ? 'true' : undefined" :aria-describedby="errors.reason ? 'rv-reason-error' : undefined" />
            <p v-if="errors.reason" id="rv-reason-error" class="form-error-msg">{{ errors.reason }}</p>
          </div>
          <template v-if="form.target === 'REVIEWED'">
            <p class="pest-hint">검토 완료에는 확인한 출처(기관명·자료명·확인일)가 꼭 필요합니다.</p>
            <div class="form-field">
              <label class="form-label form-label--required" for="rv-inst">기관명</label>
              <input id="rv-inst" v-model="form.institution" class="form-control" :class="{ 'is-error': !!errors.institution }" type="text" maxlength="200" :aria-invalid="errors.institution ? 'true' : undefined" :aria-describedby="errors.institution ? 'rv-inst-error' : undefined" />
              <p v-if="errors.institution" id="rv-inst-error" class="form-error-msg">{{ errors.institution }}</p>
            </div>
            <div class="form-field">
              <label class="form-label form-label--required" for="rv-doc">자료명</label>
              <input id="rv-doc" v-model="form.document_name" class="form-control" :class="{ 'is-error': !!errors.document_name }" type="text" maxlength="200" :aria-invalid="errors.document_name ? 'true' : undefined" :aria-describedby="errors.document_name ? 'rv-doc-error' : undefined" />
              <p v-if="errors.document_name" id="rv-doc-error" class="form-error-msg">{{ errors.document_name }}</p>
            </div>
            <div class="form-field">
              <label class="form-label form-label--required" for="rv-date">확인일</label>
              <input id="rv-date" v-model="form.confirmed_date" class="form-control" :class="{ 'is-error': !!errors.confirmed_date }" type="date" :max="today" :aria-invalid="errors.confirmed_date ? 'true' : undefined" :aria-describedby="errors.confirmed_date ? 'rv-date-error' : undefined" />
              <p v-if="errors.confirmed_date" id="rv-date-error" class="form-error-msg">{{ errors.confirmed_date }}</p>
            </div>
          </template>
          <p v-if="!action.enabled" class="pest-hint pest-hint--strong">{{ action.reason }}</p>
          <div class="pest-actions pest-actions--end">
            <BaseButton type="submit" :disabled="!action.enabled || busy" :title="!action.enabled ? action.reason : undefined">검토상태 변경</BaseButton>
          </div>
        </form>

        <section class="pest-feedback-box" aria-label="조언 의견">
          <div class="form-field">
            <label class="form-label" for="rv-comment">의견 메모(선택)</label>
            <textarea id="rv-comment" v-model="comment" class="form-control" rows="2" maxlength="2000" :disabled="feedbackDone" />
          </div>
          <div class="pest-actions">
            <BaseButton weight="outline" :disabled="feedbackDone || feedbackBusy" @click="feedback('HELPFUL')">도움됨</BaseButton>
            <BaseButton weight="outline" :disabled="feedbackDone || feedbackBusy" @click="feedback('NOT_HELPFUL')">도움 안 됨</BaseButton>
          </div>
        </section>

        <section class="pest-history" aria-label="검토 이력">
          <h3>검토 이력</h3>
          <p v-if="history.length === 0" class="pest-hint">검토 이력이 없습니다.</p>
          <ol v-else>
            <li v-for="(h, i) in history" :key="i">
              {{ day(h.changed_at) }} · {{ label(h.previous_status) }} → {{ label(h.new_status) }} · {{ h.reviewer_role ?? '-' }} · {{ h.reason ?? '' }}
              <span v-if="h.source_ref"> · {{ sourceText(h.source_ref) }}</span>
            </li>
          </ol>
        </section>
      </section>
      <section v-else class="pest-section" aria-label="AI 조언 상세 안내">
        <p class="pest-empty">왼쪽에서 검토할 AI 조언을 고르세요.</p>
      </section>
    </div>
  </div>
</template>
