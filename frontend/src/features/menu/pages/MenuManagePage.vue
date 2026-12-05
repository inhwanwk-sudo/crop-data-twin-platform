<script setup lang="ts">
// @trace FR-MENU-01
// SCR-MENU-01 메뉴 관리 (PC, 설정). Spec: screen design Core v1.33 + API Core v1.26 section 14.2, ADR-0144.
// Layout: tabs (그룹 관리 / 하위메뉴 관리) over a list + detail/form panel (ADR-0115/0116 list-detail pattern).
// Row CRUD (ADR-0057/0061): 등록 on top, row click = detail, one primary action (수정) + 더보기 (사용중지, reason
// required, no physical delete). Access is limited to NAV_MENU_MANAGE by the route guard; the API enforces again.
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { isApiError } from '@/api'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import { useNavStore } from '@/shell/navStore'
import type { NavGroup, NavItem } from '@/shell/navTree'
import ReasonDialog from '../components/ReasonDialog.vue'
import { createItem, deactivateItem, fetchTree, updateItem } from '../api'
import { buildCreateBody, buildPatchBody, emptyForm, validateForm, type FormErrors, type MenuForm, type MenuKind } from '../rules'

type Row = NavItem & { groupName: string; childCount: number }
type Panel = { mode: 'view'; id: string } | { mode: 'create' } | { mode: 'edit'; id: string } | null

const nav = useNavStore()
const tree = ref<NavGroup[]>([])
const loading = ref(true)
const loadError = ref('')
const tab = ref<MenuKind>('group')
const panel = ref<Panel>(null)
const form = reactive<MenuForm>(emptyForm('group'))
const errors = ref<FormErrors>({})
const formError = ref('')
const status = ref('')
const saving = ref(false)
const openMenuId = ref<string | null>(null)
const dialogTarget = ref<Row | null>(null)
const dialogError = ref('')
const headingRef = ref<HTMLElement | null>(null)

const TAB_LABEL: Record<MenuKind, string> = { group: '그룹 관리', child: '하위메뉴 관리' }

const groupRows = computed<Row[]>(() => tree.value.map((g) => ({ ...g, groupName: '', childCount: g.children.length })))
const childRows = computed<Row[]>(() =>
  tree.value.flatMap((g) => g.children.map((c) => ({ ...c, groupName: g.menu_key, childCount: 0 }))),
)
const rows = computed(() => (tab.value === 'group' ? groupRows.value : childRows.value))
const selected = computed(() => {
  const p = panel.value
  return p && p.mode !== 'create' ? (rows.value.find((r) => r.nav_menu_id === p.id) ?? null) : null
})
const kindLabel = computed(() => (tab.value === 'group' ? '그룹' : '하위메뉴'))

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    tree.value = await fetchTree()
  } catch (e) {
    loadError.value = isApiError(e) ? e.message : '목록을 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.'
  } finally {
    loading.value = false
  }
}
onMounted(load)

function setTab(next: MenuKind) {
  tab.value = next
  panel.value = null
  openMenuId.value = null
}
function onTabKey(e: KeyboardEvent) {
  if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return
  const next: MenuKind = tab.value === 'group' ? 'child' : 'group'
  setTab(next)
  void nextTick(() => document.getElementById(`menu-tab-${next}`)?.focus())
}

async function focusPanel() {
  await nextTick()
  headingRef.value?.focus()
}

function startCreate() {
  Object.assign(form, emptyForm(tab.value))
  errors.value = {}
  formError.value = ''
  status.value = ''
  panel.value = { mode: 'create' }
  void focusPanel()
}
function startEdit(r: Row) {
  Object.assign(form, {
    kind: tab.value,
    parent_id: r.parent_id ?? '',
    menu_key: r.menu_key,
    icon: r.icon ?? '',
    screen_prefix: r.screen_prefix ?? '',
    sort_order: String(r.sort_order),
    permission_code: r.permission_code ?? '',
  } satisfies MenuForm)
  errors.value = {}
  formError.value = ''
  status.value = ''
  openMenuId.value = null
  panel.value = { mode: 'edit', id: r.nav_menu_id }
  void focusPanel()
}
function showDetail(r: Row) {
  openMenuId.value = null
  panel.value = { mode: 'view', id: r.nav_menu_id }
}
function closePanel() {
  panel.value = null
  errors.value = {}
  formError.value = ''
}

