<script setup lang="ts">
// @trace FR-AUTH-28 FR-AUTH-01 FR-AUTH-02 FR-AUTH-06 FR-AUTH-07 FR-AUTH-08 FR-AUTH-09 FR-AUTH-10 FR-AUTH-14 FR-AUTH-15 FR-AUTH-17 FR-AUTH-23
// SCR-ACCOUNT-01 영농경영계정 관리 (PC, DOM-19; ADR-0117 merged -01 and the retired -02). Spec: screen design Core v1.33 + API Core v1.26
// section 14, ADR-0115 pattern: left the account list (data scope applied by the server: FARM_OWNER / ACCOUNT_MANAGER their own accounts,
// the platform SYS_ADMIN every account, read-only), right the detail panel with tabs; no row buttons, every action lives in the panel.
// Tabs: 계정 정보 · 자격 검증 · 구성원·역할 (AUTH_ROLE_GRANT) + the tabs other features add through features/*/account-tabs.ts (accountTabs.ts).
// Permissions are read per SELECTED account from /auth/me (role ∩ scope, ADR-0031/0041): a role without a permission does not see the
// action, an action unavailable in the current state is disabled with its reason (ADR-0057/0061). No price/payment/profit data exists here.
import { computed, defineAsyncComponent, nextTick, ref, watch, type Component } from 'vue'
import { useRouter } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import { useAccessStore } from '@/shell/access'
import { collectAccountTabs, visibleAccountTabs, type AccountTab } from '../accountTabs'
import { createFarm, listFarms } from '../api'
import CreateForm from '../components/CreateForm.vue'
import InfoTab from '../components/InfoTab.vue'
import MembersTab from '../components/MembersTab.vue'
import PendingQueue from '../components/PendingQueue.vue'
import SelectField from '../components/SelectField.vue'
import VerificationTab from '../components/VerificationTab.vue'
import { takeFlash } from '../flash'
import { BUSINESS_TYPES, PASSWORD_CHANGE_PATH, businessTypeLabel, describeError, verificationStatusLabel } from '../rules'
import type { FarmBusiness } from '../types'
import '../farmBusiness.css'

const access = useAccessStore()
const router = useRouter()

const farms = ref<FarmBusiness[]>([])
const loading = ref(true)
const loadError = ref('')
const status = ref(takeFlash())
const selectedId = ref<string | null>(null)
const panel = ref<'none' | 'view' | 'create'>('none')
const tab = ref('info')
const busy = ref(false)
const createBanner = ref('')
const createFieldErrors = ref<Record<string, string>>({})
const filter = ref({ q: '', type: '', status: '' })
const panelRef = ref<HTMLElement | null>(null)

const extensionTabs: AccountTab[] = collectAccountTabs()
const asyncCache = new Map<string, Component>()
function componentOf(t: AccountTab): Component {
  if (t.component) return t.component
  if (!asyncCache.has(t.key) && t.loader) asyncCache.set(t.key, defineAsyncComponent(t.loader))
  return asyncCache.get(t.key) as Component
}

const memberships = computed(() => access.me?.memberships ?? [])
const selected = computed(() => farms.value.find((f) => f.farm_business_id === selectedId.value) ?? null)
const myRoles = computed(() => memberships.value.filter((m) => m.farm_business_id === selectedId.value))
/** Permission in THE SELECTED account (any of the user's roles there). */
const canIn = (code: string): boolean => access.status === 'ready' && (myRoles.value.some((m) => m.permissions.includes(code)) || access.me?.global_permissions.includes(code) === true)
/** Held through a membership of THAT account (a platform administrator's global code alone does not name a farm in a write). */
const canInMembership = (code: string): boolean => access.status === 'ready' && myRoles.value.some((m) => m.permissions.includes(code))
const platformAdmin = computed(() => access.isPlatformAdmin)
const canCreate = computed(() => !access.hasMembership || memberships.value.some((m) => m.permissions.includes('ACCOUNT_CREATE')))
const myAppUserId = computed(() => access.me?.user.app_user_id ?? '')
const myLoginId = computed(() => access.me?.user.user_id ?? '')

const tabs = computed(() => {
  const list: Array<{ key: string; label: string }> = [
    { key: 'info', label: '계정 정보' },
    { key: 'verification', label: '자격 검증' },
  ]
  if (canIn('AUTH_ROLE_GRANT')) list.push({ key: 'members', label: '구성원·역할' })
  for (const t of visibleAccountTabs(extensionTabs, canIn)) list.push({ key: t.key, label: t.label })
  return list
})
const extensionOf = (key: string): AccountTab | undefined => extensionTabs.find((t) => t.key === key)

