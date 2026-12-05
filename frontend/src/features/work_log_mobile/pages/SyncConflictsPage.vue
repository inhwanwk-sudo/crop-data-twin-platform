<script setup lang="ts">
// @trace FR-WORK-03 FR-WORK-04 FR-AUTH-04
// SCR-WORK-M-02 오프라인 동기화 충돌 확인 (mobile, route /m/work/conflicts). Read-only: the waiting list of the outbox with state, reason
// and last try; a server conflict is '관리자 검토 대기' with the local/server values side by side — NEVER resolved on the phone
// (ADR-0065/0148, no last-write-wins); a 4xx failure can be edited or sent again with the same client_temp_id. Own entries only.
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useAccessStore } from '@/shell/access'
import { dismissLog, outbox, refreshConflictStates, refreshOutbox, resendLog, resendPhoto, syncNow } from '@/offline/service'
import type { OutboxLog } from '@/offline/types'
import { badgeOf, canResend, conflictRows, failureText, isEditable, photoLines, timeText } from '../view'
import '../work_log_mobile.css'

const access = useAccessStore()
const busy = ref(false)
const serverItems = ref<Array<{ work_log_id: string; log_date: string; work_name: string; cycle: string; data: Record<string, { local: unknown; server: unknown }> }>>([])

const farmId = computed(() => access.activeFarmId ?? '')
const owner = computed(() => access.me?.user.app_user_id ?? '')
const problems = computed(() => outbox.logs.filter((l) => l.status === 'SYNC_FAILED'))
const waiting = computed(() => outbox.logs.filter((l) => l.status === 'LOCAL_SAVED' || l.status === 'SYNC_PENDING'))
const sorted = computed(() => [...problems.value, ...waiting.value, ...outbox.logs.filter((l) => l.status === 'SYNCED')])
const localConflictIds = computed(() => new Set(outbox.logs.map((l) => l.work_log_id).filter(Boolean)))
const extra = computed(() => serverItems.value.filter((s) => !localConflictIds.value.has(s.work_log_id)))
const problemCount = computed(() => problems.value.length + extra.value.length)

const photosOf = (id: string) => outbox.photos.filter((p) => p.log_client_temp_id === id)
const failedPhotos = (id: string) => photosOf(id).filter((p) => p.status === 'FAILED')
const isConflict = (l: OutboxLog) => l.status === 'SYNC_FAILED' && l.failure_kind === 'CONFLICT'
const rowsOf = (l: OutboxLog) => conflictRows(l.conflict?.data ?? {})

/** Own conflicts that exist only on the server (another device): GET /work-logs?sync_status=SYNC_FAILED, author = me. */
async function loadServer(): Promise<void> {
  if (!farmId.value || !access.can('WORK_LOG_VIEW')) return
  try {
    const body = (await useAuthStore().api().get('/work-logs', { query: { farm_business_id: farmId.value, sync_status: 'SYNC_FAILED' } })) as { items?: Array<Record<string, unknown>> }
    serverItems.value = (body.items ?? [])
      .filter((r) => r.user_id === owner.value && typeof r.work_log_id === 'string')
      .map((r) => ({
        work_log_id: String(r.work_log_id),
        log_date: String(r.log_date ?? ''),
        work_name: String(r.work_name ?? '작업'),
        cycle: String(r.crop_cycle_id ?? ''),
        data: (typeof r.sync_conflict_data === 'object' && r.sync_conflict_data !== null ? r.sync_conflict_data : {}) as Record<string, { local: unknown; server: unknown }>,
      }))
  } catch {
    /* offline: the local list is what counts */
  }
}

async function refresh(): Promise<void> {
  busy.value = true
  try {
    await refreshConflictStates()
    await loadServer()
  } finally {
    busy.value = false
  }
}
async function sendNow(): Promise<void> {
  busy.value = true
  try {
    await syncNow(true)
  } finally {
    busy.value = false
  }
}
onMounted(async () => {
  await refreshOutbox()
  void loadServer()
})
</script>

