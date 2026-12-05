<script setup lang="ts">
// @trace FR-PLAN-03 FR-PLAN-04 FR-PLAN-06 FR-WORK-01 FR-AUTH-04
// SCR-HOME-M-01 모바일 홈/오늘 할 일 (mobile, route /m/home, PD-35). Spec: screen design Core v1.33 + API Core v1.26 section 4.
// One column of cards. Primary action of a card: 작업 완료 기록 -> the mobile work-log entry with the plan preselected
// (/m/work/new?plan_id=, owned by WO-223 — only the link is built here). Fixed bottom action: 계획 없이 작업 기록 (/m/work/new).
// No money/profit element exists (FR-AUTH-04): not requested, not rendered. Offline: the last received plans stay on screen with
// a note, nothing is lost, 다시 불러오기 retries. MVP-Extended quick inputs link to their mobile screens by create permission (WO-428), else visible but disabled.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import OutboxBadge from '@/features/work_log_mobile/components/OutboxBadge.vue'
import KpiCards from '@/features/work_plan/components/KpiCards.vue'
import { describeError } from '@/features/work_plan/errors'
import { isOpen, statusLabel, todayKst, quantityText } from '@/features/work_plan/rules'
import type { KpiRecord, OverdueRecord, PlanRecord } from '@/features/work_plan/types'
import { isApiError } from '@/api'
import { useAccessStore } from '@/shell/access'
import { getKpi, listCycles, listOverdue, listTodayPlans } from '../api'
import { cacheKey, readSnapshot, receivedText, writeSnapshot } from '../cache'
import '../home.css'

/** An answer of the server (4xx/5xx). Status 0 / a thrown error is a dead network (ApiError NETWORK_ERROR). */
const isServerAnswer = (e: unknown): boolean => isApiError(e) && e.status !== 0

const access = useAccessStore()
const today = todayKst()
const todayPlans = ref<PlanRecord[]>([])
const overdue = ref<OverdueRecord[]>([])
const kpis = ref<KpiRecord[]>([])
const receivedAt = ref('')
const loading = ref(false)
const offline = ref(false)
const errorText = ref('')
const opened = ref<string | null>(null)

const farmId = computed(() => access.activeFarmId)
const userId = computed(() => access.me?.user.app_user_id ?? '')
const canLog = computed(() => access.can('WORK_LOG_CREATE'))
const key = computed(() => (farmId.value && userId.value ? cacheKey(farmId.value, userId.value, today) : ''))
const hasData = computed(() => receivedAt.value !== '')

// SCR-WORK-M-01 route convention (PD-35): ?plan_id= preselects the plan; without it the entry is a work without plan.
const logLink = (planId: string) => `/m/work/new?plan_id=${planId}`

function applySnapshot(k: string): boolean {
  const s = readSnapshot(k)
  if (!s) return false
  todayPlans.value = s.today
  overdue.value = s.overdue
  kpis.value = s.kpis
  receivedAt.value = s.receivedAt
  return true
}

/** KPI cycles: the cycles of the plans on screen, else the first running cycles the user can see (max 3). */
async function kpiCycles(cycleIds: string[], farm: string): Promise<string[]> {
  if (cycleIds.length > 0) return cycleIds.slice(0, 3)
  if (!access.can('CROP_CYCLE_VIEW')) return []
  try {
    return (await listCycles(farm)).filter((c) => c.status === 'PLANNED' || c.status === 'IN_PROGRESS').map((c) => c.crop_cycle_id).slice(0, 3)
  } catch {
    return []
  }
}