const typeOptions = BUSINESS_TYPES.map((t) => ({ value: t.value, label: t.label }))
const statusOptions = [
  { value: 'PENDING', label: '검증 대기' },
  { value: 'APPROVED', label: '승인' },
  { value: 'REJECTED', label: '반려' },
]

let token = 0
async function load(keep: string | null = selectedId.value) {
  const mine = ++token
  loading.value = true
  loadError.value = ''
  try {
    const list = await listFarms({ q: filter.value.q, business_type: filter.value.type, verification_status: filter.value.status })
    if (mine !== token) return
    farms.value = list
    if (keep && !list.some((f) => f.farm_business_id === keep) && panel.value === 'view') {
      selectedId.value = null
      panel.value = 'none'
    }
    // spec 10: no account yet -> the registration form opens in the panel by itself
    if (list.length === 0 && !filter.value.q && !filter.value.type && !filter.value.status && canCreate.value && panel.value === 'none') panel.value = 'create'
  } catch (e) {
    if (mine === token) {
      const v = describeError(e, [])
      if (v.passwordChange) void router.push(PASSWORD_CHANGE_PATH)
      else loadError.value = v.banner || '영농경영계정 목록을 불러오지 못했습니다.'
    }
  } finally {
    if (mine === token) loading.value = false
  }
}
void load()

async function focusHeading() {
  await nextTick()
  panelRef.value?.querySelector<HTMLElement>('[data-panel-heading]')?.focus()
}
function select(f: FarmBusiness) {
  status.value = ''
  selectedId.value = f.farm_business_id
  panel.value = 'view'
  tab.value = 'info'
  void focusHeading()
}
function startCreate() {
  status.value = ''
  createBanner.value = ''
  createFieldErrors.value = {}
  panel.value = 'create'
  void focusHeading()
}
function closeCreate() {
  panel.value = selected.value ? 'view' : 'none'
}
watch(tabs, (list) => {
  if (!list.some((t) => t.key === tab.value)) tab.value = 'info'
})

async function create(body: { business_name: string; business_type: string }) {
  busy.value = true
  createBanner.value = ''
  createFieldErrors.value = {}
  try {
    const created = await createFarm(body)
    await access.reload() // the creator now holds FARM_OWNER in the new account: permissions are read again
    access.setActiveFarm(created.farm_business_id)
    status.value = '영농경영계정을 등록했습니다. FARM_OWNER(농장주) 역할이 자동으로 부여되었습니다. 다음 단계로 자격 검증을 제출해 주세요.'
    await load(created.farm_business_id)
    selectedId.value = created.farm_business_id
    panel.value = 'view'
    tab.value = 'info'
    void focusHeading()
  } catch (e) {
    const v = describeError(e, ['business_name', 'business_type'])
    if (v.passwordChange) void router.push(PASSWORD_CHANGE_PATH)
    createFieldErrors.value = v.fields
    createBanner.value = v.banner
  } finally {
    busy.value = false
  }
}

function updated(next: FarmBusiness) {
  farms.value = farms.value.map((f) => (f.farm_business_id === next.farm_business_id ? next : f))
  // a conversion changes what the permissions allow in other places: read them again in the background
  void access.reload()
}

function onTabKey(e: KeyboardEvent) {
  const keys = tabs.value.map((t) => t.key)
  const at = keys.indexOf(tab.value)
  let to = -1
  if (e.key === 'ArrowRight') to = (at + 1) % keys.length
  else if (e.key === 'ArrowLeft') to = (at - 1 + keys.length) % keys.length
  else if (e.key === 'Home') to = 0
  else if (e.key === 'End') to = keys.length - 1
  if (to < 0) return
  e.preventDefault()
  tab.value = keys[to]
  void nextTick(() => panelRef.value?.querySelector<HTMLElement>(`#fb-tab-${keys[to]}`)?.focus())
}
</script>

