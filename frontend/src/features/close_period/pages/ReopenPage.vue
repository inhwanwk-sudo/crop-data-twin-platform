<script setup lang="ts">
// @trace FR-AUTH-22 FR-WORK-09
// SCR-CLOSE-02 마감 재오픈 요청/승인 (PC, DOM-19). Spec: screen design Core v1.33 SCR-CLOSE-02 (v1.14/v1.15/v1.27 notes) + API Core v1.26 section 14 + ADR-0178.
// Left: the waiting requests (GET /close-periods/reopen-requests?status=REQUESTED); right detail panel (ADR-0115) holds the approval. Header button:
// 재오픈 요청 작성 (CLOSE_PERIOD_REOPEN_REQUEST: FARM_MANAGER, FARM_OWNER). Approval (CLOSE_PERIOD_REOPEN: FARM_OWNER, SYS_ADMIN) needs a reason and
// a request raised by somebody else (ADR-0102): the button is visible but disabled with the reason for the requester. There is NO reject and NO cancel
// of a request (decision 2026-09-30). The target period of a request is decided at the entry point (SCR-CLOSE-01 link, or the closed-period guidance of
// another screen) and is read-only here; opened without a target the form lets the user pick and confirm one. Money/approval writes carry one
// Idempotency-Key per intent (intent.ts). SYS_ADMIN holds no request permission, so the list API (request permission, RESULT-WO-310 5-7) is not called
// for it: a notice explains that.
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { approveReopen, getCloseStatus, getFarmType, listCycles, listReopenRequests, requestReopen } from '../api'
import { describeCloseError } from '../errors'
import { createIntent } from '../intent'
import { NO_APPROVE_NOTE, NO_LIST_NOTE, approveAction, currentMonthKst, formatKst, periodLabel, validateMonth, validateReason } from '../rules'
import type { CloseType, CycleOption, ReopenList, ReopenRequest } from '../types'
import '../close_period.css'

const access = useAccessStore()
const route = useRoute()
const farm = computed(() => access.activeFarmId ?? '')
const perms = computed(() => ({ close: access.can('CLOSE_PERIOD_CLOSE'), request: access.can('CLOSE_PERIOD_REOPEN_REQUEST'), reopen: access.can('CLOSE_PERIOD_REOPEN') }))
const meId = computed(() => access.me?.user.app_user_id ?? '')

const view = ref<ReopenList | null>(null)
const loading = ref(false)
const loadError = ref('')
const selectedId = ref<string | null>(null)
const message = ref('')
const banner = ref('')
const prep = ref(false)
const busy = ref(false)
const panelRef = ref<HTMLElement | null>(null)

const selected = computed<ReopenRequest | null>(() => view.value?.items.find((r) => r.close_period_id === selectedId.value) ?? null)
const approve = computed(() => (selected.value ? approveAction(perms.value, selected.value, meId.value, { prep: prep.value }) : null))
const targetOf = (r: ReopenRequest) => (r.close_type === 'SEASON_CLOSE' ? (r.crop_cycle_id ?? '') : (r.period_year_month ?? ''))

// ---- list ---------------------------------------------------------------------------------------------------------------------------------
let token = 0
async function load() {
  if (!perms.value.request || !farm.value) return
  const mine = ++token
  loading.value = view.value === null
  loadError.value = ''
  try {
    const v = await listReopenRequests(farm.value)
    if (mine !== token) return
    view.value = v
    if (selectedId.value && !v.items.some((r) => r.close_period_id === selectedId.value)) selectedId.value = null
  } catch {
    if (mine === token) loadError.value = '재오픈 요청 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요.'
  } finally {
    if (mine === token) loading.value = false
  }
}
async function select(r: ReopenRequest) {
  selectedId.value = r.close_period_id
  approveReason.value = ''
  approveError.value = ''
  banner.value = ''
  await Promise.resolve()
  panelRef.value?.querySelector<HTMLElement>('[data-panel-heading]')?.focus()
}