let token = 0
async function load() {
  const farm = farmId.value
  const user = userId.value
  if (!farm || !user) return
  const mine = ++token
  loading.value = true
  errorText.value = ''
  const [plans, late] = await Promise.allSettled([listTodayPlans(farm, today, user), listOverdue(farm)])
  if (mine !== token) return
  const failed = [plans, late].find((r) => r.status === 'rejected')
  if (failed && failed.status === 'rejected') {
    // Keep what is on screen (nothing is lost). A dead network is "offline"; a server answer is shown as the standard error.
    if (isServerAnswer(failed.reason)) {
      offline.value = false
      errorText.value = describeError(failed.reason, []).banner
    } else {
      offline.value = true
    }
    loading.value = false
    return
  }
  const nextToday = (plans as PromiseFulfilledResult<PlanRecord[]>).value
  const nextOverdue = (late as PromiseFulfilledResult<OverdueRecord[]>).value
  const ids = [...new Set([...nextToday.map((p) => p.crop_cycle_id), ...nextOverdue.map((p) => p.crop_cycle_id)])]
  let nextKpis = kpis.value
  try {
    const cycleIds = await kpiCycles(ids, farm)
    nextKpis = await Promise.all(cycleIds.map((c) => getKpi(c, farm)))
  } catch (e) {
    if (!isServerAnswer(e)) {
      offline.value = true
      loading.value = false
      return
    }
    nextKpis = [] // the plans are fine; a KPI the server refuses is simply not shown
  }
  if (mine !== token) return
  todayPlans.value = nextToday
  overdue.value = nextOverdue
  kpis.value = nextKpis
  receivedAt.value = new Date().toISOString()
  offline.value = false
  writeSnapshot(key.value, { today: nextToday, overdue: nextOverdue, kpis: nextKpis, receivedAt: receivedAt.value })
  loading.value = false
}

function onOnline() {
  void load()
}
function onOffline() {
  if (hasData.value) offline.value = true
}
onMounted(() => {
  window.addEventListener('online', onOnline)
  window.addEventListener('offline', onOffline)
})
onBeforeUnmount(() => {
  window.removeEventListener('online', onOnline)
  window.removeEventListener('offline', onOffline)
})
watch(
  key,
  (k) => {
    if (!k) return
    applySnapshot(k)
    void load()
  },
  { immediate: true },
)

const sortedToday = computed(() => [...todayPlans.value].sort((a, b) => Number(!isOpen(a.status)) - Number(!isOpen(b.status))))
const toggle = (id: string) => (opened.value = opened.value === id ? null : id)
// WO-428: the MVP-Extended quick inputs (+기록) open their mobile screens when the user holds the create permission of that screen (SCR-GROW-M-01,
// SCR-PEST-M-01, SCR-DISASTER-M-01, SCR-STORE-M-01 폐기 등록); without it the entry stays visible but disabled with the reason (ADR-0057/0061).
const QUICK_INPUTS = [
  { label: '생육 기록', to: '/m/growth/new', permission: 'GROWTH_CREATE' },
  { label: '병해충 기록', to: '/m/pest/new', permission: 'PEST_DISEASE_CREATE' },
  { label: '재해 기록', to: '/m/disaster/new', permission: 'DISASTER_CREATE' },
  { label: '폐기 기록', to: '/m/storage/disposal/new', permission: 'STORAGE_CREATE' },
]
</script>

