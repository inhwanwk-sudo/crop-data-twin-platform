<script setup lang="ts">
// @trace FR-HARV-02 FR-HARV-03 FR-HARV-04 FR-HARV-05 FR-AUTH-04 FR-AUTH-25
// SCR-HARV-01 수확 현황 조회 (PC, /harvest). Spec: screen design Core v1.33 + API Core v1.26 section 11. List (newest first) left, detail panel right (stacked on
// narrow screens). Reading = HARVEST_VIEW; adding (goes to the mobile input screen), correcting and cancelling = HARVEST_CREATE; no permission = hidden.
// Online only (ADR-0065). Correction and cancel need a reason; the cancel button is named '수확 취소' (never delete). A cancelled record stays visible, grey and
// marked, out of the totals, until the next read (the server leaves it out). Sold / closed-month limits are only known to the server: it answers 409 and the
// screen explains (sold quantity / reopen request). The extended actions (품질검사 등록, 저장 입고) are visible but disabled (ADR-0075).
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { cancelHarvest, listCycles, listHarvests, patchHarvest } from '../api'
import HarvestFields from '../components/HarvestFields.vue'
import { describeError } from '../errors'
import { FIELDS, blankForm, formFromRecord, formatQty, todayKst, toPatchBody, validateForm, type FormValues } from '../rules'
import type { CycleOption, HarvestList, HarvestRecord } from '../types'
import '../harvest.css'

const access = useAccessStore()
const route = useRoute()
const today = todayKst()

const cycles = ref<CycleOption[]>([])
const queryCycle = typeof route.query.crop_cycle_id === 'string' ? route.query.crop_cycle_id : ''
const picked = ref(queryCycle)
const applied = ref('')
const list = ref<HarvestList | null>(null)
const loading = ref(false)
const status = ref(route.query.saved === '1' ? '수확 기록을 저장했습니다.' : '')
const banner = ref('')
const bannerNetworkRead = ref(false)
const selectedId = ref('')
const mode = ref<'none' | 'edit' | 'cancel'>('none')
const form = reactive<FormValues>(blankForm(today))
const reason = ref('')
const touched = reactive(new Set<string>())
const submitted = ref(false)
const serverErrors = ref<Record<string, string>>({})
const busy = ref(false)

const perms = computed(() => ({ create: access.can('HARVEST_CREATE'), quality: access.can('QUALITY_CREATE'), storage: access.can('STORAGE_CREATE') }))

/** Newest date first (the server answers oldest first); rows cancelled on this screen keep their place. */
const rows = computed<HarvestRecord[]>(() => [...(list.value?.items ?? [])].reverse().sort((a, b) => b.harvest_date.localeCompare(a.harvest_date)))
const selected = computed(() => rows.value.find((r) => r.harvest_log_id === selectedId.value) ?? null)
const live = computed(() => rows.value.filter((r) => !r.cancelled))
const summary = computed(() => {
  const l = list.value
  if (!l) return null
  if (live.value.length === rows.value.length) return { count: l.totals.count, period: l.period, raw: l.totals.raw_harvest_qty, dried: l.totals.dried_qty, processed: l.totals.processed_qty, marketable: l.totals.marketable_qty, non: l.totals.non_marketable_qty }
  const sum = (k: keyof HarvestRecord) => live.value.reduce((a, r) => a + ((r[k] as number | null) ?? 0), 0)
  const dates = live.value.map((r) => r.harvest_date).sort()
  return { count: live.value.length, period: dates.length ? { start: dates[0], end: dates[dates.length - 1] } : null, raw: sum('raw_harvest_qty'), dried: sum('dried_qty'), processed: sum('processed_qty'), marketable: sum('marketable_qty'), non: sum('non_marketable_qty') }
})
const addLink = computed(() => ({ path: '/m/harvest/new', query: applied.value ? { crop_cycle_id: applied.value } : {} }))

const shown = computed<Record<string, string>>(() => {
  const out: Record<string, string> = {}
  const c = validateForm(form, today)
  for (const k of Object.keys(c)) if (submitted.value || touched.has(k)) out[k] = c[k]
  for (const [k, v] of Object.entries(serverErrors.value)) if (!out[k]) out[k] = v
  return out
})
const reasonError = ref('')

