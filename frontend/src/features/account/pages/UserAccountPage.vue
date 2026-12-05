<script setup lang="ts">
// @trace FR-AUTH-29 FR-AUTH-28
// SCR-ACCOUNT-06 사용자 계정 관리 (PC, SYS_ADMIN only, no farm context): PC standard shell, search list (left) + detail panel (right).
// Search: GET /users with the filled conditions only (partial match; none filled = no request). Phone numbers arrive masked.
// Detail panel actions (WO-111; the spec calls the screen read-only, deviation reported in RESULT-WO-111): 임시 비밀번호 발급
// (POST /users/{id}/password-reset, shown once) and 잠금 해제 (POST /admin/users/{id}/unlock). Unavailable actions stay visible,
// disabled with a reason; the server decides who may receive a temporary password (ADR-0091, ADR-0169 #1).
import { computed, nextTick, reactive, ref } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import AccountDialog from '../components/AccountDialog.vue'
import { issueTemporaryPassword, searchUsers, unlockUser } from '../api'
import { holdsAnywhere } from '../guards'
import { RESET_CONFIRM_TEXT, hasSearchCondition, resetBlockedReason, resetFailureMessage, unlockBlockedReason, unlockFailureMessage, type UserRow } from '../userRules'
import '../account.css'

const form = reactive({ user_id: '', username: '', phone_number: '' })
const rows = ref<UserRow[]>([])
const searched = ref(false)
const loading = ref(false)
const loadError = ref('')
const selectedId = ref<string | null>(null)
const status = ref('')
const panelError = ref('')
const busy = ref(false)
const confirmOpen = ref(false)
const secret = ref('') // the temporary password: component memory only, cleared when the dialog closes (no clipboard copy: ADR-0172 #3)
const headingRef = ref<HTMLElement | null>(null)

const selected = computed(() => rows.value.find((r) => r.app_user_id === selectedId.value) ?? null)
const canSearch = computed(() => hasSearchCondition(form) && !loading.value)
const mayReset = computed(() => holdsAnywhere('ACCOUNT_PASSWORD_RESET'))
const mayUnlock = computed(() => holdsAnywhere('ACCOUNT_UNLOCK'))

async function run() {
  if (!canSearch.value) return
  loading.value = true
  loadError.value = ''
  status.value = ''
  panelError.value = ''
  try {
    rows.value = await searchUsers(form)
    searched.value = true
    if (!rows.value.some((r) => r.app_user_id === selectedId.value)) selectedId.value = null
  } catch {
    loadError.value = '사용자 목록을 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.'
  } finally {
    loading.value = false
  }
}

async function select(r: UserRow) {
  selectedId.value = r.app_user_id
  status.value = ''
  panelError.value = ''
  await nextTick()
  headingRef.value?.focus()
}

const when = (iso: string | null) => (iso ? new Date(iso).toLocaleString('ko-KR') : '-')
const day = (iso: string) => iso.slice(0, 10)

async function issue() {
  const u = selected.value
  if (!u) return
  busy.value = true
  panelError.value = ''
  try {
    secret.value = await issueTemporaryPassword(u.app_user_id)
    confirmOpen.value = false
  } catch (e) {
    confirmOpen.value = false
    panelError.value = resetFailureMessage(e)
  } finally {
    busy.value = false
  }
}

function closeSecret() {
  secret.value = ''
}