// ---- approval (right detail panel) -------------------------------------------------------------------------------------------------------------
const approveReason = ref('')
const approveError = ref('')
const approveIntent = createIntent()
async function submitApprove() {
  const r = selected.value
  if (!r || busy.value) return
  approveError.value = validateReason(approveReason.value, '승인 사유')
  if (approveError.value) return
  busy.value = true
  banner.value = ''
  const reason = approveReason.value.trim()
  try {
    await approveReopen(farm.value, r.close_period_id, reason, approveIntent.keyFor(`${r.close_period_id}|${reason}`))
    approveIntent.settle('ok')
    message.value = '재오픈을 승인했습니다. 해당 기간의 기록을 정정할 수 있습니다.'
    approvedLink.value = true
    selectedId.value = null
    approveReason.value = ''
    await load()
  } catch (e) {
    approveIntent.settle(approveIntent.outcomeOf(e as { status?: number }))
    const v = describeCloseError(e, ['reason'])
    if (v.fields.reason) approveError.value = v.fields.reason
    banner.value = v.banner
    if (v.refresh) await load()
  } finally {
    busy.value = false
  }
}
const approvedLink = ref(false)

// ---- request form (list header) ------------------------------------------------------------------------------------------------------------------
interface Target {
  closePeriodId: string
  label: string
}
const formOpen = ref(false)
const target = ref<Target | null>(null)
const pick = reactive({ type: 'MONTHLY_CLOSE' as CloseType, month: currentMonthKst(new Date()), cycle: '' })
const closedCycles = ref<CycleOption[]>([])
const requestReason = ref('')
const requestError = ref('')
const targetError = ref('')
const requestIntent = createIntent()
const fromEntry = ref(false)

const NOT_CLOSED = '마감되지 않은 기간입니다. 재오픈 요청은 마감된 기간에만 할 수 있습니다.'

async function resolveMonth(m: string): Promise<Target | null> {
  const s = await getCloseStatus(farm.value, m)
  return s.monthly_closed && s.monthly_close_period_id ? { closePeriodId: s.monthly_close_period_id, label: periodLabel({ close_type: 'MONTHLY_CLOSE', period_year_month: m, crop_cycle_id: null }) } : null
}
async function resolveSeason(cycle: string): Promise<Target | null> {
  const s = await getCloseStatus(farm.value, currentMonthKst(new Date()))
  const hit = s.season_closed_cycles.find((c) => c.crop_cycle_id === cycle)
  return hit ? { closePeriodId: hit.close_period_id, label: periodLabel({ close_type: 'SEASON_CLOSE', period_year_month: null, crop_cycle_id: cycle }) } : null
}
async function confirmTarget() {
  targetError.value = ''
  target.value = null
  try {
    if (pick.type === 'MONTHLY_CLOSE') {
      const err = validateMonth(pick.month)
      if (err) {
        targetError.value = err
        return
      }
      target.value = await resolveMonth(pick.month.trim())
    } else {
      if (!pick.cycle) {
        targetError.value = '대상 작형을 선택해 주세요.'
        return
      }
      target.value = await resolveSeason(pick.cycle)
    }
    if (!target.value) targetError.value = NOT_CLOSED
  } catch {
    targetError.value = '마감 상태를 불러오지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요.'
  }
}
async function openForm() {
  if (formOpen.value) {
    formOpen.value = false
    return
  }
  banner.value = ''
  requestError.value = ''
  formOpen.value = true
  if (!target.value && closedCycles.value.length === 0 && access.can('CROP_CYCLE_VIEW')) {
    try {
      closedCycles.value = (await listCycles(farm.value)).filter((c) => c.status === 'CLOSED')
    } catch {
      closedCycles.value = []
    }
  }
}
function resetForm() {
  formOpen.value = false
  target.value = null
  fromEntry.value = false
  requestReason.value = ''
  requestError.value = ''
  targetError.value = ''
  pick.cycle = ''
}
async function submitRequest() {
  if (busy.value || !target.value) return
  requestError.value = validateReason(requestReason.value, '재오픈 사유')
  if (requestError.value) return
  busy.value = true
  banner.value = ''
  const reason = requestReason.value.trim()
  const t = target.value
  try {
    await requestReopen(farm.value, t.closePeriodId, reason, requestIntent.keyFor(`${t.closePeriodId}|${reason}`))
    requestIntent.settle('ok')
    message.value = '재오픈 요청을 등록했습니다. 대표자의 승인을 기다립니다.'
    approvedLink.value = false
    resetForm()
    await load()
  } catch (e) {
    requestIntent.settle(requestIntent.outcomeOf(e as { status?: number }))
    const v = describeCloseError(e, ['reason'])
    if (v.fields.reason) requestError.value = v.fields.reason
    banner.value = v.banner
    if (v.refresh) await load()
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  if (!farm.value) return
  if (access.can('ACCOUNT_MANAGE')) getFarmType(farm.value).then((t) => (prep.value = t === 'FARM_STARTUP_PREP')).catch(() => undefined)
  const q = route.query
  const qPeriod = typeof q.close_period_id === 'string' ? q.close_period_id : ''
  const qMonth = typeof q.month === 'string' ? q.month : ''
  const qCycle = typeof q.crop_cycle_id === 'string' ? q.crop_cycle_id : ''
  const loaded = load()
  if (perms.value.request && (qPeriod || qMonth || qCycle)) {
    fromEntry.value = true
    formOpen.value = true
    const label = qCycle ? periodLabel({ close_type: 'SEASON_CLOSE', period_year_month: null, crop_cycle_id: qCycle }) : periodLabel({ close_type: 'MONTHLY_CLOSE', period_year_month: qMonth, crop_cycle_id: null })
    if (qPeriod) target.value = { closePeriodId: qPeriod, label: qCycle || qMonth ? label : '선택한 마감 기간' }
    else {
      try {
        target.value = qCycle ? await resolveSeason(qCycle) : validateMonth(qMonth) ? null : await resolveMonth(qMonth)
      } catch {
        target.value = null
      }
      if (!target.value) targetError.value = NOT_CLOSED
    }
  }
  await loaded
})
</script>

