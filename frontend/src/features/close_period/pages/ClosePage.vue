<script setup lang="ts">
// @trace FR-AUTH-20 FR-AUTH-21 FR-WORK-09
// SCR-CLOSE-01 월마감/시즌마감 처리 (PC, DOM-19). Spec: screen design Core v1.33 SCR-CLOSE-01 + API Core v1.26 section 14 + ADR-0177 item 2 (close-status) + ADR-0178.
// Month close is farm level (YYYY-MM, ADR-0069/0070), season close is per crop cycle and only for a SETTLED cycle (ADR-0010). Both need CLOSE_PERIOD_CLOSE
// (FARM_OWNER only, ADR-0102/0178 item 4); FARM_MANAGER sees the screen to request a reopening of a closed period (SCR-CLOSE-02) but no execute button.
// The state of a month comes from GET close-status (the server's own close guard), so a closed period is shown disabled BEFORE a write is tried; a
// stale view is still caught by the server's 409 CLOSED_PERIOD, shown as the closed-period guidance with the reopen request link. Every execute sends one
// Idempotency-Key per intent (intent.ts); a lost response keeps the confirm dialog open and the same button resends with the SAME key. No physical
// delete, no preview API exists: what gets locked is described in text (the spec's "미리보기" has no endpoint, see RESULT-WO-326).
import { computed, onMounted, ref } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { closeMonth, closeSeason, getCloseStatus, getFarmType, listCycles } from '../api'
import CloseGuidance from '../components/CloseGuidance.vue'
import { describeCloseError } from '../errors'
import { reopenRequestPath } from '../guidance'
import { createIntent } from '../intent'
import { NO_CLOSE_MONTH_NOTE, NO_CLOSE_SEASON_NOTE, currentMonthKst, cycleStatusLabel, formatKst, monthActions, seasonActions, validateMonth } from '../rules'
import type { CloseStatus, CycleOption } from '../types'
import '../close_period.css'

const access = useAccessStore()
const farm = computed(() => access.activeFarmId ?? '')
const perms = computed(() => ({ close: access.can('CLOSE_PERIOD_CLOSE'), request: access.can('CLOSE_PERIOD_REOPEN_REQUEST'), reopen: access.can('CLOSE_PERIOD_REOPEN') }))

const month = ref(currentMonthKst(new Date()))
const monthError = ref('')
const status = ref<CloseStatus | null>(null)
const cycles = ref<CycleOption[]>([])
const prep = ref(false)
const loading = ref(false)
const loadError = ref('')
const message = ref('')
const banner = ref('')
const guide = ref<{ month?: string; cropCycleId?: string } | null>(null)
const busy = ref(false)
const confirm = ref<null | { kind: 'month'; month: string } | { kind: 'season'; cycle: CycleOption }>(null)
const monthIntent = createIntent()
const seasonIntent = createIntent()

const seasonClosed = computed(() => new Map((status.value?.season_closed_cycles ?? []).map((s) => [s.crop_cycle_id, s.close_period_id])))
const monthActs = computed(() =>
  monthActions(perms.value, { closed: status.value?.monthly_closed ?? false, periodId: status.value?.monthly_close_period_id ?? null }, { prep: prep.value }),
)
const rows = computed(() =>
  [...cycles.value]
    .sort((a, b) => b.crop_cycle_id.localeCompare(a.crop_cycle_id))
    .map((c) => ({ cycle: c, closedId: seasonClosed.value.get(c.crop_cycle_id) ?? null, acts: seasonActions(perms.value, c, seasonClosed.value.get(c.crop_cycle_id) ?? null, { prep: prep.value }) })),
)
const contextText = computed(() =>
  confirm.value?.kind === 'season' ? `${confirm.value.cycle.crop_cycle_id} · ${cycleStatusLabel(confirm.value.cycle.status)}` : (access.activeFarm?.farm_name ?? ''),
)
const monthRequestPath = computed(() =>
  status.value?.monthly_closed ? reopenRequestPath({ closePeriodId: status.value.monthly_close_period_id ?? undefined, month: status.value.month }) : '',
)

let token = 0
async function loadStatus(m: string) {
  const err = validateMonth(m)
  monthError.value = err
  if (err) return
  const mine = ++token
  loading.value = status.value === null
  loadError.value = ''
  try {
    const s = await getCloseStatus(farm.value, m.trim())
    if (mine === token) status.value = s
  } catch {
    if (mine === token) loadError.value = '마감 상태를 불러오지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요.'
  } finally {
    if (mine === token) loading.value = false
  }
}
async function loadCycles() {
  if (!farm.value || !access.can('CROP_CYCLE_VIEW')) return
  try {
    cycles.value = await listCycles(farm.value)
  } catch {
    cycles.value = []
  }
}
async function refresh() {
  await Promise.all([loadStatus(status.value?.month ?? month.value), loadCycles()])
}