<template>
  <div class="hm-page">
    <header class="hm-head">
      <div>
        <h1>오늘 할 일</h1>
        <p v-if="access.activeFarm" class="hm-sub">{{ access.activeFarm.farm_name }}</p>
        <p class="hm-sub">{{ today }}</p>
      </div>
      <div style="display: flex; flex-wrap: wrap; gap: var(--space-2)"><!-- WO-227: 알림 아이콘 -> SCR-NOTIF-01 (spec: Secondary Action) -->
        <RouterLink class="hm-btn hm-btn--outline" to="/notifications">알림</RouterLink>
        <button type="button" class="hm-btn hm-btn--outline" :disabled="loading" :aria-busy="loading ? 'true' : undefined" @click="load()">다시 불러오기</button>
      </div>
    </header>

    <OutboxBadge />
    <p v-if="offline" class="hm-offline" role="status">
      네트워크에 연결되지 않아 마지막으로 받은 계획을 보여 줍니다<template v-if="receivedAt"> ({{ receivedText(receivedAt) }} 기준)</template>. 연결되면 다시 불러오세요.
    </p>
    <BaseBanner v-if="errorText" tone="danger">{{ errorText }}</BaseBanner>

    <section class="hm-section" aria-label="오늘 예정된 작업">
      <h2>오늘 예정된 작업</h2>
      <p v-if="loading && !hasData" class="hm-empty" aria-busy="true">불러오는 중입니다.</p>
      <p v-else-if="hasData && sortedToday.length === 0" class="hm-empty">오늘 예정된 작업이 없습니다.</p>
      <article v-for="p in sortedToday" :key="p.work_plan_id" class="hm-card" :class="{ 'is-done': p.status === 'COMPLETED' }" :aria-labelledby="`hm-t-${p.work_plan_id}`">
        <div class="hm-card__top">
          <h3 :id="`hm-t-${p.work_plan_id}`">{{ p.work_name ?? p.work_code }}</h3>
          <span class="hm-badge" :class="{ 'hm-badge--warn': p.status === 'DELAYED', 'hm-badge--done': p.status === 'COMPLETED' }">
            <span v-if="p.status === 'COMPLETED'" aria-hidden="true">✓ </span>{{ statusLabel(p.status) }}
          </span>
        </div>
        <p class="hm-meta">목표 {{ quantityText(p) }}</p>
        <template v-if="canLog">
          <RouterLink v-if="isOpen(p.status)" class="hm-btn hm-btn--primary" :to="logLink(p.work_plan_id)">작업 완료 기록</RouterLink>
          <button v-else type="button" class="hm-btn hm-btn--primary" disabled :title="p.status === 'COMPLETED' ? '완료됨' : '기록할 수 없는 상태입니다'">작업 완료 기록</button>
        </template>
        <button type="button" class="hm-btn hm-btn--text" :aria-expanded="opened === p.work_plan_id ? 'true' : 'false'" @click="toggle(p.work_plan_id)">
          {{ opened === p.work_plan_id ? '상세 닫기' : '상세 보기' }}
        </button>
        <dl v-if="opened === p.work_plan_id" class="hm-dl">
          <dt>작형</dt>
          <dd>{{ p.crop_cycle_id }}</dd>
          <dt>예정일</dt>
          <dd>{{ p.planned_date }}</dd>
          <dt>목표작업량</dt>
          <dd>{{ quantityText(p) }}</dd>
        </dl>
      </article>
    </section>

    <section v-if="overdue.length > 0" class="hm-section" aria-label="지연된 작업">
      <h2>지연된 작업</h2>
      <article v-for="p in overdue" :key="p.work_plan_id" class="hm-card hm-card--late" :aria-labelledby="`hm-o-${p.work_plan_id}`">
        <div class="hm-card__top">
          <h3 :id="`hm-o-${p.work_plan_id}`">{{ p.work_name ?? p.work_code }}</h3>
          <span class="hm-badge hm-badge--warn">지연</span>
        </div>
        <p class="hm-meta">예정일 {{ p.planned_date }} · {{ p.overdue_days }}일 지연</p>
        <RouterLink v-if="canLog" class="hm-btn hm-btn--primary" :to="logLink(p.work_plan_id)">작업 완료 기록</RouterLink>
      </article>
    </section>

    <KpiCards v-if="kpis.length > 0" label="내 계획 이행 현황" :kpi="kpis[0]" />
    <section v-for="k in kpis.slice(1)" :key="k.crop_cycle_id" class="hm-kpi-extra" aria-label="다른 작형 이행 현황">
      <h3>{{ k.crop_cycle_id }}</h3>
      <KpiCards label="작형별 이행 현황" :kpi="k" />
    </section>

    <section class="hm-section hm-ext" aria-label="MVP-Extended 기능">
      <h2>MVP-Extended 기능 · +기록</h2>
      <p class="hm-meta">생육·병해충·재해·폐기를 바로 기록합니다. 권한이 없는 항목은 비활성으로 표시됩니다.</p>
      <div class="hm-ext__buttons">
        <template v-for="q in QUICK_INPUTS" :key="q.label">
          <RouterLink v-if="access.can(q.permission)" class="hm-btn hm-btn--outline" :to="q.to">{{ q.label }}</RouterLink>
          <button v-else type="button" class="hm-btn hm-btn--outline" disabled title="이 기록을 만들 권한이 없습니다">{{ q.label }}</button>
        </template>
      </div>
    </section>

    <nav v-if="canLog" class="hm-bottom" aria-label="작업 기록">
      <RouterLink class="hm-btn hm-btn--primary hm-btn--wide" to="/m/work/new">계획 없이 작업 기록</RouterLink>
    </nav>
  </div>
</template>