async function load(keepCancelled = true) {
  if (!picked.value) return
  loading.value = true
  banner.value = ''
  bannerNetworkRead.value = false
  try {
    const fresh = await listHarvests(picked.value)
    const kept = keepCancelled && applied.value === picked.value ? (list.value?.items ?? []).filter((r) => r.cancelled && !fresh.items.some((x) => x.harvest_log_id === r.harvest_log_id)) : []
    list.value = { ...fresh, items: [...fresh.items, ...kept] }
    applied.value = picked.value
    if (!list.value.items.some((r) => r.harvest_log_id === selectedId.value)) closePanel(true)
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
  if (picked.value !== applied.value) list.value = null
  await load(false)
}

function closePanel(clearSelection = false) {
  mode.value = 'none'
  submitted.value = false
  touched.clear()
  serverErrors.value = {}
  reason.value = ''
  reasonError.value = ''
  if (clearSelection) selectedId.value = ''
}
function open(r: HarvestRecord) {
  closePanel()
  selectedId.value = r.harvest_log_id
  banner.value = ''
}
function startEdit() {
  if (!selected.value) return
  closePanel()
  Object.assign(form, formFromRecord(selected.value))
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
  bannerNetworkRead.value = false
}

async function saveEdit() {
  const rec = selected.value
  if (!rec || busy.value) return
  submitted.value = true
  status.value = ''
  banner.value = ''
  reasonError.value = ''
  const errs = validateForm(form, today)
  if (Object.keys(errs).length > 0) return
  const body = toPatchBody(rec, form, reason.value)
  if (!reason.value.trim()) {
    reasonError.value = '정정 사유를 입력해 주세요.'
    return
  }
  if (!body) {
    banner.value = '바뀐 내용이 없습니다. 수정한 뒤 저장해 주세요.'
    return
  }
  busy.value = true
  try {
    await patchHarvest(rec.harvest_log_id, body)
    status.value = '수확 기록을 정정했습니다.'
    closePanel()
    await load()
  } catch (e) {
    fail(e, '저장')
  } finally {
    busy.value = false
  }
}

async function confirmCancel() {
  const rec = selected.value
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
    await cancelHarvest(rec.harvest_log_id, reason.value.trim())
    rec.cancelled = true
    status.value = '수확을 취소했습니다.'
    closePanel()
  } catch (e) {
    fail(e, '취소')
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  try {
    if (access.activeFarmId) cycles.value = await listCycles(access.activeFarmId)
  } catch {
    banner.value = '작형 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 열어 주세요.'
  }
  if (picked.value) await load(false)
})
const cols: Array<[string, keyof HarvestRecord]> = [
  ['원물수확량', 'raw_harvest_qty'],
  ['건조후수량', 'dried_qty'],
  ['가공후수량', 'processed_qty'],
  ['판매가능수량', 'marketable_qty'],
  ['비상품수량', 'non_marketable_qty'],
  ['수분율(%)', 'moisture_percent'],
]
const EXT_REASON = 'MVP-Extended 기능입니다. Extended 단계에서 활성화됩니다.'
</script>