function lookup() {
  confirm.value = null
  banner.value = ''
  guide.value = null
  message.value = ''
  void loadStatus(month.value)
}
function openMonth() {
  banner.value = ''
  guide.value = null
  confirm.value = confirm.value?.kind === 'month' ? null : { kind: 'month', month: status.value?.month ?? month.value.trim() }
}
function openSeason(c: CycleOption) {
  banner.value = ''
  guide.value = null
  confirm.value = confirm.value?.kind === 'season' && confirm.value.cycle.crop_cycle_id === c.crop_cycle_id ? null : { kind: 'season', cycle: c }
}

async function execute() {
  const c = confirm.value
  if (!c || busy.value) return
  busy.value = true
  banner.value = ''
  guide.value = null
  const intent = c.kind === 'month' ? monthIntent : seasonIntent
  const target = c.kind === 'month' ? c.month : c.cycle.crop_cycle_id
  try {
    if (c.kind === 'month') await closeMonth(farm.value, c.month, intent.keyFor(`month|${c.month}`))
    else await closeSeason(farm.value, c.cycle.crop_cycle_id, intent.keyFor(`season|${target}`))
    intent.settle('ok')
    confirm.value = null
    message.value = c.kind === 'month' ? `${c.month} 월을 마감했습니다.` : `작형 ${target} 시즌을 마감했습니다.`
    await refresh()
  } catch (e) {
    intent.settle(intent.outcomeOf(e as { status?: number }))
    const v = describeCloseError(e, ['period_year_month'])
    if (v.closed) {
      guide.value = c.kind === 'month' ? { month: c.month } : { cropCycleId: c.cycle.crop_cycle_id }
      confirm.value = null
    } else {
      banner.value = v.banner || Object.values(v.fields)[0] || ''
      if (!v.network) confirm.value = null // a definite refusal ends the dialog; a lost answer keeps it for the retry
    }
    if (v.refresh) await refresh()
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  if (!farm.value) return
  if (access.can('ACCOUNT_MANAGE')) getFarmType(farm.value).then((t) => (prep.value = t === 'FARM_STARTUP_PREP')).catch(() => undefined)
  await Promise.all([loadStatus(month.value), loadCycles()])
})
</script>