/** Standard error model (spec 0.5.2): field_errors go under their field, everything else in one alert. */
function applyApiError(e: unknown): void {
  if (!isApiError(e)) {
    formError.value = '요청을 처리하지 못했습니다. 네트워크 상태를 확인한 뒤 다시 시도해 주세요.'
    return
  }
  const fe: FormErrors = {}
  for (const f of e.fieldErrors) if (f.field in form) fe[f.field as keyof MenuForm] = f.message
  errors.value = fe
  if (Object.keys(fe).length === 0 || e.status >= 409) {
    formError.value = e.status === 403 ? '이 작업을 할 권한이 없습니다.' : e.message
    if (e.status === 409 || e.status === 404) void load()
  }
}

async function save() {
  status.value = ''
  formError.value = ''
  errors.value = validateForm(form)
  if (Object.keys(errors.value).length > 0) return
  const p = panel.value
  if (!p || p.mode === 'view') return
  saving.value = true
  try {
    if (p.mode === 'create') {
      await createItem(buildCreateBody(form))
      status.value = `${kindLabel.value}를 등록했습니다.`
    } else {
      const patch = buildPatchBody(selected.value!, form)
      if (Object.keys(patch).length === 0) {
        status.value = '변경된 내용이 없습니다.'
        closePanel()
        return
      }
      await updateItem(p.id, patch)
      status.value = `${kindLabel.value}를 수정했습니다.`
    }
    closePanel()
    await Promise.all([load(), nav.reload()])
  } catch (e) {
    applyApiError(e)
  } finally {
    saving.value = false
  }
}

function askDeactivate(r: Row) {
  openMenuId.value = null
  dialogError.value = ''
  dialogTarget.value = r
}
const dialogWarning = computed(() => {
  const t = dialogTarget.value
  return t && tab.value === 'group' && t.childCount > 0
    ? `이 그룹에는 하위메뉴 ${t.childCount}개가 있습니다. 그룹을 사용중지하면 하위메뉴도 메뉴에 표시되지 않습니다.`
    : undefined
})
async function confirmDeactivate(reason: string) {
  const t = dialogTarget.value
  if (!t) return
  saving.value = true
  dialogError.value = ''
  try {
    await deactivateItem(t.nav_menu_id, reason)
    dialogTarget.value = null
    if (panel.value && panel.value.mode !== 'create' && panel.value.id === t.nav_menu_id) panel.value = null
    status.value = `${kindLabel.value}를 사용중지했습니다.`
    await Promise.all([load(), nav.reload()])
  } catch (e) {
    dialogError.value = isApiError(e) ? (e.status === 403 ? '이 작업을 할 권한이 없습니다.' : e.message) : '요청을 처리하지 못했습니다.'
    if (isApiError(e) && (e.status === 409 || e.status === 404)) void load()
  } finally {
    saving.value = false
  }
}

function toggleMenu(id: string) {
  openMenuId.value = openMenuId.value === id ? null : id
  if (openMenuId.value) void nextTick(() => document.querySelector<HTMLElement>('[role="menuitem"]')?.focus())
}
function onMenuKey(e: KeyboardEvent, triggerId: string) {
  if (e.key === 'Escape') {
    openMenuId.value = null
    document.getElementById(triggerId)?.focus()
  }
}
const fieldError = (k: keyof MenuForm) => errors.value[k]
const fieldState = (k: keyof MenuForm) => (errors.value[k] ? 'error' : 'default')
const formTitle = computed(() => {
  const p = panel.value
  if (!p || p.mode === 'view') return ''
  return `${kindLabel.value} ${p.mode === 'create' ? '등록' : '수정'}`
})
</script>