async function unlock() {
  const u = selected.value
  if (!u) return
  busy.value = true
  panelError.value = ''
  status.value = ''
  try {
    await unlockUser(u.app_user_id)
    u.locked = false
    u.locked_until = null
    status.value = '잠금을 해제했습니다.'
  } catch (e) {
    panelError.value = unlockFailureMessage(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="acc-page">
    <h1>사용자 계정 관리</h1>
    <p class="acc-lead">플랫폼 전체 사용자 계정을 사용자ID·사용자이름·휴대폰번호로 검색합니다. 휴대폰번호는 마스킹되어 표시됩니다.</p>
    <p v-if="status" class="acc-status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>

    <form class="acc-bar" aria-label="사용자 검색" novalidate @submit.prevent="run">
      <BaseInput id="us-user-id" v-model="form.user_id" label="사용자ID" />
      <BaseInput id="us-username" v-model="form.username" label="사용자이름" />
      <BaseInput id="us-phone" v-model="form.phone_number" label="휴대폰번호" inputmode="numeric" />
      <BaseButton type="submit" :disabled="!canSearch" :loading="loading" aria-describedby="us-reason">조회</BaseButton>
      <p v-if="!hasSearchCondition(form)" id="us-reason" class="acc-hint">사용자ID, 사용자이름, 휴대폰번호 중 하나 이상을 입력하세요</p>
    </form>

    <div class="acc-split">
      <section class="acc-list" aria-label="검색 결과">
        <p v-if="!searched" class="acc-empty">검색 조건을 입력하세요</p>
        <p v-else-if="rows.length === 0" class="acc-empty">검색 결과가 없습니다</p>
        <table v-else class="acc-table">
          <thead>
            <tr>
              <th scope="col">사용자ID</th>
              <th scope="col">사용자이름</th>
              <th scope="col">휴대폰번호</th>
              <th scope="col">상태</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in rows" :key="r.app_user_id" :class="{ 'is-selected': r.app_user_id === selectedId }">
              <td data-label="사용자ID">
                <button type="button" class="acc-link" :aria-current="r.app_user_id === selectedId ? 'true' : undefined" @click="select(r)">{{ r.user_id }}</button>
              </td>
              <td data-label="사용자이름">{{ r.username }}</td>
              <td data-label="휴대폰번호">{{ r.phone_number ?? '-' }}</td>
              <td data-label="상태">
                <span class="acc-badge" :class="r.is_active ? 'acc-badge--on' : ''">{{ r.is_active ? '사용' : '비활성' }}</span>
                <span v-if="r.locked" class="acc-badge acc-badge--warn">잠금</span>
              </td>
            </tr>
          </tbody>
        </table>
      </section>

      <section v-if="selected" class="acc-panel" aria-label="사용자 상세">
        <h2 ref="headingRef" tabindex="-1">{{ selected.user_id }}</h2>
        <dl class="acc-view">
          <dt>사용자ID</dt>
          <dd>{{ selected.user_id }}</dd>
          <dt>사용자이름</dt>
          <dd>{{ selected.username }}</dd>
          <dt>휴대폰번호</dt>
          <dd>{{ selected.phone_number ?? '-' }}</dd>
          <dt>휴대폰 인증</dt>
          <dd>{{ selected.phone_verified_at ? '완료' : '미완료' }}</dd>
          <dt>계정 상태</dt>
          <dd>{{ selected.is_active ? '사용' : '비활성' }}</dd>
          <dt>잠금 상태</dt>
          <dd>{{ selected.locked ? '잠김' : '정상' }}</dd>
          <template v-if="selected.locked">
            <dt>잠금 해제 예정</dt>
            <dd>{{ when(selected.locked_until) }}</dd>
          </template>
          <dt>가입일</dt>
          <dd>{{ day(selected.created_at) }}</dd>
        </dl>

        <BaseBanner v-if="panelError" tone="danger">{{ panelError }}</BaseBanner>

        <div class="acc-panel__actions">
          <BaseButton v-if="mayReset" :disabled="resetBlockedReason(selected) !== null || busy" aria-describedby="us-reset-reason" @click="confirmOpen = true">임시 비밀번호 발급</BaseButton>
          <BaseButton v-if="mayUnlock" weight="outline" :disabled="unlockBlockedReason(selected) !== null || busy" aria-describedby="us-unlock-reason" @click="unlock">잠금 해제</BaseButton>
        </div>
        <p v-if="resetBlockedReason(selected)" id="us-reset-reason" class="acc-hint">{{ resetBlockedReason(selected) }}</p>
        <p v-if="unlockBlockedReason(selected)" id="us-unlock-reason" class="acc-hint">{{ unlockBlockedReason(selected) }}</p>
        <p class="acc-hint">임시 비밀번호는 농가 대표자 계정에만 발급할 수 있으며, 최종 판단은 서버가 합니다.</p>
      </section>
    </div>

    <AccountDialog :open="confirmOpen" title="임시 비밀번호 발급" title-id="us-confirm-title" @close="confirmOpen = false">
      <p>{{ selected?.user_id }} 계정에 임시 비밀번호를 발급합니다.</p>
      <p>{{ RESET_CONFIRM_TEXT }}</p>
      <div class="acc-dialog__actions">
        <BaseButton weight="outline" @click="confirmOpen = false">취소</BaseButton>
        <BaseButton :loading="busy" @click="issue">발급</BaseButton>
      </div>
    </AccountDialog>

    <AccountDialog :open="secret !== ''" title="임시 비밀번호가 발급되었습니다" title-id="us-secret-title" @close="closeSecret">
      <p>대상 사용자에게 안전한 방법으로 전달하세요. 이 창을 닫으면 다시 볼 수 없습니다.</p>
      <p class="acc-secret">{{ secret }}</p>
      <p class="acc-hint">복사 기능은 제공하지 않습니다. 화면을 보고 직접 전달하세요.</p>
      <div class="acc-dialog__actions">
        <BaseButton @click="closeSecret">닫기</BaseButton>
      </div>
    </AccountDialog>
  </div>
</template>