<template>
  <div v-if="farm" :key="farm" class="cl-page">
    <h1>월마감·시즌마감</h1>
    <p class="cl-lead">월 단위 또는 작형 단위(시즌)로 기간을 마감해 기록의 수정을 잠급니다. 마감된 기간은 재오픈 요청과 대표자 승인 없이는 다시 열 수 없습니다.</p>
    <p class="cl-context" aria-label="작형 맥락">{{ contextText }}</p>

    <div v-if="message" class="cl-status" role="status"><p>{{ message }}</p></div>
    <CloseGuidance v-if="guide" :month="guide.month" :crop-cycle-id="guide.cropCycleId" />
    <BaseBanner v-if="banner" tone="danger">{{ banner }}</BaseBanner>
    <BaseBanner v-if="loadError" tone="danger">
      {{ loadError }}
      <BaseButton weight="outline" @click="refresh()">다시 시도</BaseButton>
    </BaseBanner>

    <section class="cl-card" aria-label="월 마감">
      <h2>월 마감</h2>
      <form class="cl-filter" aria-label="마감 월 조회" novalidate @submit.prevent="lookup">
        <div class="form-field">
          <label class="form-label" for="cl-month">마감연월</label>
          <input
            id="cl-month"
            v-model="month"
            class="form-control"
            inputmode="numeric"
            placeholder="YYYY-MM"
            maxlength="7"
            :aria-invalid="monthError ? 'true' : undefined"
            :aria-describedby="monthError ? 'cl-month-error' : undefined"
          />
          <p v-if="monthError" id="cl-month-error" class="cl-error">{{ monthError }}</p>
        </div>
        <BaseButton type="submit">조회</BaseButton>
      </form>

      <p v-if="loading" class="cl-hint" aria-busy="true">불러오는 중입니다.</p>
      <template v-else-if="status">
        <p class="cl-state">
          {{ status.month }} 월 마감 상태:
          <span class="cl-badge" :class="status.monthly_closed ? 'cl-badge--closed' : 'cl-badge--open'">{{ status.monthly_closed ? '마감됨' : '열림' }}</span>
          <span v-if="status.monthly_closed && status.closed_at" class="cl-hint"> · 마감일시 {{ formatKst(status.closed_at) }}</span>
        </p>
        <div class="cl-actions">
          <BaseButton v-if="monthActs.execute.show" :disabled="!monthActs.execute.enabled || busy" :aria-expanded="confirm?.kind === 'month' ? 'true' : 'false'" @click="openMonth">월 마감 실행</BaseButton>
          <BaseButton v-if="monthActs.request.show && monthActs.request.enabled" weight="outline" :to="monthRequestPath">재오픈 요청</BaseButton>
          <BaseButton v-else-if="monthActs.request.show" weight="outline" disabled>재오픈 요청</BaseButton>
        </div>
        <p v-if="monthActs.execute.show && monthActs.execute.reason" class="cl-reason">{{ monthActs.execute.reason }}</p>
        <p v-if="monthActs.request.show && monthActs.request.reason" class="cl-reason">{{ monthActs.request.reason }}</p>
        <p v-if="!perms.close" class="cl-reason">{{ NO_CLOSE_MONTH_NOTE }}</p>
      </template>

      <div class="cl-lock">
        <p class="cl-hint">월 마감 시 해당 연월의 모든 작형에서 아래 기록의 등록·수정·취소가 잠깁니다(농장 단위).</p>
        <ul aria-label="마감 시 잠기는 기록">
          <li>작업일지와 자재·인력·장비 투입 기록</li>
          <li>비용 기록</li>
          <li>판매와 입금 기록</li>
          <li>판매일 기준 정산 확정·취소 기록</li>
        </ul>
      </div>

      <form v-if="confirm?.kind === 'month'" class="cl-form" aria-label="월 마감 확인" novalidate @submit.prevent="execute">
        <p>
          <strong>{{ confirm.month }}</strong> 월을 마감합니다. 마감하면 위 기록을 일반 수정으로 바꿀 수 없고, 다시 열려면 재오픈 요청과 대표자 승인이 필요합니다.
        </p>
        <div class="cl-actions cl-actions--end">
          <button type="button" class="btn btn--outline btn--neutral btn--md" @click="confirm = null">닫기</button>
          <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">마감 실행</button>
        </div>
      </form>
    </section>

    <section class="cl-card" aria-label="시즌 마감">
      <h2>시즌 마감</h2>
      <p class="cl-hint">시즌 마감은 작형 단위입니다. 정산완료(SETTLED) 상태의 작형만 마감할 수 있고, 마감하면 작형 상태가 '종료'가 되며 연결된 모든 기록이 잠깁니다.</p>
      <p v-if="!perms.close" class="cl-reason">{{ NO_CLOSE_SEASON_NOTE }}</p>
      <p v-if="rows.length === 0" class="cl-empty">마감할 작형이 없습니다.</p>
      <table v-else class="cl-table" aria-label="작형 목록">
        <thead>
          <tr>
            <th scope="col">작형</th>
            <th scope="col">상태</th>
            <th scope="col">시즌 마감</th>
            <th scope="col">동작</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in rows" :key="r.cycle.crop_cycle_id">
            <td data-label="작형">{{ r.cycle.crop_cycle_id }}</td>
            <td data-label="상태">{{ cycleStatusLabel(r.cycle.status) }}</td>
            <td data-label="시즌 마감"><span v-if="r.closedId" class="cl-badge cl-badge--closed">시즌 마감됨</span><span v-else>-</span></td>
            <td data-label="동작">
              <div class="cl-actions">
                <BaseButton
                  v-if="r.acts.execute.show"
                  size="sm"
                  :disabled="!r.acts.execute.enabled || busy"
                  :aria-expanded="confirm?.kind === 'season' && confirm.cycle.crop_cycle_id === r.cycle.crop_cycle_id ? 'true' : 'false'"
                  @click="openSeason(r.cycle)"
                >시즌 마감</BaseButton>
                <BaseButton v-if="r.acts.request.show && r.acts.request.enabled" size="sm" weight="outline" :to="reopenRequestPath({ closePeriodId: r.closedId ?? undefined, cropCycleId: r.cycle.crop_cycle_id })">재오픈 요청</BaseButton>
              </div>
              <span v-if="r.acts.execute.show && r.acts.execute.reason" class="cl-reason">{{ r.acts.execute.reason }}</span>
              <span v-else-if="r.acts.request.show && r.acts.request.reason" class="cl-reason">{{ r.acts.request.reason }}</span>
            </td>
          </tr>
        </tbody>
      </table>

      <form v-if="confirm?.kind === 'season'" class="cl-form" aria-label="시즌 마감 확인" novalidate @submit.prevent="execute">
        <p>다음 작형의 시즌을 마감합니다. 마감하면 이 작형의 모든 기록이 잠기고 작형 상태가 종료로 바뀝니다. 다시 열려면 재오픈 요청과 대표자 승인이 필요합니다.</p>
        <dl class="cl-dl">
          <dt>작형</dt>
          <dd>{{ confirm.cycle.crop_cycle_id }}</dd>
          <dt>상태</dt>
          <dd>{{ cycleStatusLabel(confirm.cycle.status) }}</dd>
        </dl>
        <div class="cl-actions cl-actions--end">
          <button type="button" class="btn btn--outline btn--neutral btn--md" @click="confirm = null">닫기</button>
          <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">마감 실행</button>
        </div>
      </form>
    </section>
  </div>
</template>