<template>
  <div v-if="farm" :key="farm" class="cl-page">
    <h1>마감 재오픈 요청·승인</h1>
    <p class="cl-lead">마감된 기간은 사유를 적어 재오픈을 요청하고, 요청자와 다른 대표자(또는 시스템 관리자)가 승인해야 다시 열립니다. 요청은 반려하거나 취소하지 않습니다.</p>
    <p class="cl-context" aria-label="작형 맥락">{{ selected?.close_type === 'SEASON_CLOSE' ? selected.crop_cycle_id : (access.activeFarm?.farm_name ?? '') }}</p>

    <div v-if="message" class="cl-status" role="status">
      <p>
        {{ message }}
        <RouterLink v-if="approvedLink && access.can('WORK_PLAN_UPDATE')" to="/work-logs">작업일지 정정 화면으로 이동</RouterLink>
      </p>
    </div>
    <BaseBanner v-if="banner" tone="danger">{{ banner }}</BaseBanner>
    <BaseBanner v-if="loadError" tone="danger">
      {{ loadError }}
      <BaseButton weight="outline" @click="load()">다시 시도</BaseButton>
    </BaseBanner>
    <p v-if="!perms.request" class="cl-reason">{{ NO_LIST_NOTE }}</p>

    <div class="cl-split">
      <div class="cl-main">
        <div v-if="perms.request" class="cl-actions">
          <BaseButton :aria-expanded="formOpen ? 'true' : 'false'" @click="openForm">재오픈 요청 작성</BaseButton>
        </div>

        <form v-if="formOpen && perms.request" class="cl-form" aria-label="재오픈 요청 작성" novalidate @submit.prevent="submitRequest">
          <template v-if="target">
            <dl class="cl-dl">
              <dt>대상 기간</dt>
              <dd>{{ target.label }}</dd>
            </dl>
            <p v-if="fromEntry" class="cl-hint">대상 기간은 마감 화면에서 정해져 이 화면에서는 바꿀 수 없습니다.</p>
          </template>
          <template v-else>
            <div class="cl-row2">
              <div class="form-field">
                <label class="form-label" for="cl-type">마감 유형</label>
                <select id="cl-type" v-model="pick.type" class="form-control">
                  <option value="MONTHLY_CLOSE">월 마감</option>
                  <option value="SEASON_CLOSE">시즌 마감</option>
                </select>
              </div>
              <div v-if="pick.type === 'MONTHLY_CLOSE'" class="form-field">
                <label class="form-label" for="cl-pick-month">대상 연월</label>
                <input id="cl-pick-month" v-model="pick.month" class="form-control" inputmode="numeric" placeholder="YYYY-MM" maxlength="7" />
              </div>
              <div v-else class="form-field">
                <label class="form-label" for="cl-pick-cycle">대상 작형</label>
                <select id="cl-pick-cycle" v-model="pick.cycle" class="form-control">
                  <option value="">작형을 선택하세요</option>
                  <option v-for="c in closedCycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
                </select>
              </div>
            </div>
            <div class="cl-actions">
              <BaseButton weight="outline" @click="confirmTarget">대상 확인</BaseButton>
            </div>
          </template>
          <p v-if="targetError" class="cl-error">{{ targetError }}</p>
          <template v-if="target">
            <div class="form-field">
              <label class="form-label" for="cl-req-reason">재오픈 사유</label>
              <textarea
                id="cl-req-reason"
                v-model="requestReason"
                class="form-control"
                rows="3"
                maxlength="500"
                :aria-invalid="requestError ? 'true' : undefined"
                :aria-describedby="requestError ? 'cl-req-error' : undefined"
              />
              <p v-if="requestError" id="cl-req-error" class="cl-error">{{ requestError }}</p>
            </div>
            <p v-if="prep" class="cl-reason">준비 계정에서는 마감을 처리할 수 없습니다. 정식 계정으로 전환한 뒤 이용해 주세요.</p>
            <div class="cl-actions cl-actions--end">
              <button type="button" class="btn btn--outline btn--neutral btn--md" @click="resetForm">닫기</button>
              <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="busy || prep" :aria-busy="busy ? 'true' : undefined">요청 등록</button>
            </div>
          </template>
        </form>

        <section v-if="perms.request" class="cl-list" aria-label="재오픈 요청 목록">
          <p v-if="loading" class="cl-empty" aria-busy="true">불러오는 중입니다.</p>
          <p v-else-if="view && view.items.length === 0 && !loadError" class="cl-empty">승인 대기 중인 재오픈 요청이 없습니다.</p>
          <table v-else-if="view && view.items.length > 0" class="cl-table">
            <thead>
              <tr>
                <th scope="col">대상 기간</th>
                <th scope="col">마감 유형</th>
                <th scope="col">요청일시</th>
                <th scope="col">요청 사유</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in view.items" :key="r.close_period_id" :class="{ 'is-selected': r.close_period_id === selectedId }">
                <td data-label="대상 기간">
                  <button type="button" class="cl-link" :aria-current="r.close_period_id === selectedId ? 'true' : undefined" @click="select(r)">{{ targetOf(r) }}</button>
                </td>
                <td data-label="마감 유형">{{ r.close_type === 'SEASON_CLOSE' ? '시즌 마감' : '월 마감' }}</td>
                <td data-label="요청일시">{{ formatKst(r.requested_at) }}</td>
                <td data-label="요청 사유">{{ r.request_reason }}</td>
              </tr>
            </tbody>
          </table>
        </section>
      </div>

      <div v-if="selected" ref="panelRef">
        <section class="cl-panel" aria-label="재오픈 요청 상세">
          <h2 tabindex="-1" data-panel-heading>{{ periodLabel(selected) }}</h2>
          <dl class="cl-dl">
            <dt>대상 기간</dt>
            <dd>{{ targetOf(selected) }}</dd>
            <dt>마감일시</dt>
            <dd>{{ formatKst(selected.closed_at) }}</dd>
            <dt>요청자</dt>
            <dd>{{ selected.requested_by === meId ? '본인' : '다른 사용자' }}</dd>
            <dt>요청일시</dt>
            <dd>{{ formatKst(selected.requested_at) }}</dd>
            <dt>요청 사유</dt>
            <dd>{{ selected.request_reason }}</dd>
          </dl>

          <template v-if="approve && approve.show">
            <form class="cl-form" aria-label="재오픈 승인" novalidate @submit.prevent="submitApprove">
              <div class="form-field">
                <label class="form-label" for="cl-approve-reason">승인 사유</label>
                <textarea
                  id="cl-approve-reason"
                  v-model="approveReason"
                  class="form-control"
                  rows="3"
                  maxlength="500"
                  :aria-invalid="approveError ? 'true' : undefined"
                  :aria-describedby="approveError ? 'cl-approve-error' : undefined"
                />
                <p v-if="approveError" id="cl-approve-error" class="cl-error">{{ approveError }}</p>
              </div>
              <div class="cl-actions">
                <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="!approve.enabled || busy" :aria-busy="busy ? 'true' : undefined">재오픈 승인</button>
              </div>
              <p v-if="approve.reason" class="cl-reason">{{ approve.reason }}</p>
            </form>
          </template>
          <p v-else class="cl-reason">{{ NO_APPROVE_NOTE }}</p>
        </section>
      </div>
    </div>
  </div>
</template>