<template>
  <div class="menu-page">
    <h1>메뉴 관리</h1>
    <p class="menu-page__lead">Sidebar에 표시되는 그룹과 하위메뉴를 등록·수정·사용중지합니다. 삭제는 없으며 사용중지 사유가 기록됩니다.</p>

    <p v-if="status" class="menu-page__status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <div class="tabs" role="tablist" aria-label="메뉴 관리 구분" @keydown="onTabKey">
      <button
        v-for="k in (['group', 'child'] as MenuKind[])"
        :id="`menu-tab-${k}`"
        :key="k"
        type="button"
        role="tab"
        class="tabs__tab"
        :aria-selected="tab === k ? 'true' : 'false'"
        :aria-controls="'menu-tabpanel'"
        :tabindex="tab === k ? 0 : -1"
        @click="setTab(k)"
      >
        {{ TAB_LABEL[k] }}
      </button>
    </div>

    <div id="menu-tabpanel" role="tabpanel" :aria-labelledby="`menu-tab-${tab}`" class="menu-split">
      <section class="menu-list" :aria-label="`${kindLabel} 목록`">
        <div class="menu-list__bar">
          <BaseButton @click="startCreate">{{ kindLabel }} 등록</BaseButton>
        </div>
        <p v-if="loading" class="menu-list__empty" aria-busy="true">불러오는 중입니다.</p>
        <p v-else-if="rows.length === 0" class="menu-list__empty">등록된 {{ kindLabel }}가 없습니다.</p>
        <table v-else class="data-table">
          <thead>
            <tr v-if="tab === 'group'">
              <th scope="col">그룹명</th>
              <th scope="col">아이콘</th>
              <th scope="col">정렬순서</th>
              <th scope="col">사용여부</th>
              <th scope="col"><span class="sr-only">작업</span></th>
            </tr>
            <tr v-else>
              <th scope="col">소속 그룹</th>
              <th scope="col">하위메뉴명</th>
              <th scope="col">연결 Screen 접두사</th>
              <th scope="col">정렬순서</th>
              <th scope="col">Permission 코드</th>
              <th scope="col">사용여부</th>
              <th scope="col"><span class="sr-only">작업</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in rows" :key="r.nav_menu_id" :class="{ 'is-selected': selected?.nav_menu_id === r.nav_menu_id }">
              <template v-if="tab === 'group'">
                <td data-label="그룹명">
                  <button type="button" class="link-btn" :aria-current="selected?.nav_menu_id === r.nav_menu_id ? 'true' : undefined" @click="showDetail(r)">{{ r.menu_key }}</button>
                </td>
                <td data-label="아이콘"><span aria-hidden="true">{{ r.icon }}</span><span class="sr-only">{{ r.icon ?? '없음' }}</span></td>
                <td data-label="정렬순서">{{ r.sort_order }}</td>
                <td data-label="사용여부">사용</td>
              </template>
              <template v-else>
                <td data-label="소속 그룹">{{ r.groupName }}</td>
                <td data-label="하위메뉴명">
                  <button type="button" class="link-btn" :aria-current="selected?.nav_menu_id === r.nav_menu_id ? 'true' : undefined" @click="showDetail(r)">{{ r.menu_key }}</button>
                </td>
                <td data-label="연결 Screen 접두사">{{ r.screen_prefix ?? '-' }}</td>
                <td data-label="정렬순서">{{ r.sort_order }}</td>
                <td data-label="Permission 코드">{{ r.permission_code ?? '-' }}</td>
                <td data-label="사용여부">사용</td>
              </template>
              <td class="row-actions">
                <BaseButton weight="outline" size="sm" :aria-label="`${r.menu_key} 수정`" @click="startEdit(r)">수정</BaseButton>
                <span class="more">
                  <button
                    :id="`more-${r.nav_menu_id}`"
                    type="button"
                    class="btn btn--outline btn--neutral btn--sm"
                    aria-haspopup="menu"
                    :aria-expanded="openMenuId === r.nav_menu_id ? 'true' : 'false'"
                    :aria-label="`${r.menu_key} 더보기`"
                    @click="toggleMenu(r.nav_menu_id)"
                    @keydown="onMenuKey($event, `more-${r.nav_menu_id}`)"
                  >
                    <span aria-hidden="true">⋯</span>
                  </button>
                  <ul v-if="openMenuId === r.nav_menu_id" class="more__menu" role="menu" @keydown="onMenuKey($event, `more-${r.nav_menu_id}`)">
                    <li role="none">
                      <button type="button" role="menuitem" class="more__item" @click="askDeactivate(r)">사용중지</button>
                    </li>
                  </ul>
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </section>

      <section v-if="panel" class="menu-detail" :aria-label="`${kindLabel} 상세`">
        <template v-if="panel.mode === 'view' && selected">
          <h2 ref="headingRef" tabindex="-1">{{ selected.menu_key }}</h2>
          <dl class="view-fields">
            <template v-if="tab === 'child'">
              <dt>소속 그룹</dt>
              <dd>{{ selected.groupName }}</dd>
              <dt>연결 Screen 접두사</dt>
              <dd>{{ selected.screen_prefix ?? '-' }}</dd>
              <dt>Permission 코드</dt>
              <dd>{{ selected.permission_code ?? '-' }}</dd>
            </template>
            <template v-else>
              <dt>아이콘</dt>
              <dd>{{ selected.icon ?? '-' }}</dd>
              <dt>하위메뉴 수</dt>
              <dd>{{ selected.childCount }}개</dd>
            </template>
            <dt>정렬순서</dt>
            <dd>{{ selected.sort_order }}</dd>
            <dt>사용여부</dt>
            <dd>사용</dd>
          </dl>
        </template>

        <form v-else-if="panel.mode !== 'view'" class="menu-form" novalidate @submit.prevent="save">
          <h2 ref="headingRef" tabindex="-1">{{ formTitle }}</h2>
          <BaseBanner v-if="formError" tone="danger">{{ formError }}</BaseBanner>

          <div v-if="tab === 'child'" class="form-field">
            <label class="form-label form-label--required" for="f-parent">소속 그룹</label>
            <div class="form-control-wrap">
              <select
                id="f-parent"
                v-model="form.parent_id"
                class="form-control"
                :class="{ 'is-error': !!fieldError('parent_id') }"
                :disabled="panel.mode === 'edit'"
                aria-required="true"
                :aria-invalid="fieldError('parent_id') ? 'true' : undefined"
                :aria-describedby="fieldError('parent_id') ? 'f-parent-error' : panel.mode === 'edit' ? 'f-parent-helper' : undefined"
              >
                <option value="" disabled>선택</option>
                <option v-for="g in tree" :key="g.nav_menu_id" :value="g.nav_menu_id">{{ g.menu_key }}</option>
              </select>
            </div>
            <p v-if="fieldError('parent_id')" id="f-parent-error" class="form-error-msg">{{ fieldError('parent_id') }}</p>
            <p v-if="panel.mode === 'edit'" id="f-parent-helper" class="form-helper">소속 그룹은 변경할 수 없습니다.</p>
          </div>

          <BaseInput id="f-menu-key" v-model="form.menu_key" :label="tab === 'group' ? '그룹명' : '하위메뉴명'" required :state="fieldState('menu_key')" :error-message="fieldError('menu_key')" />
          <BaseInput v-if="tab === 'group'" id="f-icon" v-model="form.icon" label="아이콘" :state="fieldState('icon')" :error-message="fieldError('icon')" helper-text="이모지 또는 아이콘 키(선택)" />
          <BaseInput v-else id="f-screen-prefix" v-model="form.screen_prefix" label="연결 Screen 접두사" :state="fieldState('screen_prefix')" :error-message="fieldError('screen_prefix')" helper-text="예: SCR-FIELD (선택)" />
          <BaseInput id="f-sort-order" v-model="form.sort_order" label="정렬순서" required inputmode="numeric" :state="fieldState('sort_order')" :error-message="fieldError('sort_order')" />
          <BaseInput v-if="tab === 'child'" id="f-permission-code" v-model="form.permission_code" label="Permission 코드" :state="fieldState('permission_code')" :error-message="fieldError('permission_code')" helper-text="비우면 모든 로그인 사용자에게 표시됩니다(선택)" />

          <div class="menu-form__actions">
            <BaseButton weight="outline" @click="closePanel">취소</BaseButton>
            <BaseButton type="submit" :loading="saving">저장</BaseButton>
          </div>
        </form>
      </section>
    </div>

    <ReasonDialog
      :open="dialogTarget !== null"
      :title="`${kindLabel} 사용중지 — ${dialogTarget?.menu_key ?? ''}`"
      :warning="dialogWarning"
      :busy="saving"
      :error="dialogError"
      @confirm="confirmDeactivate"
      @cancel="dialogTarget = null"
    />
  </div>
