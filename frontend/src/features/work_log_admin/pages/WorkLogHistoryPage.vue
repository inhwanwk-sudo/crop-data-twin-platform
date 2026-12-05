<script setup lang="ts">
// @trace FR-WORK-07 FR-WORK-08
// SCR-WORK-02 작업일지 정정이력 (PC, DOM-05). Spec: screen design Core v1.33 + API Core v1.26 (GET /work-logs/{id}/history, GET /work-logs/{id}).
// Read only: changed field, before, after, who, when, reason (ADR-0045/0054); the crop-cycle context header is always shown (ADR-0062);
// no history = '정정 이력이 없습니다'; a failed read = a message with a retry button (never an empty list). Reached from SCR-WORK-01.
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { assigneeText, loadAssignments, nameBook } from '@/features/work_plan/lookups'
import type { Candidate } from '@/features/work_plan/types'
import { getLog, listCycles, listHistory } from '../api'
import { loadMessage } from '../errors'
import { fieldLabel, formatDateTime } from '../rules'
import type { HistoryRecord, WorkLog } from '../types'
import '../work_log_admin.css'

const access = useAccessStore()
const route = useRoute()
const workLogId = computed(() => String(route.params.workLogId ?? ''))

const log = ref<WorkLog | null>(null)
const items = ref<HistoryRecord[]>([])
const assignments = ref<Candidate[]>([])
const loading = ref(true)
const error = ref('')
const openIds = ref<Set<string>>(new Set())

const meId = computed(() => access.me?.user.app_user_id ?? null)
const book = computed(() => nameBook(assignments.value))
function nameOf(id: string | null): string {
  if (!id) return '수정자 미상'
  if (id === meId.value) return access.displayName || '나'
  return book.value.has(id) ? assigneeText(book.value, id) : '수정자(이름 확인 불가)'
}
const shown = (v: string | null) => (v === null || v === '' ? '(없음)' : v)
const isOpen = (id: string) => openIds.value.has(id)
function toggle(id: string) {
  const next = new Set(openIds.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  openIds.value = next
}
const backLink = computed(() => `/work-logs?log=${encodeURIComponent(workLogId.value)}`)

let token = 0
async function load() {
  const farm = access.activeFarmId
  const id = workLogId.value
  if (!farm || !id) return
  const mine = ++token
  loading.value = true
  error.value = ''
  try {
    const [l, h] = await Promise.all([getLog(id, farm), listHistory(id, farm)])
    if (mine !== token) return
    log.value = l
    items.value = h
    if (access.can('CROP_CYCLE_VIEW') && access.can('FIELD_ASSIGN')) {
      try {
        const cycles = await listCycles(farm)
        const withField = cycles.filter((c) => c.field_id).map((c) => ({ crop_cycle_id: c.crop_cycle_id, field_id: c.field_id as string, status: c.status }))
        const more = await loadAssignments(withField, [l.crop_cycle_id])
        if (mine === token) assignments.value = more
      } catch {
        /* names stay "이름 확인 불가" */
      }
    }
  } catch (e) {
    if (mine === token) error.value = loadMessage(e, '정정 이력')
  } finally {
    if (mine === token) loading.value = false
  }
}
watch([() => access.activeFarmId, workLogId], () => void load(), { immediate: true })
</script>

<template>
  <div class="wl-page wl-history">
    <h1>작업일지 정정이력</h1>
    <p class="wl-lead">작업일지의 수정 전·후 값, 수정자, 수정 일시, 수정 사유를 읽기 전용으로 확인합니다.</p>
    <p v-if="log" class="wl-context">작형: {{ log.crop_cycle_id }} · 작업: {{ log.work_name ?? log.work_code ?? '작업' }} · 작업일 {{ log.log_date }}</p>
    <div class="wl-actions">
      <BaseButton weight="outline" :to="backLink">작업일지로 돌아가기</BaseButton>
    </div>

    <BaseBanner v-if="error" tone="danger">
      {{ error }}
      <button type="button" class="btn btn--outline btn--neutral btn--sm" @click="load">다시 시도</button>
    </BaseBanner>
    <p v-else-if="loading" class="wl-empty" aria-busy="true">이력을 불러오는 중입니다.</p>
    <p v-else-if="items.length === 0" class="wl-empty">정정 이력이 없습니다.</p>
    <ol v-else class="wl-timeline" aria-label="정정 이력">
      <li v-for="h in items" :key="h.history_id">
        <button type="button" class="wl-timeline__toggle" :aria-expanded="isOpen(h.history_id) ? 'true' : 'false'" @click="toggle(h.history_id)">
          <strong>{{ fieldLabel(h.changed_field) }}</strong>
          <span>{{ formatDateTime(h.changed_at) }}</span>
          <span>{{ nameOf(h.changed_by) }}</span>
          <span class="wl-hint">{{ isOpen(h.history_id) ? '접기' : '펼치기' }}</span>
        </button>
        <dl v-if="isOpen(h.history_id)" class="wl-dl wl-timeline__body">
          <dt>변경 전</dt>
          <dd>{{ shown(h.before_value) }}</dd>
          <dt>변경 후</dt>
          <dd>{{ shown(h.after_value) }}</dd>
          <dt>수정자</dt>
          <dd>{{ nameOf(h.changed_by) }}</dd>
          <dt>수정 일시</dt>
          <dd>{{ formatDateTime(h.changed_at) }}</dd>
          <dt>수정 사유</dt>
          <dd>{{ h.change_reason }}</dd>
        </dl>
      </li>
    </ol>
  </div>
</template>