<template>
  <div class="wm-page">
    <header class="wm-head">
      <div>
        <h1>동기화 상태·충돌 확인</h1>
        <p v-if="access.me" class="wm-sub">{{ access.displayName }}</p>
      </div>
      <RouterLink class="wm-btn wm-btn--outline" to="/m/work/new">입력으로</RouterLink>
    </header>

    <p v-if="!outbox.online" class="wm-note wm-note--info" aria-live="polite">오프라인입니다. 연결되면 자동으로 전송합니다. 입력한 내용은 이 기기에 보관되어 있습니다.</p>
    <p v-if="outbox.authLost" class="wm-note wm-note--danger" role="alert">로그인이 만료되었습니다. 다시 로그인하면 보관 중인 항목을 자동으로 전송합니다.</p>

    <div class="wm-toolbar">
      <button type="button" class="wm-btn wm-btn--primary" :disabled="!outbox.online || busy" :title="outbox.online ? undefined : '오프라인에서는 보낼 수 없습니다'" @click="sendNow()">지금 보내기</button>
      <button type="button" class="wm-btn wm-btn--outline" :disabled="busy" @click="refresh()">상태 새로고침</button>
    </div>

    <p v-if="problemCount === 0" class="wm-meta">충돌 항목이 없습니다.</p>
    <p v-else class="wm-meta">충돌·실패 항목 {{ problemCount }}건</p>
    <p v-if="waiting.length === 0" class="wm-meta">동기화 대기 중인 항목이 없습니다.</p>
    <p v-else class="wm-meta">동기화 대기 {{ waiting.length }}건</p>

    <ul v-if="sorted.length > 0 || extra.length > 0" class="wm-list" aria-label="동기화 목록">
      <li v-for="l in sorted" :key="l.client_temp_id" class="wm-card" :class="{ 'wm-card--review': isConflict(l), 'wm-card--failed': l.status === 'SYNC_FAILED' && !isConflict(l) }">
        <div class="wm-card__top">
          <h3>{{ l.display.work_name || '작업' }} · {{ l.payload.log_date }}</h3>
          <span class="wm-badge" :class="`wm-badge--${badgeOf(l).tone}`">{{ badgeOf(l).text }}</span>
        </div>
        <p class="wm-meta">{{ l.display.cycle }}<template v-if="l.display.plan_label"> · 계획 {{ l.display.plan_label }}</template></p>
        <p v-if="l.last_attempt_at" class="wm-meta">마지막 시도 {{ timeText(l.last_attempt_at) }}<template v-if="l.attempts > 0 && l.status === 'SYNC_PENDING'"> · 자동 재시도 대기</template></p>
        <p v-if="l.status === 'SYNC_FAILED'" :class="isConflict(l) ? 'wm-note' : 'wm-note wm-note--danger'">{{ failureText(l.failure_kind, l.last_error?.message ?? '') }}</p>
        <p v-for="f in l.last_error?.field_errors ?? []" v-show="l.status === 'SYNC_FAILED'" :key="f.field + f.message" class="wm-error">{{ f.message }}</p>
        <details v-if="isConflict(l)" class="wm-details">
          <summary>비교 보기</summary>
          <div class="wm-details__body">
            <table class="wm-table" aria-label="로컬 값과 서버 값 비교">
              <thead>
                <tr><th scope="col">항목</th><th scope="col">내 입력(로컬)</th><th scope="col">서버 값</th></tr>
              </thead>
              <tbody>
                <tr v-for="r in rowsOf(l)" :key="r.key"><th scope="row">{{ r.label }}</th><td>{{ r.local }}</td><td>{{ r.server }}</td></tr>
              </tbody>
            </table>
          </div>
        </details>
        <p v-for="t in photoLines(photosOf(l.client_temp_id))" :key="t" class="wm-meta">{{ t }}</p>
        <div v-if="canResend(l) || isEditable(l)" class="wm-toolbar">
          <RouterLink v-if="isEditable(l)" class="wm-btn wm-btn--outline" :to="`/m/work/new?draft=${l.client_temp_id}`">수정</RouterLink>
          <button v-if="canResend(l)" type="button" class="wm-btn wm-btn--primary" @click="resendLog(l.client_temp_id)">다시 보내기</button>
        </div>
        <button v-for="p in failedPhotos(l.client_temp_id).slice(0, 1)" :key="p.photo_id" type="button" class="wm-btn wm-btn--outline" @click="resendPhoto(p.photo_id)">사진 다시 보내기</button>
        <button v-if="l.status === 'SYNCED' && photosOf(l.client_temp_id).every((p) => p.status === 'DONE' || p.status === 'FAILED')" type="button" class="wm-btn wm-btn--outline" @click="dismissLog(l.client_temp_id)">목록에서 지우기</button>
      </li>
      <li v-for="s in extra" :key="s.work_log_id" class="wm-card wm-card--review">
        <div class="wm-card__top">
          <h3>{{ s.work_name }} · {{ s.log_date }}</h3>
          <span class="wm-badge wm-badge--warning">관리자 검토 대기</span>
        </div>
        <p class="wm-meta">{{ s.cycle }} · 다른 기기에서 보낸 항목</p>
        <p class="wm-note">{{ failureText('CONFLICT', '') }}</p>
        <details v-if="conflictRows(s.data).length" class="wm-details">
          <summary>비교 보기</summary>
          <div class="wm-details__body">
            <table class="wm-table" aria-label="로컬 값과 서버 값 비교">
              <thead>
                <tr><th scope="col">항목</th><th scope="col">내 입력(로컬)</th><th scope="col">서버 값</th></tr>
              </thead>
              <tbody>
                <tr v-for="r in conflictRows(s.data)" :key="r.key"><th scope="row">{{ r.label }}</th><td>{{ r.local }}</td><td>{{ r.server }}</td></tr>
              </tbody>
            </table>
          </div>
        </details>
      </li>
    </ul>
  </div>
</template>