</template>

<style>
.menu-page {
  display: grid;
  gap: var(--space-4);
}
.menu-page__lead {
  color: var(--color-neutral-700); /* text-muted is 4.4:1 on bg-app, below AA */
}
.menu-page__status {
  padding: var(--space-3);
  border: 1px solid var(--color-success-border);
  background: var(--color-success-bg);
  border-radius: var(--radius-md);
  color: var(--color-text-strong);
}
.tabs {
  display: flex;
  gap: var(--space-1);
  border-bottom: 1px solid var(--color-border-default);
}
.tabs__tab {
  min-height: 44px;
  padding: 0 var(--space-4);
  border: 0;
  border-bottom: 3px solid transparent;
  background: transparent;
  color: var(--color-text-default);
  font: inherit;
  cursor: pointer;
}
.tabs__tab[aria-selected='true'] {
  border-bottom-color: var(--color-primary);
  color: var(--color-text-strong);
  font-weight: 700;
}
.menu-split {
  display: grid;
  grid-template-columns: minmax(0, 3fr) minmax(280px, 2fr);
  gap: var(--space-5);
  align-items: start;
}
.menu-split:has(> .menu-list:only-child) {
  grid-template-columns: minmax(0, 1fr);
}
.menu-list__bar {
  display: flex;
  justify-content: flex-end;
  margin-bottom: var(--space-3);
}
.menu-list__empty {
  padding: var(--space-5);
  color: var(--color-neutral-700);
  text-align: center;
}
.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--font-table-size);
}
.data-table th,
.data-table td {
  padding: var(--space-2) var(--space-3);
  border-bottom: 1px solid var(--color-border-subtle);
  text-align: left;
  vertical-align: middle;
}
.data-table th {
  background: var(--color-surface-sunken);
  color: var(--color-text-strong);
  font-weight: 700;
}
.data-table tr.is-selected td {
  background: var(--color-primary-subtle);
}
.link-btn {
  padding: 0;
  border: 0;
  background: none;
  color: var(--color-info);
  font: inherit;
  text-decoration: underline;
  cursor: pointer;
}
.row-actions {
  display: flex;
  gap: var(--space-2);
  justify-content: flex-end;
  position: relative;
}
.more {
  position: relative;
}
.more__menu {
  position: absolute;
  right: 0;
  top: 100%;
  z-index: var(--z-dropdown);
  min-width: 120px;
  margin: var(--space-1) 0 0;
  padding: var(--space-1);
  list-style: none;
  background: var(--color-surface-raised);
  border: 1px solid var(--color-border-default);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-md);
}
.more__item {
  width: 100%;
  min-height: 36px;
  padding: 0 var(--space-3);
  border: 0;
  background: transparent;
  color: var(--color-danger);
  font: inherit;
  text-align: left;
  cursor: pointer;
}
.more__item:hover {
  background: var(--color-danger-bg);
}
.menu-detail {
  padding: var(--space-4);
  border: 1px solid var(--color-border-default);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
}
.menu-detail h2 {
  margin-bottom: var(--space-3);
  font-size: var(--font-section-title-size);
}
.menu-detail h2:focus {
  outline: none;
}
.menu-form {
  display: grid;
  gap: var(--space-3);
}
.menu-form__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-2);
}
.view-fields {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: var(--space-2) var(--space-4);
  margin: 0;
}
.view-fields dt {
  color: var(--color-text-muted);
}
.view-fields dd {
  margin: 0;
}
select.form-control {
  width: 100%;
}
@media (max-width: 767px) {
  .menu-split,
  .menu-split:has(> .menu-list:only-child) {
    grid-template-columns: minmax(0, 1fr);
  }
  /* Rows become cards on narrow screens (no horizontal scrolling table). */
  .data-table thead {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0, 0, 0, 0);
  }
  .data-table,
  .data-table tbody,
  .data-table tr,
  .data-table td {
    display: block;
  }
  .data-table tr {
    margin-bottom: var(--space-3);
    padding: var(--space-2);
    border: 1px solid var(--color-border-default);
    border-radius: var(--radius-md);
  }
  .data-table td {
    border: 0;
    padding: var(--space-1) var(--space-2);
  }
  .data-table td[data-label]::before {
    content: attr(data-label) ': ';
    color: var(--color-text-muted);
  }
  .row-actions {
    justify-content: flex-start;
    padding-top: var(--space-2);
  }
  .row-actions .btn,
  .link-btn {
    min-height: 44px;
  }
}
</style>