<template>
  <div class="hv-page">
    <h1>수확 현황 조회</h1>
    <p class="hv-lead">작형별 수확 기록을 날짜순으로 보고 수확 기간과 수량을 확인합니다. 마감 전 기록은 사유와 함께 정정하거나 취소합니다.</p>
    <p v-if="status" class="hv-status" role="status">{{ status }}</p>
    <ClosedAwareBanner v-if="banner" :text="banner">
      <BaseButton v-if="bannerNetworkRead" weight="outline" @click="load()">다시 조회</BaseButton>
    </ClosedAwareBanner>

    <form class="hv-filter" aria-label="수확 조회 조건" @submit.prevent="query">
      <div class="form-field">
        <label class="form-label" for="hv-f-cycle">작형</label>
        <select id="hv-f-cycle" v-model="picked" class="form-control">
          <option value="">작형 선택</option>
          <option v-for="c in cycles" :key="c.crop_cycle_id" :value="c.crop_cycle_id">{{ c.crop_cycle_id }}</option>
        </select>
      </div>
      <div class="hv-actions">
        <BaseButton type="submit">조회</BaseButton>
        <RouterLink v-if="perms.create" class="btn btn--outline btn--neutral btn--md" :to="addLink">수확 기록 추가</RouterLink>
      </div>
    </form>

    <p v-if="!applied && !loading" class="hv-empty">작형을 선택하고 조회해 주세요.</p>
    <p v-else-if="loading && !list" class="hv-empty" aria-busy="true">불러오는 중입니다.</p>

    <template v-if="list && summary">
      <section class="hv-section" aria-label="수확 요약">
        <h2>수확 요약</h2>
        <p class="hv-hint">작형: {{ applied }}</p>
        <dl class="hv-cards">
          <div class="hv-card"><dt>수확 기간</dt><dd>{{ summary.period ? `${summary.period.start} ~ ${summary.period.end}` : '-' }}</dd></div>
          <div class="hv-card"><dt>수확 기록</dt><dd>{{ summary.count }}건</dd></div>
          <div class="hv-card"><dt>원물수확량 합계</dt><dd>{{ formatQty(summary.raw) }}</dd></div>
          <div class="hv-card"><dt>판매가능수량 합계</dt><dd>{{ formatQty(summary.marketable) }}</dd></div>
        </dl>
      </section>

      <div class="hv-split">
        <section class="hv-section" aria-label="수확 기록">
          <h2>수확 기록</h2>
          <div v-if="rows.length === 0" class="hv-empty">
            <p>수확 기록이 없습니다.</p>
            <RouterLink v-if="perms.create" class="btn btn--filled btn--neutral btn--md" :to="addLink">수확 기록 추가</RouterLink>
          </div>
          <div v-else class="hv-scroll" tabindex="0" role="group" aria-label="수확 기록 표(가로 스크롤)">
            <table class="hv-table">
              <thead>
                <tr>
                  <th scope="col">수확일</th>
                  <th v-for="[label] in cols" :key="label" scope="col" class="num">{{ label }}</th>
                  <th scope="col">상태</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="r in rows" :key="r.harvest_log_id" :class="{ 'is-cancelled': r.cancelled, 'is-selected': r.harvest_log_id === selectedId }">
                  <td><button type="button" class="hv-rowbtn" :aria-pressed="r.harvest_log_id === selectedId ? 'true' : 'false'" @click="open(r)">{{ r.harvest_date }}</button></td>
                  <td v-for="[label, key] in cols" :key="label" class="num">{{ formatQty(r[key] as number | null) }}</td>
                  <td>{{ r.cancelled ? '취소됨' : '정상' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <section v-if="selected" class="hv-section" aria-label="수확 기록 상세">
          <h2>{{ selected.harvest_date }} 수확</h2>
          <dl class="hv-dl">
            <template v-for="[label, key] in cols" :key="label">
              <dt>{{ label }}</dt>
              <dd>{{ formatQty(selected[key] as number | null) }}</dd>
            </template>
            <dt>상태</dt>
            <dd>{{ selected.cancelled ? '취소됨' : '정상' }}</dd>
          </dl>

          <div class="hv-actions">
            <BaseButton v-if="perms.create" :disabled="selected.cancelled || mode === 'edit'" :title="selected.cancelled ? '취소된 기록은 정정할 수 없습니다.' : undefined" @click="startEdit">수정</BaseButton>
            <BaseButton v-if="perms.create" weight="outline" :disabled="selected.cancelled || mode === 'cancel'" :title="selected.cancelled ? '이미 취소된 기록입니다.' : undefined" @click="startCancel">수확 취소</BaseButton>
          </div>
          <div class="hv-ext">
            <strong>MVP-Extended 기능</strong>
            <p class="hv-hint">{{ EXT_REASON }}</p>
            <div class="hv-actions">
              <BaseButton v-if="perms.quality" weight="outline" disabled :title="EXT_REASON">품질검사 등록</BaseButton>
              <BaseButton v-if="perms.storage" weight="outline" disabled :title="EXT_REASON">저장 입고</BaseButton>
            </div>
          </div>

          <form v-if="mode === 'edit'" class="hv-form" aria-label="수확 정정" novalidate @submit.prevent="saveEdit">
            <p class="hv-hint">마감 전 기록만 정정할 수 있습니다. 판매·입고된 수량보다 판매가능수량을 줄일 수 없고, 정정 사유는 이력에 남습니다.</p>
            <HarvestFields part="main" id-prefix="hve" :form="form" :errors="shown" :max-date="today" @touch="touch" />
            <HarvestFields part="stages" id-prefix="hve" :form="form" :errors="shown" @touch="touch" />
            <div class="form-field">
              <label class="form-label form-label--required" for="hve-reason">정정 사유</label>
              <textarea id="hve-reason" v-model="reason" class="form-control" :class="{ 'is-error': !!reasonError }" rows="2" aria-required="true" :aria-invalid="reasonError ? 'true' : undefined" :aria-describedby="reasonError ? 'hve-reason-error' : undefined" @input="reasonError = ''" />
              <p v-if="reasonError" id="hve-reason-error" class="form-error-msg">{{ reasonError }}</p>
            </div>
            <div class="hv-actions hv-actions--end">
              <BaseButton weight="outline" @click="closePanel()">닫기</BaseButton>
              <BaseButton type="submit" :disabled="busy">정정 저장</BaseButton>
            </div>
          </form>

          <form v-if="mode === 'cancel'" class="hv-form" aria-label="수확 취소" novalidate @submit.prevent="confirmCancel">
            <p class="hv-hint">취소한 수확은 목록에 취소됨으로 남고 모든 합계에서 빠집니다. 이미 판매·입고에 쓰인 수량은 취소할 수 없습니다.</p>
            <div class="form-field">
              <label class="form-label form-label--required" for="hvc-reason">취소 사유</label>
              <textarea id="hvc-reason" v-model="reason" class="form-control" :class="{ 'is-error': !!reasonError }" rows="2" aria-required="true" :aria-invalid="reasonError ? 'true' : undefined" :aria-describedby="reasonError ? 'hvc-reason-error' : undefined" @input="reasonError = ''" />
              <p v-if="reasonError" id="hvc-reason-error" class="form-error-msg">{{ reasonError }}</p>
            </div>
            <div class="hv-actions hv-actions--end">
              <BaseButton weight="outline" @click="closePanel()">닫기</BaseButton>
              <BaseButton type="submit" :disabled="busy">취소 확정</BaseButton>
            </div>
          </form>
        </section>
      </div>
    </template>
  </div>
</template>