<template>
  <div class="fb-page">
    <h1>영농경영계정 관리</h1>
    <p class="fb-lead">영농경영계정을 등록하고, 계정 정보·자격 검증·정식 전환·대표자 이양·구성원 역할을 관리합니다. 계정 정보를 바꾸면 사유가 변경 이력에 기록됩니다.</p>
    <p v-if="platformAdmin" class="fb-notice">시스템 관리자: 전체 영농경영계정을 조회합니다. 계정 정보의 수정·검증·전환은 각 계정의 농장주·회계담당자가 합니다.</p>
    <PendingQueue v-if="platformAdmin" :my-app-user-id="myAppUserId" @changed="load()" @status="status = $event" />
    <p v-if="status" class="fb-status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">
      <p>{{ loadError }}</p>
      <BaseButton weight="outline" size="sm" @click="load()">다시 시도</BaseButton>
    </BaseBanner>

    <div class="fb-split">
      <section class="fb-list" aria-label="영농경영계정 목록">
        <form class="fb-filter" role="search" aria-label="영농경영계정 검색" @submit.prevent="load()">
          <BaseInput id="fb-q" v-model="filter.q" label="영농경영체명 검색" autocomplete="off" />
          <SelectField id="fb-ftype" v-model="filter.type" label="유형 필터" placeholder="전체" :options="typeOptions" />
          <SelectField id="fb-fstatus" v-model="filter.status" label="검증 상태 필터" placeholder="전체" :options="statusOptions" />
          <BaseButton type="submit" weight="outline">조회</BaseButton>
        </form>
        <div class="fb-list__bar">
          <span class="fb-hint">{{ farms.length }}건</span>
          <div class="fb-actions">
            <BaseButton v-if="canCreate" @click="startCreate">신규 영농경영계정 등록</BaseButton>
          </div>
        </div>

        <p v-if="loading" class="fb-empty" aria-busy="true">불러오는 중입니다.</p>
        <div v-else-if="farms.length === 0 && !loadError" class="fb-empty">
          <p>{{ filter.q || filter.type || filter.status ? '조건에 맞는 영농경영계정이 없습니다.' : '소속된 영농경영계정이 없습니다.' }}</p>
        </div>
        <table v-else-if="farms.length > 0" class="fb-table">
          <thead>
            <tr>
              <th scope="col">영농경영체명</th>
              <th scope="col">경영체 유형</th>
              <th scope="col">대표자</th>
              <th scope="col">검증 상태</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="f in farms" :key="f.farm_business_id" :class="{ 'is-selected': f.farm_business_id === selectedId }">
              <td data-label="영농경영체명">
                <button type="button" class="fb-link" :aria-current="f.farm_business_id === selectedId ? 'true' : undefined" @click="select(f)">{{ f.business_name }}</button>
              </td>
              <td data-label="경영체 유형">{{ businessTypeLabel(f.business_type) }}</td>
              <td data-label="대표자">{{ f.representative.username ?? '-' }}</td>
              <td data-label="검증 상태">
                <span class="fb-badge" :class="{ 'fb-badge--pending': f.verification_status === 'PENDING' }">{{ verificationStatusLabel(f.verification_status) }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </section>

      <section v-if="panel !== 'none'" ref="panelRef" class="fb-panel" aria-label="영농경영계정 상세">
        <template v-if="panel === 'create'">
          <h2 tabindex="-1" data-panel-heading>신규 영농경영계정 등록</h2>
          <CreateForm id-prefix="fb-new" :busy="busy" :banner="createBanner" :field-errors="createFieldErrors" cancellable @submit="create" @cancel="closeCreate" />
        </template>
        <template v-else-if="selected">
          <h2 tabindex="-1" data-panel-heading>{{ selected.business_name }}</h2>
          <div class="fb-tabs" role="tablist" aria-label="계정 상세 구분" @keydown="onTabKey">
            <button
              v-for="t in tabs"
              :id="`fb-tab-${t.key}`"
              :key="t.key"
              type="button"
              role="tab"
              class="fb-tab"
              :aria-selected="tab === t.key ? 'true' : 'false'"
              :aria-controls="`fb-tabpanel-${t.key}`"
              :tabindex="tab === t.key ? 0 : -1"
              @click="tab = t.key"
            >
              {{ t.label }}
            </button>
          </div>
          <div :id="`fb-tabpanel-${tab}`" role="tabpanel" :aria-labelledby="`fb-tab-${tab}`">
            <InfoTab
              v-if="tab === 'info'"
              :farm="selected"
              :can-manage="canIn('ACCOUNT_MANAGE')"
              :can-convert="canIn('ACCOUNT_CONVERT')"
              :my-login-id="myLoginId"
              :my-roles="myRoles"
              :members-hidden="canIn('ACCOUNT_MANAGE') && !canIn('AUTH_ROLE_GRANT')"
              @updated="updated"
              @status="status = $event"
            />
            <VerificationTab v-else-if="tab === 'verification'" :farm="selected" :can-verify="canIn('ACCOUNT_VERIFY')" :platform-admin="platformAdmin" :my-app-user-id="myAppUserId" @changed="load()" @status="status = $event" />
            <MembersTab v-else-if="tab === 'members'" :farm="selected" :platform-admin="platformAdmin" :read-only="!canInMembership('AUTH_ROLE_GRANT')" :can-issue="canInMembership('ACCOUNT_PASSWORD_RESET') && !platformAdmin" @status="status = $event" />
            <component :is="componentOf(extensionOf(tab)!)" v-else-if="extensionOf(tab)" :farm="selected" />
          </div>
        </template>
      </section>
    </div>
  </div>
</template>
